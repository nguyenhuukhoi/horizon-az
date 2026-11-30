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

from django import template
from django.utils import translation
from django.utils.translation import gettext as _

from horizon.utils.filters import parse_isotime


register = template.Library()
register.filter('parse_isotime', parse_isotime)


@register.simple_tag
def mycloud_i18n():
    """Return the translated labels used by the MyCloud theme JavaScript.

    The result is rendered with Django's ``json_script`` filter so the static
    script reads plain data instead of template-generated JavaScript.
    """
    return {
        'lang': translation.get_language() or '',
        'actions': _("Actions"),
        'back_to_list': _("Back to list"),
        'details': _("Details"),
        'filter': _("Filter"),
        'lb_filter_field': _("Name ="),
        'lb_filter_label': _("Filter load balancers"),
    }
