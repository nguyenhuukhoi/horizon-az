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

from unittest import mock

from django.test.utils import override_settings

from horizon import themes
from horizon.test import helpers as test
from horizon.utils import scss_filter


THEMES = [
    ('default', 'Default', 'themes/default'),
    ('material', 'Material', 'themes/material'),
]


@override_settings(AVAILABLE_THEMES=THEMES, DEFAULT_THEME='default')
class ScssFilterThemeTests(test.TestCase):

    def setUp(self):
        super().setUp()
        if hasattr(themes._local, 'theme'):
            del themes._local.theme

    def _theme_during_compile(self, attrs):
        seen = []

        def fake_compile(**kwargs):
            seen.append(scss_filter.theme())
            return 'compiled'

        with mock.patch.object(scss_filter.sass, 'compile',
                               side_effect=fake_compile):
            result = scss_filter.ScssFilter('a {}', attrs=attrs).input()
        self.assertEqual('compiled', result)
        return seen[0]

    def test_data_theme_selects_the_theme(self):
        # Offline compression does not set themes._local.theme per theme;
        # the <link data-theme> attribute does.
        theme = self._theme_during_compile({'data-theme': 'material'})
        self.assertEqual('material', theme)
        self.assertFalse(hasattr(themes._local, 'theme'))

    def test_previous_theme_is_restored(self):
        themes._local.theme = 'default'
        theme = self._theme_during_compile({'data-theme': 'material'})
        self.assertEqual('material', theme)
        self.assertEqual('default', themes._local.theme)
        del themes._local.theme

    def test_unknown_or_missing_theme_is_ignored(self):
        self.assertEqual('default',
                         self._theme_during_compile({'data-theme': 'nosuch'}))
        self.assertEqual('default', self._theme_during_compile(None))
