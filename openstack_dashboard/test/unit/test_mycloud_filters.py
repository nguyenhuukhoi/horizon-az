# Licensed under the Apache License, Version 2.0 (the "License"); you may
# not use this file except in compliance with the License. You may obtain
# a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
# WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
# License for the specific language governing permissions and limitations
# under the License.

import html
import json
import os
import re
import unittest
from unittest import mock

from django import template
from django.utils import translation

from openstack_dashboard.api import placement
from openstack_dashboard.templatetags import mycloud_filters


MYCLOUD_TEMPLATES = os.path.abspath(os.path.join(
    os.path.dirname(__file__), '..', '..', 'themes', 'mycloud', 'templates'))


def _provider(**values):
    provider = {'uuid': 'u-1', 'name': 'host-1'}
    provider.update(values)
    return provider


class MyCloudHypervisorDataTests(unittest.TestCase):

    def test_zero_vcpu_capacity_keeps_ram(self):
        # A PCPU-only host has vcpus_capacity 0: that is data, not "missing",
        # and it must not hide the RAM capacity.
        data = mycloud_filters.mycloud_hv_data(
            stats=None,
            providers=[_provider(vcpus_used=0, vcpus_capacity=0,
                                 memory_mb_used=1024,
                                 memory_mb_capacity=65536)])

        self.assertEqual(0, data['prov'][0]['vcpus_capacity'])
        self.assertEqual(0, data['totals']['vcpus_capacity'])
        self.assertEqual(65536, data['totals']['memory_mb_capacity'])
        self.assertEqual(1024, data['totals']['memory_mb_used'])
        self.assertIsNone(data['totals']['pcpus_capacity'])
        self.assertEqual([], data['hv'])

    def test_missing_inventory_is_null(self):
        data = mycloud_filters.mycloud_hv_data(
            providers=[_provider(memory_mb_capacity=1024.0,
                                 disk_gb_ar=1.5)])

        entry = data['prov'][0]
        self.assertIsNone(entry['vcpus_capacity'])
        # Whole floats become ints; other floats stay floats.
        self.assertEqual(1024, entry['memory_mb_capacity'])
        self.assertIsInstance(entry['memory_mb_capacity'], int)
        self.assertEqual(1.5, entry['disk_gb_ar'])

    def test_provider_json_filter(self):
        raw = mycloud_filters.mycloud_provider_json(
            _provider(vcpus_used=3, vcpus_capacity=48))

        entry = json.loads(raw)
        self.assertEqual('u-1', entry['uuid'])
        self.assertEqual(3, entry['vcpus_used'])
        self.assertEqual(48, entry['vcpus_capacity'])
        self.assertIsNone(entry['memory_mb_capacity'])


class MyCloudI18nTests(unittest.TestCase):

    def test_hypervisor_labels(self):
        labels = mycloud_filters.mycloud_i18n()

        self.assertEqual('%(count)s host', labels['hv_hosts_count_one'])
        self.assertEqual('%(count)s hosts', labels['hv_hosts_count_other'])
        self.assertNotIn('hv_hosts_count', labels)
        self.assertTrue(labels['hv_filter_placeholder'].endswith('\u2026'))


class _FakeTable(object):
    name = 'providers'


class _FakeRow(object):
    attr_string = ' id="providers__row__u-1"'
    table = _FakeTable()

    def __init__(self, datum):
        self.datum = datum

    def __iter__(self):
        return iter([])


class MyCloudProviderRowTemplateTests(unittest.TestCase):

    def test_vcpu_inventory_total_is_shown_with_committed_capacity(self):
        table = _FakeTable()
        table.columns = {name: object() for name in (
            'name', 'vcpus_used', 'vcpus_reserved', 'vcpus', 'vcpus_ar')}
        table.data = [_provider(vcpus=48, vcpus_used=60,
                                vcpus_reserved=0, vcpus_ar=4,
                                vcpus_capacity=192)]

        plan = mycloud_filters._hv_plan(table)

        self.assertIn('vcpus_used', plan['groups'])
        self.assertIn('vcpus', plan['hidden'])
        self.assertIn('vcpus_reserved', plan['hidden'])
        self.assertIn('vcpus_ar', plan['hidden'])
        self.assertEqual('vCPUs (used / committed)',
                         plan['labels']['vcpus_used'])

        cell = mock.Mock()
        cell.column.name = 'vcpus_used'
        cell.datum = table.data[0]
        _, content = mycloud_filters._hv_cell_content(plan, cell)
        self.assertIn('60 / 192', str(content))
        self.assertIn('total 48 · reserved 0 · ratio 4', str(content))

    def test_ram_inventory_total_is_shown_with_committed_capacity(self):
        table = _FakeTable()
        table.columns = {name: object() for name in (
            'name', 'memory_used', 'memory_reserved', 'memory', 'memory_ar')}
        table.data = [_provider(memory_mb=516096, memory_mb_used=145408,
                                memory_mb_reserved=512, memory_mb_ar=1,
                                memory_mb_capacity=515584)]

        plan = mycloud_filters._hv_plan(table)

        self.assertIn('memory_used', plan['groups'])
        self.assertIn('memory', plan['hidden'])
        self.assertIn('memory_reserved', plan['hidden'])
        self.assertIn('memory_ar', plan['hidden'])
        self.assertEqual('RAM (used / committed)',
                         plan['labels']['memory_used'])

        cell = mock.Mock()
        cell.column.name = 'memory_used'
        cell.datum = table.data[0]
        _, content = mycloud_filters._hv_cell_content(plan, cell)
        self.assertIn('142GB / 504GB', str(content))
        self.assertIn('total 504GB · reserved 0.5GB · ratio 1', str(content))

    def test_data_mc_raw_is_escaped(self):
        # Render the theme's row template through an engine with the
        # configured tag libraries, the MyCloud templates searched first.
        configured = template.engines['django'].engine
        engine = template.Engine(
            dirs=[MYCLOUD_TEMPLATES] + list(configured.dirs),
            app_dirs=True,
            libraries=configured.libraries,
            builtins=configured.builtins)
        name = 'a"b\'c<d>&e'
        row = _FakeRow(_provider(name=name, vcpus_capacity=4))
        row_template = engine.get_template(
            'horizon/common/_data_table_row.html')
        out = row_template.render(template.Context({'row': row}))

        match = re.search(r'data-mc-raw="([^"]*)"', out)
        self.assertIsNotNone(match)
        attr = match.group(1)
        self.assertNotIn('<', attr)
        self.assertNotIn('>', attr)
        self.assertTrue(out.lstrip().startswith('<tr'))
        entry = json.loads(html.unescape(attr))
        self.assertEqual(name, entry['name'])
        self.assertEqual(4, entry['vcpus_capacity'])


class _Table(object):
    def __init__(self, name):
        self.name = name


class _Column(object):
    def __init__(self, name, status=False, table='instances'):
        self.name = name
        self.status = status
        self.table = _Table(table)


class _Cell(object):
    def __init__(self, column, value, status=None, url=None,
                 wrap_list=False):
        self.column = column
        self.value = value
        self.status = status
        self.url = url
        self.wrap_list = wrap_list
        self.inline_edit_available = False


class MyCloudStatusKindTests(unittest.TestCase):

    def kind(self, *args, **kwargs):
        return mycloud_filters.mycloud_status_kind(_Cell(*args, **kwargs))

    def test_status_class_first(self):
        column = _Column('status', status=True)
        self.assertEqual('err', self.kind(column, 'Active', status=False))
        self.assertEqual('info', self.kind(column, 'Resize', status=None))
        self.assertEqual('ok', self.kind(column, 'Active', status=True))
        self.assertEqual('muted', self.kind(column, 'Shutoff', status=True))

    def test_label_rules(self):
        column = _Column('power_state')
        self.assertEqual('ok', self.kind(column, 'Running'))
        self.assertEqual('muted', self.kind(column, 'No State'))
        self.assertEqual('warn', self.kind(column, 'Paused'))
        self.assertEqual('info', self.kind(_Column('status'), 'In-use'))
        self.assertEqual('ok', self.kind(_Column('status'), 'Available'))

    def test_left_alone(self):
        self.assertEqual('', self.kind(_Column('name'), 'Active'))
        self.assertEqual('', self.kind(_Column('status'), 'Active',
                                       url='/x/'))
        self.assertEqual('', self.kind(_Column('status'), '<a href="#">x</a>'))
        self.assertEqual('', self.kind(_Column('status'), '  '))
        self.assertEqual('', self.kind(_Column('status'), None))
        self.assertEqual('', self.kind(_Column('status'), 'Active',
                                       wrap_list=True))

    def test_compute_host_rule(self):
        # R20-12: two-value choices; "up" means the service runs.
        status = _Column('status', status=True, table='compute_host')
        state = _Column('state', status=True, table='compute_host')
        self.assertEqual('info', self.kind(status, 'Enabled', status=True))
        self.assertEqual('muted', self.kind(status, 'Disabled', status=False))
        self.assertEqual('ok', self.kind(state, 'Up', status=True))
        self.assertEqual('err', self.kind(state, 'Down', status=False))


class MyCloudHypervisorMeterTests(unittest.TestCase):
    """R20-12: same numbers and colours as the r19 theme script."""

    def setUp(self):
        translation.activate('en')
        self.addCleanup(translation.deactivate)

    def test_formats(self):
        f = mycloud_filters
        self.assertEqual('1,234', f._fmt_num(1234))
        self.assertEqual('1.5', f._fmt_num(1.5, 2))
        self.assertEqual('2', f._fmt_num(2.004, 2))
        self.assertEqual('2', f._fmt_num(2.005, 2))
        self.assertEqual('2.13', f._fmt_num(2.125, 2))
        self.assertEqual(f._NONE, f._fmt_num(None))
        self.assertEqual('62.8GB', f._fmt_mb(64307))
        self.assertEqual('125GB', f._fmt_mb(128000))
        self.assertEqual('1.5TB', f._fmt_mb(1536 * 1024))
        self.assertEqual('97GB', f._fmt_gb(97))
        self.assertEqual('2TB', f._fmt_gb(2048))

    def test_pct_and_colour(self):
        f = mycloud_filters
        self.assertEqual(13, f._pct(1, 8))
        self.assertEqual(3, f._pct(5, 200))  # 2.5 rounds up like Math.round
        self.assertIsNone(f._pct(1, 0))
        self.assertEqual('is-ok', f._meter_class(74))
        self.assertEqual('is-warn', f._meter_class(75))
        self.assertEqual('is-danger', f._meter_class(90))
        self.assertEqual('0.37', f._scale(37))
        self.assertEqual('1', f._scale(130))
        self.assertEqual('0', f._scale(0))

    def test_capacity_meter(self):
        f = mycloud_filters
        out = str(f._capacity_meter(4, 8, 32, f._fmt_num))
        self.assertIn('<span>4 / 32</span>', out)
        self.assertIn('class="is-ok" style="transform:scaleX(0.13)"', out)
        self.assertNotIn('mc-hv-provider-meta', out)
        neutral = str(f._capacity_meter(None, 8, None, f._fmt_num))
        self.assertIn('<span>0 / 8</span>', neutral)
        self.assertIn('class="is-neutral"', neutral)
        self.assertIn('<div class="mc-hv-provider-meta">physical</div>',
                      neutral)

    def test_provider_for_host(self):
        f = mycloud_filters
        provs = [{'name': 'cmp-1.example'}, {'name': 'cmp-2'},
                 {'name': 'cmp-2.other'}]
        self.assertIs(provs[0], f._provider_for_host(provs, 'CMP-1.example'))
        self.assertIs(provs[0], f._provider_for_host(provs, 'cmp-1'))
        self.assertIs(provs[1], f._provider_for_host(provs, 'cmp-2'))
        self.assertIsNone(f._provider_for_host(provs, 'cmp-2.lab'))
        self.assertIsNone(f._provider_for_host(provs, ''))

    def test_cards(self):
        stats = {'vcpus': 8, 'vcpus_used': 6, 'memory_mb': 16384,
                 'memory_mb_used': 4096}
        cards = mycloud_filters.mycloud_hv_cards(
            stats, [_provider(vcpus_capacity=32)])
        self.assertEqual({'used': '6', 'total': '32', 'trend': '19%',
                          'cls': 'is-ok'}, cards['vcpu'])
        self.assertEqual({'used': '4GB', 'total': '16GB',
                          'trend': '25% physical', 'cls': ''}, cards['ram'])
        self.assertIsNone(cards['hosts'])


class MyCloudCardTitleTests(unittest.TestCase):

    def setUp(self):
        translation.activate('en')
        self.addCleanup(translation.deactivate)

    def test_tab_context_uses_fallback(self):
        # A detail tab's context has no request: the template's fallback
        # (panel name, or the network of a Subnet / Port) is used.
        title = mycloud_filters.mycloud_card_title
        ctx = template.Context({'volume': object()})
        self.assertEqual('Volume', title(ctx, 'Volumes'))
        self.assertEqual('RBAC Policy', title(ctx, 'RBAC Policies'))
        self.assertEqual('private-net', title(ctx, 'private-nets'))
        self.assertEqual('Details', title(ctx))


class _Req(object):
    pass


class _ProviderTab(object):
    def __init__(self, active, rows):
        self.request = _Req()
        self._active = active
        self._rows = rows

    def is_active(self):
        return self._active

    def get_context_data(self, request):
        table = mock.Mock()
        table.data = self._rows
        return {'providers_table': table}


class _TabGroup(object):
    def __init__(self, provider_tab):
        self.request = _Req()
        self._tab = provider_tab

    def get_tab(self, slug):
        return self._tab if slug == 'provider' else None


class MyCloudHypervisorR20cTests(unittest.TestCase):
    """R20c: no API call from the tags; cards follow the tab shown."""

    def setUp(self):
        translation.activate('en')
        self.addCleanup(translation.deactivate)

    def test_no_placement_call_without_prime(self):
        with mock.patch.object(placement, 'get_providers') as get:
            with mock.patch.object(placement, '_get_json') as raw:
                self.assertEqual(
                    [], mycloud_filters._request_providers(_Req()))
                get.assert_not_called()
                raw.assert_not_called()

    def test_primed_providers_are_used(self):
        req = _Req()
        req._mc_hv_providers = [{'name': 'cmp-1'}]
        self.assertEqual([{'name': 'cmp-1'}],
                         mycloud_filters._request_providers(req))

    def test_cards_on_provider_tab(self):
        stats = {'vcpus': 8, 'vcpus_used': 6, 'memory_mb': 16384,
                 'memory_mb_used': 4096}
        rows = [_provider(vcpus_capacity=32, vcpus_used=8,
                          memory_mb_capacity=None)]
        cards = mycloud_filters.mycloud_hv_cards(
            stats, [], _TabGroup(_ProviderTab(True, rows)))
        self.assertEqual({'used': '8', 'total': '32', 'trend': '25%',
                          'cls': 'is-ok'}, cards['vcpu'])
        self.assertEqual({'used': mycloud_filters._NONE,
                          'total': mycloud_filters._NONE,
                          'trend': 'Placement data unavailable', 'cls': ''},
                         cards['ram'])

    def test_cards_on_hypervisor_tab(self):
        stats = {'vcpus': 8, 'vcpus_used': 6, 'memory_mb': 16384,
                 'memory_mb_used': 4096}
        rows = [_provider(vcpus_capacity=32, vcpus_used=8)]
        cards = mycloud_filters.mycloud_hv_cards(
            stats, [], _TabGroup(_ProviderTab(False, rows)))
        self.assertEqual('6', cards['vcpu']['used'])
        self.assertEqual('75% physical', cards['vcpu']['trend'])


class _BatchCell(object):
    def __init__(self, data):
        self.data = data


class _BatchRow(object):
    def __init__(self, checkbox):
        self.cells = {'multi_select': _BatchCell(checkbox),
                      'name': _BatchCell('x')}


class MyCloudBatchIdleTests(unittest.TestCase):
    """R21: batch buttons start disabled only when a row is selectable."""

    def test_selectable_row(self):
        rows = [_BatchRow(''), _BatchRow('<input type="checkbox">')]
        self.assertTrue(mycloud_filters.mycloud_batch_idle(rows))

    def test_empty_or_not_selectable(self):
        self.assertFalse(mycloud_filters.mycloud_batch_idle([]))
        self.assertFalse(mycloud_filters.mycloud_batch_idle([_BatchRow('')]))

    def test_table_without_multi_select(self):
        row = _BatchRow('')
        del row.cells['multi_select']
        self.assertFalse(mycloud_filters.mycloud_batch_idle([row]))
