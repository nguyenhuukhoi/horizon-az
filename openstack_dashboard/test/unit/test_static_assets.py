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

import os
import unittest


DASHBOARD_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                              '..', '..'))
MYCLOUD_ROOT = os.path.join(DASHBOARD_ROOT, 'themes', 'mycloud')


def _read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as f:
        return f.read()


class StaticAssetTests(unittest.TestCase):
    def test_fa_spin_animation_is_defined(self):
        content = _read(DASHBOARD_ROOT, 'static', 'dashboard', 'scss',
                        'components', '_icons.scss')

        self.assertIn('.fa-spin {', content)
        self.assertIn('animation: fa-spin 2s infinite linear;', content)
        self.assertIn('@keyframes fa-spin', content)

    def test_mycloud_sidebar_has_no_inline_script(self):
        content = _read(MYCLOUD_ROOT, 'templates', 'horizon', 'common',
                        '_sidebar.html')

        self.assertNotIn('<script', content)
        self.assertNotIn('<style', content)

    def test_mycloud_js_is_static_and_bundled(self):
        self.assertTrue(os.path.isfile(
            os.path.join(MYCLOUD_ROOT, 'static', 'js', 'mycloud.js')))
        scripts = _read(MYCLOUD_ROOT, 'templates', 'horizon', '_scripts.html')
        self.assertIn('{% block custom_js_files %}', scripts)
        self.assertIn('mycloud/js/mycloud.js', scripts)

    def test_hypervisor_row_data_is_built_after_tab_render(self):
        # The per-row JSON needs the Hypervisor table data, which is only
        # guaranteed to be loaded once the tab group has been rendered.
        content = _read(MYCLOUD_ROOT, 'templates', 'admin', 'hypervisors',
                        'index.html')
        render_at = content.index('{{ tab_group.render }}')
        rows_at = content.index(
            '{% mycloud_hv_data stats providers tab_group as mc_hv %}')
        self.assertLess(render_at, rows_at)
        self.assertLess(rows_at, content.index('json_script:"mc-hv-list"'))
