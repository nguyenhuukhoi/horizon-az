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

from django import template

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
    def __init__(self, column, value, status=None, url=None):
        self.column = column
        self.value = value
        self.status = status
        self.url = url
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
        self.assertEqual('', self.kind(_Column('status', table='compute_host'),
                                       'Up'))
        self.assertEqual('', self.kind(_Column('status'), 'Active',
                                       url='/x/'))
        self.assertEqual('', self.kind(_Column('status'), '<a href="#">x</a>'))
        self.assertEqual('', self.kind(_Column('status'), '  '))
        self.assertEqual('', self.kind(_Column('status'), None))
