# Copyright 2012 United States Government as represented by the
# Administrator of the National Aeronautics and Space Administration.
# All Rights Reserved.
#
# Copyright 2012 Nebula, Inc.
#
#    Licensed under the Apache License, Version 2.0 (the "License"); you may
#    not use this file except in compliance with the License. You may obtain
#    a copy of the License at
#
#         http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
#    WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
#    License for the specific language governing permissions and limitations
#    under the License.

import datetime
import logging
import os
from unittest import mock

from django import template
from django.test.utils import override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils import translation

from openstack_dashboard import api
from openstack_dashboard.test import helpers as test
from openstack_dashboard import usage
from openstack_dashboard.usage import az as az_usage


INDEX_URL = reverse('horizon:project:overview:index')


class UsageViewTests(test.TestCase):

    @test.create_mocks({
        api.nova: ('usage_get', 'get_novaclient_with_locked_status',
                   'flavor_list', ('availability_zone_list',
                                   'nova_availability_zone_list')),
        api.neutron: ('is_quotas_extension_supported',),
        api.cinder: ('volume_list', 'volume_snapshot_list',
                     'is_volume_service_enabled',
                     ('availability_zone_list',
                      'cinder_availability_zone_list')),
        usage.quotas: ('tenant_quota_usages',),
    }, stop_mock=False)
    # NOTE: _stub_api_calls() and _check_api_calls() are used as pair
    # and the test logic will be placed between these calls,
    # so we cannot stop mocking when exiting this method.
    def _stub_api_calls(self, nova_stu_enabled=True,
                        stu_exception=False, overview_days_range=1,
                        quota_usage_overrides=None,
                        quota_extension_support=True,
                        az_servers=None, az_volumes=None,
                        az_snapshots=None, az_compute_exception=None,
                        compute_zones=None, volume_zones=None):
        self.mock_is_quotas_extension_supported.return_value = \
            quota_extension_support
        if nova_stu_enabled:
            self._nova_stu_enabled(stu_exception,
                                   overview_days_range=overview_days_range)

        self._stub_tenant_quota_usages(overrides=quota_usage_overrides)

        # Per-AZ usage aggregation (only with OVERVIEW_SHOW_AZ_USAGE=True).
        # The collector lists servers with novaclient directly (limit=-1).
        self.mock_nova_client = mock.Mock()
        if az_compute_exception:
            self.mock_nova_client.servers.list.side_effect = \
                az_compute_exception
        else:
            self.mock_nova_client.servers.list.return_value = az_servers or []
        self.mock_get_novaclient_with_locked_status.return_value = \
            self.mock_nova_client
        self.mock_flavor_list.return_value = self.flavors.list()
        self.mock_is_volume_service_enabled.return_value = True
        self.mock_volume_list.return_value = az_volumes or []
        self.mock_volume_snapshot_list.return_value = az_snapshots or []
        self.mock_nova_availability_zone_list.return_value = [
            mock.Mock(zoneName=name) for name in (compute_zones or [])]
        self.mock_cinder_availability_zone_list.return_value = [
            mock.Mock(zoneName=name) for name in (volume_zones or [])]

    def _check_api_calls(self, nova_stu_enabled=True,
                         stu_exception=False, overview_days_range=1):
        if nova_stu_enabled:
            self._check_stu_enabled(stu_exception,
                                    overview_days_range=overview_days_range)
        else:
            self.mock_usage_get.assert_not_called()
        self._check_tenant_quota_usages()

    @staticmethod
    def _add_quota_usages(usages, quota_usages, excludes=None):
        excludes = excludes or []
        for k in quota_usages.usages:
            if k in excludes:
                continue
            quota = quota_usages[k]['quota']
            if quota == float('inf'):
                quota = -1
            usages.add_quota(api.base.Quota(k, quota))
            usages.tally(k, quota_usages[k]['used'])

    def _stub_tenant_quota_usages(self, overrides):
        usages_data = usage.quotas.QuotaUsage()
        self._add_quota_usages(usages_data, self.quota_usages.first(),
                               # At now, nova quota_usages contains
                               # volumes and gigabytes.
                               excludes=('volumes', 'gigabytes'))
        self._add_quota_usages(
            usages_data, self.neutron_quota_usages.first())
        self._add_quota_usages(usages_data, self.cinder_quota_usages.first())
        if overrides:
            for key, value in overrides.items():
                if 'quota' in value:
                    usages_data.add_quota(api.base.Quota(key, value['quota']))
                if 'used' in value:
                    usages_data.tally(key, value['used'])
        self.mock_tenant_quota_usages.return_value = usages_data

    def _check_tenant_quota_usages(self):
        self.mock_tenant_quota_usages.assert_called_once_with(
            test.IsHttpRequest())

    def _nova_stu_enabled(self, exception=False, overview_days_range=1):
        if exception:
            self.mock_usage_get.side_effect = exception
        else:
            usage = api.nova.NovaUsage(self.usages.first())
            self.mock_usage_get.return_value = usage

    def _check_stu_enabled(self, exception=False, overview_days_range=1):
        now = timezone.now()
        if overview_days_range:
            start_day = now - datetime.timedelta(days=overview_days_range)
        else:
            start_day = datetime.date(now.year, now.month, 1)
        start = datetime.datetime(start_day.year, start_day.month,
                                  start_day.day, 0, 0, 0, 0)
        end = datetime.datetime(now.year, now.month, now.day, 23, 59, 59, 0)

        self.mock_usage_get.assert_called_once_with(
            test.IsHttpRequest(), self.tenant.id, start, end)

    def _common_assertions(self, nova_stu_enabled,
                           maxTotalFloatingIps=50):
        res = self.client.get(reverse('horizon:project:overview:index'))
        usages = res.context['usage']
        self.assertTemplateUsed(res, 'project/overview/usage.html')
        self.assertIsInstance(usages, usage.ProjectUsage)
        self.assertEqual(nova_stu_enabled,
                         res.context['simple_tenant_usage_enabled'])
        if nova_stu_enabled:
            self.assertContains(res, 'form-inline')
        else:
            self.assertNotContains(res, 'form-inline')
        self.assertEqual(usages.limits['floatingip']['quota'],
                         maxTotalFloatingIps)

    @override_settings(OVERVIEW_DAYS_RANGE=None)
    def test_usage(self):
        self._test_usage(nova_stu_enabled=True, overview_days_range=None)

    def test_usage_1_day(self):
        self._test_usage(nova_stu_enabled=True)

    @override_settings(
        OVERVIEW_DAYS_RANGE=None,
        OPENSTACK_USE_SIMPLE_TENANT_USAGE=False,
    )
    def test_usage_disabled(self):
        self._test_usage(nova_stu_enabled=False, overview_days_range=None)

    def _test_usage(self, nova_stu_enabled, overview_days_range=1):
        self._stub_api_calls(nova_stu_enabled,
                             overview_days_range=overview_days_range)

        self._common_assertions(nova_stu_enabled)

        self._check_api_calls(nova_stu_enabled,
                              overview_days_range=overview_days_range)

    def test_unauthorized(self):
        url = reverse('horizon:admin:volumes:index')

        # Avoid the log message in the test
        # when unauthorized exception will be logged
        logging.disable(logging.ERROR)
        res = self.client.get(url)
        logging.disable(logging.NOTSET)

        self.assertEqual(403, res.status_code)

    def test_usage_csv(self):
        self._test_usage_csv(nova_stu_enabled=True)

    @override_settings(OVERVIEW_DAYS_RANGE=1)
    def test_usage_csv_1_day(self):
        self._test_usage_csv(nova_stu_enabled=True, overview_days_range=1)

    @override_settings(OPENSTACK_USE_SIMPLE_TENANT_USAGE=False)
    def test_usage_csv_disabled(self):
        self._test_usage_csv(nova_stu_enabled=False)

    def _test_usage_csv(self, nova_stu_enabled=True, overview_days_range=1):
        self._stub_api_calls(nova_stu_enabled,
                             overview_days_range=overview_days_range)

        res = self.client.get(reverse('horizon:project:overview:index') +
                              "?format=csv")
        self.assertTemplateUsed(res, 'project/overview/usage.csv')
        self.assertIsInstance(res.context['usage'], usage.ProjectUsage)
        self._check_api_calls(nova_stu_enabled,
                              overview_days_range=overview_days_range)

    def test_usage_exception_usage(self):
        self._stub_api_calls(stu_exception=self.exceptions.nova)

        res = self.client.get(reverse('horizon:project:overview:index'))
        self.assertTemplateUsed(res, 'project/overview/usage.html')
        self.assertEqual(res.context['usage'].usage_list, [])

        self._check_api_calls(stu_exception=self.exceptions.nova)

    def test_usage_default_tenant(self):
        self._stub_api_calls()

        res = self.client.get(reverse('horizon:project:overview:index'))
        self.assertTemplateUsed(res, 'project/overview/usage.html')
        self.assertIsInstance(res.context['usage'], usage.ProjectUsage)

        self._check_api_calls()

    @test.update_settings(OPENSTACK_NEUTRON_NETWORK={'enable_quotas': True})
    def test_usage_with_neutron(self):
        self._test_usage_with_neutron(neutron_sg_enabled=True)

    @test.update_settings(OPENSTACK_NEUTRON_NETWORK={'enable_quotas': True})
    def test_usage_with_neutron_nova_security_group(self):
        self._test_usage_with_neutron(neutron_sg_enabled=False)

    @test.update_settings(OPENSTACK_NEUTRON_NETWORK={'enable_quotas': True})
    def test_usage_with_neutron_floating_ip_disabled(self):
        self._test_usage_with_neutron(neutron_fip_enabled=False)

    def _test_usage_with_neutron(self,
                                 neutron_sg_enabled=True,
                                 neutron_fip_enabled=True):
        self._stub_api_calls()
        self._test_usage_with_neutron_check(neutron_sg_enabled,
                                            neutron_fip_enabled)
        self._check_api_calls()

    def _test_usage_with_neutron_check(self, neutron_sg_enabled=True,
                                       neutron_fip_expected=True,
                                       max_fip_expected=50,
                                       max_sg_expected=20):
        res = self.client.get(reverse('horizon:project:overview:index'))
        if neutron_fip_expected:
            self.assertContains(res, 'Floating IPs')
        self.assertContains(res, 'Security Groups')

        res_limits = res.context['usage'].limits
        max_floating_ips = res_limits['floatingip']['quota']
        self.assertEqual(max_floating_ips, max_fip_expected)
        if neutron_sg_enabled:
            max_security_groups = res_limits['security_group']['quota']
            self.assertEqual(max_security_groups, max_sg_expected)

    def test_usage_cinder(self):
        self._stub_api_calls(
            quota_usage_overrides={'volumes': {'used': 4},
                                   'gigabytes': {'used': 400}}
        )

        res = self.client.get(reverse('horizon:project:overview:index'))
        usages = res.context['usage']
        self.assertTemplateUsed(res, 'project/overview/usage.html')
        self.assertIsInstance(usages, usage.ProjectUsage)

        self.assertEqual(usages.limits['volumes']['used'], 4)
        self.assertEqual(usages.limits['volumes']['quota'], 10)
        self.assertEqual(usages.limits['gigabytes']['used'], 400)
        self.assertEqual(usages.limits['gigabytes']['quota'], 1000)

        self._check_api_calls(nova_stu_enabled=True)

    # nova_stu_enable=False is specified below, so we need this.
    @override_settings(OPENSTACK_USE_SIMPLE_TENANT_USAGE=False)
    def _test_usage_charts(self, quota_usage_overrides=None,
                           quota_extension_support=True):
        self._stub_api_calls(nova_stu_enabled=False,
                             quota_usage_overrides=quota_usage_overrides,
                             quota_extension_support=quota_extension_support)

        res = self.client.get(reverse('horizon:project:overview:index'))

        self._check_api_calls(nova_stu_enabled=False)

        return res

    def test_usage_charts_created(self):
        res = self._test_usage_charts(
            quota_usage_overrides={'floatingip': {'quota': -1, 'used': 1234}})
        self.assertIn('charts', res.context)
        charts = res.context['charts']

        self.assertEqual(['Compute', 'Volume', 'Network'],
                         [c['title'] for c in charts])

        compute_charts = [c for c in charts if c['title'] == 'Compute'][0]
        chart_ram = [c for c in compute_charts['charts']
                     if c['type'] == 'ram'][0]
        # Check mb_float_format filter is applied
        self.assertEqual(10000, chart_ram['quota'])
        self.assertEqual('9.8GB', chart_ram['quota_display'])
        self.assertEqual(0, chart_ram['used'])
        self.assertEqual('0B', chart_ram['used_display'])

        volume_charts = [c for c in charts if c['title'] == 'Volume'][0]
        chart_gigabytes = [c for c in volume_charts['charts']
                           if c['type'] == 'gigabytes'][0]
        # Check diskgbformat filter is applied
        self.assertEqual(1000, chart_gigabytes['quota'])
        self.assertEqual('1000GB', chart_gigabytes['quota_display'])
        self.assertEqual(0, chart_gigabytes['used'])
        self.assertEqual('0B', chart_gigabytes['used_display'])

        network_charts = [c for c in charts if c['title'] == 'Network'][0]
        chart_fip = [c for c in network_charts['charts']
                     if c['type'] == 'floatingip'][0]
        # Check intcomma default filter is applied
        self.assertEqual(float('inf'), chart_fip['quota'])
        self.assertEqual(float('inf'), chart_fip['quota_display'])
        self.assertEqual(1234, chart_fip['used'])
        self.assertEqual('1,234', chart_fip['used_display'])

    def test_disallowed_network_chart(self):
        res = self._test_usage_charts(
            quota_usage_overrides={'floatingip': {'quota': -1, 'used': 1234}},
            quota_extension_support=False)
        charts = res.context['charts']
        self.assertEqual(['Compute', 'Volume'],
                         [c['title'] for c in charts])

    def test_usage_charts_infinite_quota(self):
        res = self._test_usage_charts(
            quota_usage_overrides={'floatingip': {'quota': -1}})

        max_floating_ips = res.context['usage'].limits['floatingip']['quota']
        self.assertEqual(max_floating_ips, float("inf"))

        self.assertContains(res, '(No Limit)')

    # --- Per-AZ usage (OVERVIEW_SHOW_AZ_USAGE) -------------------------------

    @staticmethod
    def _fake_server(az, flavor_id, server_id=None):
        server = mock.Mock()
        server.id = server_id or 'srv-%s-%s' % (az, flavor_id)
        server.flavor = {'id': flavor_id}
        setattr(server, 'OS-EXT-AZ:availability_zone', az)
        return server

    @staticmethod
    def _fake_volume(volume_id, az, size):
        return mock.Mock(id=volume_id, availability_zone=az, size=size)

    @staticmethod
    def _fake_snapshot(volume_id):
        return mock.Mock(volume_id=volume_id)

    @staticmethod
    def _section(az_chart, title):
        return [s for s in az_chart['charts'] if str(s['title']) == title][0]

    @staticmethod
    def _chart(section, chart_type):
        return [c for c in section['charts'] if c['type'] == chart_type][0]

    def _assert_servers_listed_once(self):
        self.mock_get_novaclient_with_locked_status.assert_called_once_with(
            test.IsHttpRequest())
        # limit=-1 makes novaclient walk every page of the server list.
        self.mock_nova_client.servers.list.assert_called_once_with(
            detailed=True,
            search_opts={'project_id': self.tenant.id},
            limit=-1)

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage(self):
        flavor = self.flavors.first()
        servers = [self._fake_server('az-1', flavor.id, 'srv-1'),
                   self._fake_server('az-1', flavor.id, 'srv-2'),
                   self._fake_server('az-2', flavor.id, 'srv-3')]
        volumes = [self._fake_volume('v1', 'az-1', 10),
                   self._fake_volume('v2', 'az-2', 30)]
        snapshots = [self._fake_snapshot('v1')]
        self._stub_api_calls(az_servers=servers, az_volumes=volumes,
                             az_snapshots=snapshots)

        res = self.client.get(INDEX_URL)
        self.assertTemplateUsed(res, 'horizon/common/_az_limit_summary.html')

        self.assertTrue(res.context['az_usage_enabled'])
        self.assertFalse(res.context['az_usage_partial'])
        az_charts = res.context['az_charts']
        self.assertEqual(['az-1', 'az-2'], [a['zone'] for a in az_charts])

        az1, az2 = az_charts
        # az-1: 2 instances of the same flavor + a 10GB volume + 1 snapshot
        compute1 = self._section(az1, 'Compute')
        self.assertEqual(2, self._chart(compute1, 'instances')['used'])
        self.assertEqual(2 * flavor.vcpus,
                         self._chart(compute1, 'cores')['used'])
        self.assertEqual(2 * flavor.ram, self._chart(compute1, 'ram')['used'])
        volume1 = self._section(az1, 'Volume')
        self.assertEqual(1, self._chart(volume1, 'volumes')['used'])
        self.assertEqual(10, self._chart(volume1, 'gigabytes')['used'])
        self.assertEqual(1, self._chart(volume1, 'snapshots')['used'])
        # The AZ value only adds up volume sizes, and is labelled so.
        self.assertEqual('Volumes (GB)',
                         str(self._chart(volume1, 'gigabytes')['name']))

        # az-2: 1 instance + a 30GB volume, no snapshot
        compute2 = self._section(az2, 'Compute')
        self.assertEqual(1, self._chart(compute2, 'instances')['used'])
        volume2 = self._section(az2, 'Volume')
        self.assertEqual(30, self._chart(volume2, 'gigabytes')['used'])
        self.assertEqual(0, self._chart(volume2, 'snapshots')['used'])

        # Denominator stays the project quota (shared across AZs).
        self.assertEqual(res.context['usage'].limits['cores']['quota'],
                         self._chart(compute1, 'cores')['quota'])

        self._assert_servers_listed_once()
        self._check_api_calls()

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage_lists_empty_compute_and_volume_zones(self):
        self._stub_api_calls(compute_zones=['compute-empty', 'shared-empty'],
                             volume_zones=['volume-empty', 'shared-empty'])

        res = self.client.get(INDEX_URL)

        charts = {item['zone']: item for item in res.context['az_charts']}
        self.assertEqual({'compute-empty', 'shared-empty', 'volume-empty'},
                         set(charts))
        compute = self._section(charts['compute-empty'], 'Compute')
        self.assertEqual(0, self._chart(compute, 'instances')['used'])
        self.assertEqual(['Compute'],
                         [str(s['title']) for s in
                          charts['compute-empty']['charts']])
        self.assertEqual(['Volume'],
                         [str(s['title']) for s in
                          charts['volume-empty']['charts']])
        self.assertEqual(['Compute', 'Volume'],
                         [str(s['title']) for s in
                          charts['shared-empty']['charts']])
        self.assertFalse(res.context['az_usage_partial'])
        self._check_api_calls()

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage_failed_compute_usage_has_no_compute_zeros(self):
        self._stub_api_calls(az_compute_exception=self.exceptions.nova,
                             compute_zones=['compute-empty'],
                             volume_zones=['volume-empty'])

        res = self.client.get(INDEX_URL)

        self.assertEqual(['volume-empty'],
                         [item['zone'] for item in res.context['az_charts']])
        self.assertEqual(['Volume'],
                         [str(s['title']) for s in
                          res.context['az_charts'][0]['charts']])
        self.assertTrue(res.context['az_usage_partial'])
        self.mock_nova_availability_zone_list.assert_not_called()
        self._check_api_calls()

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage_zone_list_failure_keeps_collected_usage(self):
        server = self._fake_server('az-1', self.flavors.first().id)
        self._stub_api_calls(az_servers=[server])
        self.mock_nova_availability_zone_list.side_effect = self.exceptions.nova

        res = self.client.get(INDEX_URL)

        self.assertEqual(['az-1'],
                         [item['zone'] for item in res.context['az_charts']])
        self.assertFalse(res.context['az_usage_partial'])
        self._check_api_calls()

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage_unassigned_zone(self):
        # Resources without an AZ go to a separate "not assigned" bucket
        # (listed last), never to a guessed zone such as "nova".
        flavor = self.flavors.first()
        servers = [self._fake_server(None, flavor.id, 'srv-build'),
                   self._fake_server('az-1', flavor.id, 'srv-1')]
        volumes = [self._fake_volume('v1', None, 5)]
        self._stub_api_calls(az_servers=servers, az_volumes=volumes)

        res = self.client.get(INDEX_URL)

        az_charts = res.context['az_charts']
        self.assertEqual(['az-1', None], [a['zone'] for a in az_charts])
        unassigned = az_charts[1]
        self.assertEqual(1, self._chart(self._section(unassigned, 'Compute'),
                                        'instances')['used'])
        self.assertEqual(5, self._chart(self._section(unassigned, 'Volume'),
                                        'gigabytes')['used'])
        # az-1 has no volume: a real zero, since Cinder answered.
        self.assertEqual(0, self._chart(self._section(az_charts[0], 'Volume'),
                                        'volumes')['used'])
        self.assertContains(res, 'Availability Zone: Not assigned')
        self.assertNotContains(res, 'Availability Zone: nova')
        self._check_api_calls()

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage_compute_error_is_partial(self):
        # Nova fails, Cinder works: compute values are left out (not shown
        # as zeros) and the page says the data is unavailable.
        volumes = [self._fake_volume('v1', 'az-1', 10)]
        self._stub_api_calls(az_volumes=volumes,
                             az_compute_exception=self.exceptions.nova)

        res = self.client.get(INDEX_URL)

        self.assertTrue(res.context['az_usage_partial'])
        self.assertEqual({'compute': True, 'volume': False},
                         res.context['az_usage_errors'])
        az_charts = res.context['az_charts']
        self.assertEqual(['az-1'], [a['zone'] for a in az_charts])
        self.assertEqual(['Volume'],
                         [str(s['title']) for s in az_charts[0]['charts']])
        self.assertContains(
            res, 'Compute usage per availability zone is unavailable.')
        self.mock_flavor_list.assert_not_called()
        self._check_api_calls()

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage_volume_error_is_partial(self):
        # A snapshot listing failure discards the whole volume collection,
        # so no half-counted volume totals are shown.
        flavor = self.flavors.first()
        servers = [self._fake_server('az-1', flavor.id, 'srv-1')]
        volumes = [self._fake_volume('v1', 'az-1', 10)]
        self._stub_api_calls(az_servers=servers, az_volumes=volumes)
        self.mock_volume_snapshot_list.side_effect = self.exceptions.cinder

        res = self.client.get(INDEX_URL)

        self.assertEqual({'compute': False, 'volume': True},
                         res.context['az_usage_errors'])
        az_charts = res.context['az_charts']
        self.assertEqual(['Compute'],
                         [str(s['title']) for s in az_charts[0]['charts']])
        self.assertContains(
            res, 'Volume usage per availability zone is unavailable.')
        self._check_api_calls()

    def test_az_usage_disabled_by_default(self):
        # OVERVIEW_SHOW_AZ_USAGE is opt-in: no per-AZ API call by default.
        self._stub_api_calls()

        res = self.client.get(INDEX_URL)
        self.assertFalse(res.context['az_usage_enabled'])
        self.assertNotIn('az_charts', res.context)
        self.mock_get_novaclient_with_locked_status.assert_not_called()
        self.mock_flavor_list.assert_not_called()
        self.mock_volume_list.assert_not_called()
        self.mock_volume_snapshot_list.assert_not_called()
        self._check_api_calls()

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage_not_collected_for_csv(self):
        # The CSV export never shows the per-AZ breakdown.
        self._stub_api_calls()

        res = self.client.get(INDEX_URL + "?format=csv")
        self.assertTemplateUsed(res, 'project/overview/usage.csv')
        self.assertFalse(res.context['az_usage_enabled'])
        self.mock_get_novaclient_with_locked_status.assert_not_called()
        self.mock_volume_list.assert_not_called()
        self._check_api_calls()

    @override_settings(OVERVIEW_SHOW_AZ_USAGE=True)
    def test_az_usage_embedded_flavor_skips_flavor_list(self):
        # Nova >= 2.47 embeds vcpus/ram in the server: no flavor catalogue.
        server = self._fake_server('az-1', None, 'srv-1')
        server.flavor = {'original_name': 'm1.small', 'vcpus': 2,
                         'ram': 2048, 'disk': 20, 'ephemeral': 0,
                         'swap': 0, 'extra_specs': {}}
        self._stub_api_calls(az_servers=[server])

        res = self.client.get(INDEX_URL)

        compute = self._section(res.context['az_charts'][0], 'Compute')
        self.assertEqual(2, self._chart(compute, 'cores')['used'])
        self.assertEqual(2048, self._chart(compute, 'ram')['used'])
        self.mock_flavor_list.assert_not_called()
        self._check_api_calls()


class AZChartsTests(test.TestCase):

    def test_az_without_charts_is_not_listed(self):
        # Limits without any AZ-scoped key: nothing to draw for the AZ.
        usage_by_az = {'az-1': {'instances': 1, 'cores': 2, 'ram': 512}}
        errors = {'compute': False, 'volume': False}
        with mock.patch.object(az_usage, 'get_az_usage',
                               return_value=(usage_by_az, errors)):
            charts, result_errors = az_usage.build_az_charts(
                mock.sentinel.request, {'floatingip': {'quota': 10}})
        self.assertEqual([], charts)
        self.assertEqual(errors, result_errors)

    def test_az_lists_chart_types(self):
        usage_by_az = {'az-1': {'cores': 2}}
        errors = {'compute': False, 'volume': False}
        limits = {'cores': {'used': 2, 'quota': 20}}
        with mock.patch.object(az_usage, 'get_az_usage',
                               return_value=(usage_by_az, errors)):
            charts, _errors = az_usage.build_az_charts(
                mock.sentinel.request, limits)
        self.assertEqual(['cores'], charts[0]['types'])


# The test settings do not enable horizon.themes.ThemeTemplateLoader or
# ThemeMiddleware, so a request cannot be rendered with the MyCloud theme.
# These tests render the MyCloud templates themselves through an engine
# that searches the theme's template directory first (as the theme loader
# does) and otherwise uses the configured backend's libraries.
MYCLOUD_TEMPLATES = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', '..',
    'themes', 'mycloud', 'templates')


def _chart(chart_type, used, quota, name=None):
    return {'type': chart_type, 'name': name or chart_type, 'used': used,
            'quota': quota, 'used_display': str(used),
            'quota_display': quota, 'text': 'Used'}


class MyCloudOverviewTemplateTests(test.TestCase):

    def _render(self, template_name, context):
        # Same tag libraries and builtins as the configured Django backend
        # (a bare Engine knows none of the installed apps' libraries), with
        # the MyCloud template directory searched first.
        # The assertions compare English strings ("No limit", "Not assigned",
        # the partial-data warnings), so the locale is pinned to English
        # whatever LANGUAGE_CODE the test settings use.
        configured = template.engines['django'].engine
        engine = template.Engine(
            dirs=[os.path.abspath(MYCLOUD_TEMPLATES)] + list(configured.dirs),
            app_dirs=True,
            libraries=configured.libraries,
            builtins=configured.builtins)
        with translation.override('en'):
            return engine.get_template(template_name).render(
                template.Context(context))

    def test_unlimited_quota_has_no_meter(self):
        inf = float('inf')
        charts = [{'title': 'Compute',
                   'charts': [_chart('instances', 3, inf),
                              _chart('cores', 6, inf),
                              _chart('ram', 2048, inf)]}]
        for name in ('horizon/common/_limit_summary.html',
                     'horizon/common/_quota_summary.html'):
            html = self._render(name, {'charts': charts})
            self.assertIn('No limit', html)
            self.assertNotIn('scaleX(', html)
            self.assertNotIn('true]', html)

    def test_cinder_disabled_drops_storage_card(self):
        charts = [{'title': 'Compute',
                   'charts': [_chart('instances', 1, 10),
                              _chart('cores', 2, 20),
                              _chart('ram', 512, 51200)]},
                  {'title': 'Network',
                   'charts': [_chart('security_group_rule', 4, 100)]}]
        html = self._render('horizon/common/_limit_summary.html',
                            {'charts': charts})
        self.assertEqual(3, html.count('mc-stat--key'))
        self.assertNotIn('Storage', html)
        self.assertNotIn('security_group_rule', html)

    def _render_az(self, az_charts, compute_error=False, volume_error=False):
        partial = compute_error or volume_error
        return self._render('horizon/common/_az_limit_summary.html',
                            {'az_usage_enabled': True,
                             'az_charts': az_charts,
                             'az_usage_errors': {'compute': compute_error,
                                                 'volume': volume_error},
                             'az_usage_partial': partial})

    def _az_rows(self, html):
        # One <tr class="mc-az-row ..."> per availability zone.
        return html.split('<tr class="mc-az-row')[1:]

    def test_az_without_drawable_chart_has_no_row(self):
        az_charts = [{'zone': 'az-1',
                      'charts': [{'title': 'Volume',
                                  'charts': [_chart('volumes', 1, 10)]}],
                      'types': ['volumes']}]
        html = self._render_az(az_charts)
        self.assertEqual([], self._az_rows(html))

    def test_az_table_columns_in_order(self):
        az_charts = [{'zone': 'az-1',
                      'charts': [{'title': 'Compute',
                                  'charts': [_chart('instances', 2, 10),
                                             _chart('cores', 4, 20),
                                             _chart('ram', 1024, 51200)]},
                                 {'title': 'Volume',
                                  'charts': [_chart('gigabytes', 30, 1000)]}],
                      'types': ['instances', 'cores', 'ram', 'gigabytes']}]
        html = self._render_az(az_charts)
        head = html.split('<thead>')[1].split('</thead>')[0]
        cols = [part.split('"')[0]
                for part in head.split('data-mc-az-col="')[1:]]
        self.assertEqual(['instances', 'cores', 'ram', 'gigabytes'], cols)
        rows = self._az_rows(html)
        self.assertEqual(1, len(rows))
        cells = [part.split('"')[0]
                 for part in rows[0].split('data-mc-az-col="')[1:]]
        self.assertEqual(['instances', 'cores', 'ram', 'gigabytes'], cells)
        self.assertIn('az-1', rows[0])
        self.assertIn('/ 1000', rows[0])
        self.assertEqual(4, rows[0].count('scaleX('))

    def test_az_columns_follow_type_not_input_order(self):
        # Volume section first and every chart list reversed: each cell must
        # still land in its own column with its own value.
        az_charts = [{'zone': 'az-1',
                      'charts': [{'title': 'Volume',
                                  'charts': [_chart('gigabytes', 30, 1000)]},
                                 {'title': 'Compute',
                                  'charts': [_chart('ram', 1024, 51200),
                                             _chart('cores', 4, 20),
                                             _chart('instances', 2, 10)]}],
                      'types': ['gigabytes', 'ram', 'cores', 'instances']}]
        row = self._az_rows(self._render_az(az_charts))[0]
        cells = {}
        for part in row.split('data-mc-az-col="')[1:]:
            col, rest = part.split('"', 1)
            cells[col] = rest.split('<span class="mc-az-val">')[1].split(
                '</span></span>')[0]
        self.assertEqual(['instances', 'cores', 'ram', 'gigabytes'],
                         list(cells))
        self.assertEqual('2 <span class="mc-quota-den">/ 10',
                         cells['instances'])
        self.assertEqual('4 <span class="mc-quota-den">/ 20', cells['cores'])
        self.assertEqual('1024 <span class="mc-quota-den">/ 51200',
                         cells['ram'])
        self.assertEqual('30 <span class="mc-quota-den">/ 1000',
                         cells['gigabytes'])

    def test_az_missing_service_shows_dash_not_zero(self):
        # Cinder disabled: no volume chart for the AZ.
        az_charts = [{'zone': 'az-1',
                      'charts': [{'title': 'Compute',
                                  'charts': [_chart('instances', 1, 10),
                                             _chart('cores', 2, 20),
                                             _chart('ram', 512, 51200)]}],
                      'types': ['instances', 'cores', 'ram']}]
        row = self._az_rows(self._render_az(az_charts))[0]
        volumes = row.split('data-mc-az-col="gigabytes"')[1]
        self.assertIn('mc-az-missing', row)
        self.assertTrue(volumes.lstrip('>').startswith('&mdash;'))
        self.assertEqual(3, row.count('scaleX('))

    def test_az_unlimited_quota_has_no_meter(self):
        inf = float('inf')
        az_charts = [{'zone': 'az-1',
                      'charts': [{'title': 'Compute',
                                  'charts': [_chart('cores', 6, inf)]}],
                      'types': ['cores']}]
        row = self._az_rows(self._render_az(az_charts))[0]
        self.assertIn('No limit', row)
        self.assertNotIn('scaleX(', row)
        self.assertNotIn('/ inf', row)

    def test_az_unassigned_bucket_is_last_and_muted(self):
        # The aggregation hands the unassigned bucket over FIRST; the chart
        # builder must still put it after the named zones.
        usage_by_az = {None: {'cores': 2}, 'az-1': {'cores': 1}}
        errors = {'compute': False, 'volume': False}
        limits = {'cores': {'used': 3, 'quota': 20}}
        with mock.patch.object(az_usage, 'get_az_usage',
                               return_value=(usage_by_az, errors)):
            az_charts, _errors = az_usage.build_az_charts(
                mock.sentinel.request, limits)
        self.assertEqual(['az-1', None], [az['zone'] for az in az_charts])
        rows = self._az_rows(self._render_az(az_charts))
        self.assertEqual(2, len(rows))
        self.assertIn('az-1', rows[0])
        self.assertTrue(rows[1].startswith(' mc-az-unassigned'))
        self.assertIn('Not assigned', rows[1])

    def test_az_partial_data_keeps_rows_and_warning(self):
        az_charts = [{'zone': 'az-1',
                      'charts': [{'title': 'Compute',
                                  'charts': [_chart('cores', 1, 20)]}],
                      'types': ['cores']}]
        html = self._render_az(az_charts, volume_error=True)
        self.assertIn('Volume usage per availability zone is unavailable.',
                      html)
        self.assertNotIn('Compute usage per availability zone', html)
        self.assertEqual(1, len(self._az_rows(html)))

    def test_az_partial_without_rows_hides_empty_message(self):
        html = self._render_az([], compute_error=True)
        self.assertIn('Compute usage per availability zone is unavailable.',
                      html)
        self.assertNotIn('No availability zone usage data', html)

    def test_kpi_meter_only_for_finite_quota(self):
        inf = float('inf')
        charts = [{'title': 'Compute',
                   'charts': [_chart('instances', 3, 10),
                              _chart('cores', 6, inf)]}]
        html = self._render('horizon/common/_limit_summary.html',
                            {'charts': charts})
        self.assertEqual(1, html.count('mc-stat-meter'))
        self.assertEqual(1, html.count('scaleX('))
