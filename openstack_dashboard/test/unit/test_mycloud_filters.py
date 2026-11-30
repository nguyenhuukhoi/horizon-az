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

import json
import unittest

from openstack_dashboard.templatetags import mycloud_filters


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
