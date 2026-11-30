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

# Behaviour script of the MyCloud theme (openstack_dashboard/themes/mycloud).
#
# It is added to Horizon's common compressed JS bundle with ADD_JS_FILES,
# the only way for a theme to add JavaScript that is safe with offline
# compression: django-compressor generates each {% compress %} block once
# per template name, so a theme override of horizon/_scripts.html (or of any
# template holding a {% compress %} block) leaves the other themes without
# their bundle. The script is loaded with every theme and returns at once
# unless the page was rendered by the MyCloud theme.
#
# The file lives in the dashboard's own static directory
# (openstack_dashboard/static/dashboard/js/), not in the theme's static
# directory: theme static files are only collected for themes listed in
# AVAILABLE_THEMES (and not at all by the unit test settings), so this path
# resolves under any theme configuration.

# Required for an enabled file that only adds assets: without DASHBOARD,
# PANEL, PANEL_GROUP or FEATURE, update_dashboards() skips the file
# (openstack_dashboard/utils/settings.py, import_dashboard_config).
FEATURE = True

ADD_JS_FILES = ['dashboard/js/mycloud-theme.js']
