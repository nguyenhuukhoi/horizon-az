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
import logging
import math
import re

from django import template
from django.utils import translation
from django.utils.translation import gettext as _

from horizon.templatetags.breadcrumb_nav import breadcrumb_nav
from horizon.utils.filters import parse_isotime


LOG = logging.getLogger(__name__)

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
        # Admin > Compute > Hypervisors
        'hv_compute_hosts': _("Compute Hosts"),
        'hv_disk_group': _("Storage (used / committed · reserved · ratio)"),
        'hv_filter_placeholder': _("Filter hosts…"),
        'hv_hosts': _("Hosts"),
        # The count is only known client-side: the script picks _one for 1
        # and _other otherwise.
        'hv_hosts_count_one': _("%(count)s host"),
        'hv_hosts_count_other': _("%(count)s hosts"),
        'hv_local_storage': _("Local Storage"),
        'hv_memory_group': _("RAM (used / committed · reserved · ratio)"),
        'hv_pcpus_group': _("pCPUs (used / committed · reserved · ratio)"),
        'hv_placement_unavailable': _("Placement data unavailable"),
        'hv_physical': _("physical"),
        'hv_ram': _("RAM"),
        'hv_reserved_ratio': _("reserved %(reserved)s · ratio %(ratio)s"),
        'hv_resource_providers': _("Resource Providers"),
        'hv_up_down': _("%(up)s up · %(down)s down"),
        'hv_vcpu': _("vCPU"),
        'hv_vcpus_group': _("vCPUs (used / committed · reserved · ratio)"),
        # Angular detail card headings
        'title_keypair': _("Key Pair"),
        'title_server_group': _("Server Group"),
        'title_trunk': _("Trunk"),
        # Octavia (Load Balancers) detail card headings
        'title_flavor': _("Flavor"),
        'title_health_monitor': _("Health Monitor"),
        'title_l7_policy': _("L7 Policy"),
        'title_l7_rule': _("L7 Rule"),
        'title_listener': _("Listener"),
        'title_load_balancer': _("Load Balancer"),
        'title_member': _("Member"),
        'title_pool': _("Pool"),
    }


def _number(value):
    """Return ``value`` as an int or a float for JSON, or None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return int(number) if number.is_integer() else number


def _field(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


_PROVIDER_FIELDS = ('vcpus_used', 'vcpus_reserved', 'vcpus', 'vcpus_ar',
                    'vcpus_capacity',
                    'pcpus_used', 'pcpus_reserved', 'pcpus', 'pcpus_ar',
                    'pcpus_capacity',
                    'memory_mb_used', 'memory_mb_reserved', 'memory_mb',
                    'memory_mb_ar', 'memory_mb_capacity',
                    'disk_gb_used', 'disk_gb_reserved', 'disk_gb',
                    'disk_gb_ar', 'disk_gb_capacity')

_HYPERVISOR_FIELDS = ('memory_mb_used', 'memory_mb',
                      'local_gb_used', 'local_gb')


def _provider_entry(provider):
    entry = {'uuid': _field(provider, 'uuid'),
             'name': _field(provider, 'name')}
    for name in _PROVIDER_FIELDS:
        entry[name] = _number(_field(provider, name))
    return entry


@register.filter
def mycloud_provider_json(provider):
    """Raw numbers of one Placement provider as JSON for a data attribute.

    Used by the theme's table row template for the Resource Provider tab,
    which Horizon loads by AJAX; the output is HTML-escaped by the template.
    A null capacity means the provider has no such inventory; 0 is a value.
    """
    return json.dumps(_provider_entry(provider))


def _hypervisor_rows(tab_group):
    """Raw numbers of the rows shown in the Hypervisor tab's table.

    The table comes from the tab's public context (TableTab provides
    "<table name>_table" and loads its data only once). The template calls
    this tag after rendering the tab group, so the data is already loaded.
    """
    try:
        tab = tab_group.get_tab('hypervisor')
        table = tab.get_context_data(tab.request)['hypervisors_table']
        hypervisors = table.data or []
    except (KeyError, AttributeError) as e:
        # No Hypervisor tab (not allowed/enabled) or no such table.
        LOG.debug("MyCloud: no hypervisor table data: %s", e)
        return []
    rows = []
    for hypervisor in hypervisors:
        row = {'id': str(table.get_object_id(hypervisor)),
               'host': _field(hypervisor, 'hypervisor_hostname')}
        for name in _HYPERVISOR_FIELDS:
            row[name] = _number(_field(hypervisor, name))
        rows.append(row)
    return rows


def _sum(entries, name):
    values = [e[name] for e in entries if e[name] is not None]
    return sum(values) if values else None


@register.simple_tag
def mycloud_hv_data(stats=None, providers=None, tab_group=None):
    """Return typed data for the MyCloud Hypervisors page.

    Plain dicts/lists of numbers, rendered with ``json_script`` so the theme
    JavaScript never parses localized table text:

    * ``phys``: Nova hypervisor statistics (physical totals);
    * ``prov``: one entry per Placement resource provider;
    * ``hv``: one entry per row of the Hypervisor table, keyed by the row's
      object id;
    * ``totals``: Placement sums used by the summary cards.
    """
    phys = {}
    for name in ('count', 'running_vms', 'vcpus', 'vcpus_used', 'memory_mb',
                 'memory_mb_used', 'local_gb', 'local_gb_used'):
        phys[name] = _number(_field(stats, name)) if stats else None
    prov = [_provider_entry(provider) for provider in providers or []]
    totals = {}
    for name in ('vcpus_used', 'vcpus_capacity', 'pcpus_used',
                 'pcpus_capacity', 'memory_mb_used', 'memory_mb_capacity'):
        totals[name] = _sum(prov, name)
    return {
        'phys': phys,
        'prov': prov,
        'hv': _hypervisor_rows(tab_group) if tab_group else [],
        'totals': totals,
    }


# R20-05: status pills rendered by the theme's horizon/common/
# _data_table_cell.html, so they are in the first paint and in Horizon's
# AJAX row updates (the row is re-rendered by the same template).
_STATUS_COLUMNS = ('status', 'state', 'power_state')
_HTML_TAG = re.compile(r'<[a-zA-Z/!]')
_CLASSIFY = (
    (re.compile(r'^available$'), 'ok'),
    (re.compile(r'^in[- ]use$'), 'info'),
    (re.compile(r'active|running|online|enabled|^up$'), 'ok'),
    (re.compile(r'offline|error|crash|fail|deleted|^down$'), 'err'),
    (re.compile(r'degraded|pending|paus|suspend|block'), 'warn'),
    (re.compile('build|reboot|rebuild|migrat|resiz|spawn|schedul|rescue|'
                'password|block device|networking|prepar|powering|image|'
                'verify'), 'info'),
)


def _classify(text):
    """Pill colour of an (English) status label; same rules as classify()
    in mycloud-theme.js. Anything unknown stays muted (grey)."""
    text = text.lower()
    for pattern, kind in _CLASSIFY:
        if pattern.search(text):
            return kind
    return 'muted'


@register.filter
def mycloud_status_kind(cell):
    """Pill colour for a plain-text Status / State / Power State cell.

    Returns '' when the cell is left as Horizon renders it: other columns,
    the Compute Host table (its own badges), linked, inline-edit or HTML
    cells, empty values. Cells of a status=True column follow Horizon's
    status class first: status_down -> err, not in status_choices
    (transitional, Horizon's "warning") -> info; otherwise the label.
    """
    try:
        column = cell.column
        if (column.name not in _STATUS_COLUMNS or
                column.table.name == 'compute_host'):
            return ''
        if cell.url or getattr(cell, 'inline_edit_available', False):
            return ''
        value = cell.value
        text = '' if value is None else str(value)
        if _HTML_TAG.search(text):
            return ''
        text = text.strip()
        if not text:
            return ''
        if column.status:
            status = cell.status
            if status is False:
                return 'err'
            if status is None:
                return 'info'
        return _classify(text)
    except Exception as e:  # never break a table over a colour
        LOG.debug("MyCloud: no status pill: %s", e)
        return ''


@register.simple_tag(takes_context=True)
def mycloud_back_url(context):
    """List URL for the detail header's "Back to list" link (R20-06).

    The last linked item of the page breadcrumb, built the same way as
    Horizon's breadcrumb_nav tag (panel, then any custom_breadcrumb), so the
    link points where the breadcrumb does. '' when there is none; the theme
    script then adds a history.back() button.
    """
    try:
        crumbs = breadcrumb_nav(context)['breadcrumb']
    except Exception as e:
        LOG.debug("MyCloud: no breadcrumb for Back to list: %s", e)
        return ''
    for _name, url in reversed(crumbs):
        if url:
            return url
    return ''


@register.simple_tag(takes_context=True)
def mycloud_card_title(context):
    """Heading of the leading card of a carded detail overview (R20-11).

    The resource type, taken from the breadcrumb's last link (the list name,
    already translated); English plurals are singularised (Volumes ->
    Volume, RBAC Policies -> RBAC Policy), other languages keep the list
    name. Same rule the theme script applied after the first paint.
    """
    try:
        crumbs = breadcrumb_nav(context)['breadcrumb']
    except Exception as e:
        LOG.debug("MyCloud: no breadcrumb for the card title: %s", e)
        crumbs = []
    title = ''
    for name, url in reversed(crumbs):
        if url:
            title = str(name or '').strip()
            break
    if not title:
        return _("Details")
    if not (translation.get_language() or 'en').lower().startswith('en'):
        return title
    if title.lower().endswith('ies'):
        return title[:-3] + 'y'
    if title.lower().endswith('s'):
        return title[:-1]
    return title
