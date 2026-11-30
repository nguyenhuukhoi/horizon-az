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
# The path is relative to STATIC_URL: theme static files are collected under
# THEME_COLLECTION_DIR ('themes' by default) only while 'mycloud' is listed
# in AVAILABLE_THEMES. If the theme is removed from AVAILABLE_THEMES, or
# THEME_COLLECTION_DIR is changed, disable or adapt this file as well
# (e.g. a copy in openstack_dashboard/local/enabled/ with DISABLED = True).
# Required for an enabled file that only adds assets: without DASHBOARD,
# PANEL, PANEL_GROUP or FEATURE, update_dashboards() skips the file
# (openstack_dashboard/utils/settings.py, import_dashboard_config).
FEATURE = True

ADD_JS_FILES = ['themes/mycloud/js/mycloud.js']
