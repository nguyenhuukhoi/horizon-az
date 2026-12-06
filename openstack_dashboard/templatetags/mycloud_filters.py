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

import decimal
import json
import logging
import math
import re

from django.forms.utils import flatatt
from django import template
from django.utils import formats
from django.utils.html import format_html
from django.utils.safestring import mark_safe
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
        'hv_memory_group': _("RAM (used / committed)"),
        'hv_pcpus_group': _("pCPUs (used / committed · reserved · ratio)"),
        'hv_placement_unavailable': _("Placement data unavailable"),
        'hv_physical': _("physical"),
        'hv_ram': _("RAM"),
        'hv_reserved_ratio': _("reserved %(reserved)s · ratio %(ratio)s"),
        'hv_resource_providers': _("Resource Providers"),
        'hv_up_down': _("%(up)s up · %(down)s down"),
        'hv_vcpu': _("vCPU"),
        'hv_vcpus_group': _("vCPUs (used / committed)"),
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
    """Pill colour of an (English) status label.

    Same rules as classify() in mycloud-theme.js. Anything unknown stays
    muted (grey).
    """
    text = text.lower()
    for pattern, kind in _CLASSIFY:
        if pattern.search(text):
            return kind
    return 'muted'


@register.filter
def mycloud_status_kind(cell):
    """Pill colour for a plain-text Status / State / Power State cell.

    Returns '' when the cell is left as Horizon renders it: other columns,
    linked, inline-edit, list (wrap_list) or HTML cells, empty values.
    Cells of a status=True column follow Horizon's status class first:
    status_down -> err, not in status_choices (transitional, Horizon's
    "warning") -> info; otherwise the label. The Admin > Hypervisors
    Compute Host table has its own rule (R20-12): there both columns are
    two-value choices and "up" really means the service runs, so Status is
    info / muted (disabled) and State is ok / err (down).
    """
    try:
        column = cell.column
        if column.name not in _STATUS_COLUMNS:
            return ''
        if cell.url or getattr(cell, 'inline_edit_available', False):
            return ''
        # A list-valued cell (wrap_list) is rendered inside <ul> by the
        # template; a pill around it would wrap the whole list.
        if getattr(cell, 'wrap_list', False):
            return ''
        value = cell.value
        text = '' if value is None else str(value)
        if _HTML_TAG.search(text):
            return ''
        text = text.strip()
        if not text:
            return ''
        if column.table.name == 'compute_host':
            if column.name == 'status':
                return 'muted' if cell.status is False else 'info'
            if column.name == 'state':
                return 'err' if cell.status is False else 'ok'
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
def mycloud_card_title(context, fallback=None):
    """Heading of the leading card of a carded detail overview (R20-11).

    The resource type, taken from the breadcrumb's last link (the list name,
    already translated); English plurals are singularised (Volumes ->
    Volume, RBAC Policies -> RBAC Policy), other languages keep the list
    name. Same rule the theme script applied after the first paint.

    Most overviews are rendered by a detail tab, whose template context has
    no request (Horizon's Tab.render), so the breadcrumb cannot be built
    there; the template then passes what that breadcrumb's last link says:
    the panel name, or the network for a Subnet / Port.
    """
    crumbs = []
    if getattr(context, 'request', None) is not None:
        try:
            crumbs = breadcrumb_nav(context)['breadcrumb']
        except Exception as e:
            LOG.debug("MyCloud: no breadcrumb for the card title: %s", e)
    title = str(fallback or '').strip() if not crumbs else ''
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


# ---------------------------------------------------------------------------
# R20-12: Admin > Compute > Hypervisors drawn by the templates. The meters,
# the extra vCPU column, the folded columns, the panel heads and the summary
# cards used to be built by mycloud-theme.js after the first paint; the
# numbers, formats and colours below are the same as that script's
# (fmtNum / fmtMB / fmtGB, pct, meterClass, capacityMeter).
# ---------------------------------------------------------------------------
_NONE = '–'
_HV_TABLES = ('hypervisors', 'providers', 'compute_host')
_PROVIDER_GROUPS = (
    ('vcpus', ('vcpus_used', 'vcpus_reserved', 'vcpus', 'vcpus_ar'),
     'num'),
    ('pcpus', ('pcpus_used', 'pcpus_reserved', 'pcpus', 'pcpus_ar'),
     'num'),
    ('memory_mb', ('memory_used', 'memory_reserved', 'memory', 'memory_ar'),
     'mb'),
    ('disk_gb', ('disk_used', 'disk_reserved', 'disk', 'disk_ar'), 'gb'),
)


def _group_label(key):
    return {
        'vcpus': _("vCPUs (used / committed)"),
        'pcpus': _("pCPUs (used / committed · reserved · ratio)"),
        'memory_mb': _("RAM (used / committed)"),
        'disk_gb': _("Storage (used / committed · reserved · ratio)"),
    }[key]


def _is_num(value):
    return value is not None and not isinstance(value, bool)


def _fmt_num(value, digits=0):
    """Number.toLocaleString(lang, {maximumFractionDigits: digits})."""
    if not _is_num(value):
        return _NONE
    # The exact binary value, as Intl.NumberFormat rounds it (2.005 -> 2).
    rounded = decimal.Decimal(float(value)).quantize(
        decimal.Decimal(1).scaleb(-digits), rounding=decimal.ROUND_HALF_UP)
    places = 0
    while places < digits and rounded != rounded.quantize(
            decimal.Decimal(1).scaleb(-places),
            rounding=decimal.ROUND_HALF_UP):
        places += 1
    return formats.number_format(rounded, decimal_pos=places,
                                 use_l10n=True, force_grouping=True)


def _fmt_mb(mb):
    if not _is_num(mb):
        return _NONE
    gb = mb / 1024
    if gb >= 1024:
        return _fmt_num(gb / 1024, 1) + 'TB'
    if gb >= 100:
        return _fmt_num(gb, 0) + 'GB'
    return _fmt_num(gb, 1) + 'GB'


def _fmt_gb(gb):
    if not _is_num(gb):
        return _NONE
    if gb >= 1024:
        return _fmt_num(gb / 1024, 1) + 'TB'
    return _fmt_num(gb, 0) + 'GB'


_FMT = {'num': _fmt_num, 'mb': _fmt_mb, 'gb': _fmt_gb}


def _pct(used, total):
    """Math.max(0, Math.round(used / total * 100)), or None."""
    if not _is_num(used) or not _is_num(total) or total <= 0:
        return None
    return max(0, int(math.floor(used / total * 100 + 0.5)))


def _meter_class(value):
    if value >= 90:
        return 'is-danger'
    if value >= 75:
        return 'is-warn'
    return 'is-ok'


def _scale(value):
    """Math.min(value, 100) / 100 as JavaScript prints it."""
    text = repr(min(value, 100) / 100)
    return text[:-2] if text.endswith('.0') else text


def _meter_html(used_text, total_text, value, cls, meta=None, neutral=False):
    bar = ''
    if value is not None:
        bar = format_html(
            '<div class="mc-meter" aria-hidden="true"><i class="{}" '
            'style="transform:scaleX({})"></i></div>',
            'is-neutral' if neutral else _meter_class(value), _scale(value))
    return format_html(
        '<div class="{}"><div class="mc-hv-meter-line"><span>{} / {}</span>'
        '<span class="mc-hv-pct">{}</span></div>{}{}</div>',
        cls, used_text, total_text,
        _NONE if value is None else '%s%%' % value, bar,
        format_html('<div class="mc-hv-provider-meta">{}</div>', meta)
        if meta else '')


def _capacity_meter(used, physical, committed, fmt):
    used = used if _is_num(used) else 0
    if _is_num(committed):
        return _meter_html(fmt(used), fmt(committed), _pct(used, committed),
                           'mc-hv-meter')
    return _meter_html(fmt(used), fmt(physical), _pct(used, physical),
                       'mc-hv-meter', _("physical"), True)


def _provider_for_host(providers, host):
    """Placement provider of a hypervisor host name.

    Exact (case-insensitive) provider name first; the short host name only
    when exactly one provider has it.
    """
    target = str(host or '').strip().lower()
    if not target:
        return None
    short = target.split('.')[0]
    matches = []
    for provider in providers:
        name = str(provider.get('name') or '').strip().lower()
        if name == target:
            return provider
        if name.split('.')[0] == short:
            matches.append(provider)
    return matches[0] if len(matches) == 1 else None


def _request_providers(request):
    """Placement providers of this page, as _provider_entry dicts.

    Only what admin/hypervisors/index.html already has and hands over
    (mycloud_hv_prime); the tags never call an API themselves. A table
    rendered without it (Horizon's AJAX render of a single tab, which skips
    the page template) gets no providers, so its meters show the physical
    totals in the neutral colour and the vCPU column shows the dash.
    """
    return getattr(request, '_mc_hv_providers', None) or []


@register.simple_tag
def mycloud_hv_prime(tab_group=None, providers=None):
    """Hand the page's Placement providers to the table templates."""
    request = getattr(tab_group, 'request', None)
    if request is not None:
        try:
            request._mc_hv_providers = [_provider_entry(p)
                                        for p in providers or []]
        except AttributeError:
            pass
    return ''


def _hv_plan(table):
    """What the theme changes in one Hypervisors-page table, or None.

    Computed once per table object: header labels, folded (hidden) columns
    and, for the Resource Provider table, which resource groups have
    capacity data in at least one row.
    """
    plan = getattr(table, '_mc_hv_plan', False)
    if plan is not False:
        return plan
    plan = None
    try:
        name = table.name
        cols = table.columns
        if name == 'hypervisors' and all(
                c in cols for c in ('hostname', 'memory_used', 'memory',
                                    'local_used', 'local')):
            plan = {'kind': name,
                    'labels': {'memory_used': _("RAM"),
                               'local_used': _("Local Storage")},
                    'hidden': {'memory', 'local'},
                    'classes': 'mc-hv-enhanced',
                    'providers': _request_providers(table.request)}
        elif name == 'providers' and 'name' in cols:
            data = [_provider_entry(d) for d in table.data or []]
            labels, hidden, groups = {}, set(), {}
            for key, names, fmt in _PROVIDER_GROUPS:
                if names[0] not in cols:
                    continue
                if any(_is_num(d[key + '_capacity']) for d in data):
                    groups[names[0]] = (key, fmt)
                    labels[names[0]] = _group_label(key)
                    hidden.update(n for n in names[1:] if n in cols)
            plan = {'kind': name, 'labels': labels, 'hidden': hidden,
                    'groups': groups, 'classes': 'mc-hv-provider-enhanced'}
        elif name == 'compute_host' and 'host' in cols:
            plan = {'kind': name, 'labels': {}, 'hidden': set(),
                    'classes': 'mc-hv-compute-enhanced'}
    except Exception as e:  # never break a table over its decoration
        LOG.debug("MyCloud: Hypervisors table left as is: %s", e)
        plan = None
    try:
        table._mc_hv_plan = plan
    except AttributeError:
        pass
    return plan


def _table_plan(table):
    return _hv_plan(table) if getattr(table, 'name', None) in _HV_TABLES \
        else None


def _attrs(element, extra_class=''):
    attrs = element.get_final_attrs()
    if extra_class:
        attrs['class'] = ' '.join(c for c in (attrs.get('class'), extra_class)
                                  if c)
    return flatatt(attrs)


@register.simple_tag
def mycloud_hv_table_class(table):
    """Extra classes of the <table> element ('' for other tables)."""
    plan = _table_plan(table)
    return plan['classes'] if plan else ''


@register.simple_tag
def mycloud_hv_table_attrs(table):
    plan = _table_plan(table)
    return mark_safe(' data-mc-vcpu="1"') if (
        plan and plan['kind'] == 'hypervisors') else ''


@register.simple_tag
def mycloud_hv_head(table):
    """Card head of a Hypervisors-page table.

    "Hosts · N hosts", "Resource Providers" / "Compute Hosts" + filter box,
    rendered as the first child of the table wrapper.
    """
    plan = _table_plan(table)
    if not plan:
        return ''
    count = ''
    actions = ''
    if plan['kind'] == 'hypervisors':
        title = _("Hosts")
        n = len(table.data or [])
        count = format_html(
            '<span class="mc-hv-count">{}</span>',
            (_("%(count)s host") if n == 1 else _("%(count)s hosts")) %
            {'count': n})
    else:
        title = (_("Resource Providers") if plan['kind'] == 'providers'
                 else _("Compute Hosts"))
        uid = 'mc-hv-filter-%s' % table.slugify_name()
        actions = format_html(
            '<div class="mc-hv-table-actions"><label class="mc-hv-filter" '
            'for="{}"><input id="{}" type="search" name="mc-hv-filter" '
            'autocomplete="off" placeholder="{}" aria-label="{}" '
            'data-mc-hv-filter></label></div>',
            uid, uid, _("Filter hosts…"), _("Filter"))
    return format_html(
        '<div class="mc-hv-table-head"><div class="mc-hv-table-title">{}'
        '</div>{}{}</div>', title, count, actions)


@register.simple_tag
def mycloud_hv_th(column):
    """The <th> of a Hypervisors-page table column.

    Two cells before RAM (the added vCPU column); '' for every other table.
    """
    plan = _table_plan(column.table)
    if not plan:
        return ''
    name = column.name
    extra = ''
    if plan['kind'] == 'hypervisors' and name == 'memory_used':
        extra = format_html('<th{} data-mc-col="mc_vcpu">{}</th>',
                            _attrs(column), _("vCPU"))
    label = plan['labels'].get(name)
    hide = 'mc-hv-col-hide' if name in plan['hidden'] else ''
    if label is None:
        help_icon = ''
        if column.help_text:
            help_icon = format_html(
                '<span class="help-icon" data-toggle="tooltip" title="{}">'
                '<span class="fa fa-question-circle"></span></span>',
                column.help_text)
        label = format_html('{}{}', column, help_icon)
    return format_html('{}<th{} data-mc-col="{}">{}</th>', extra,
                       _attrs(column, hide), name, label)


def _hv_cell_content(plan, cell):
    """(extra td class, content) of one cell; content None = Horizon's."""
    name = cell.column.name
    if name in plan['hidden']:
        return 'mc-hv-col-hide', None
    kind = plan['kind']
    if kind == 'hypervisors':
        datum = cell.datum
        if name == 'hostname':
            return '', format_html(
                '<span class="mc-hv-host"><span class="mc-hv-dot"></span>'
                '<span>{}</span></span>', cell.value)
        if name == 'hypervisor_type':
            return '', format_html('<span class="mc-hv-tag">{}</span>',
                                   ' '.join(str(cell.value or '').split()))
        if name == 'running_vms':
            return 'mc-hv-instances', None
        if name == 'memory_used':
            provider = _provider_for_host(
                plan['providers'], _field(datum, 'hypervisor_hostname'))
            return '', _capacity_meter(
                _number(_field(datum, 'memory_mb_used')),
                _number(_field(datum, 'memory_mb')),
                provider and provider.get('memory_mb_capacity'), _fmt_mb)
        if name == 'local_used':
            used = _number(_field(datum, 'local_gb_used'))
            total = _number(_field(datum, 'local_gb'))
            return '', _meter_html(_fmt_gb(used), _fmt_gb(total),
                                   _pct(used, total), 'mc-hv-meter')
    elif kind == 'providers' and name in plan['groups']:
        key, fmt_name = plan['groups'][name]
        fmt = _FMT[fmt_name]
        entry = _provider_entry(cell.datum)
        capacity = entry[key + '_capacity']
        if _is_num(capacity):
            used = entry[key + '_used']
            used = used if _is_num(used) else 0
            fields = {
                'reserved': fmt(entry[key + '_reserved']),
                'ratio': _fmt_num(entry[key + '_ar'], 2)}
            if key in ('vcpus', 'memory_mb'):
                # Placement inventory before the allocation ratio; keep it
                # alongside the used / committed meter without another column.
                fields['total'] = fmt(entry[key])
                meta = _("total %(total)s · reserved %(reserved)s · "
                         "ratio %(ratio)s") % fields
            else:
                meta = _("reserved %(reserved)s · ratio %(ratio)s") % fields
            return '', _meter_html(fmt(used), fmt(capacity),
                                   _pct(used, capacity),
                                   'mc-hv-provider-meter', meta)
    return '', None


def _vcpu_td(plan, cell):
    provider = _provider_for_host(
        plan['providers'], _field(cell.datum, 'hypervisor_hostname'))
    has_vcpu = provider is not None and (
        _is_num(provider.get('vcpus_capacity')) and
        provider['vcpus_capacity'] > 0 or
        _is_num(provider.get('vcpus')) and provider['vcpus'] > 0)
    if not has_vcpu:
        return format_html('<td data-mc-vcpu="1">{}</td>', _NONE)
    return format_html('<td data-mc-vcpu="1">{}</td>', _capacity_meter(
        provider.get('vcpus_used'), provider.get('vcpus'),
        provider.get('vcpus_capacity'), _fmt_num))


@register.simple_tag
def mycloud_hv_td(cell):
    """The <td> of a Hypervisors-page table cell.

    Two cells before RAM (the added vCPU cell); '' for every other table
    and for cells kept exactly as Horizon renders them.
    """
    try:
        plan = _table_plan(cell.column.table)
        if not plan or getattr(cell, 'inline_edit_available', False):
            return ''
        extra_class, content = _hv_cell_content(plan, cell)
        vcpu = ''
        if plan['kind'] == 'hypervisors' and cell.column.name == 'memory_used':
            vcpu = _vcpu_td(plan, cell)
        if content is None and not extra_class and not vcpu:
            return ''
        if content is None:
            content = format_html('{}', cell.value)
        return format_html('{}<td{}>{}</td>', vcpu,
                           _attrs(cell, extra_class), content)
    except Exception as e:  # never break a table over a meter
        LOG.debug("MyCloud: Hypervisors cell left as is: %s", e)
        return ''


def _compute_states(tab_group):
    """(up, down) of the Compute Host tab's State column, or None."""
    try:
        tab = tab_group.get_tab('compute_host')
        table = tab.get_context_data(tab.request)['compute_host_table']
        if 'state' not in table.columns:
            return None
        up = down = 0
        for row in table.get_rows():
            if row.cells['state'].status is False:
                down += 1
            else:
                up += 1
        return up, down
    except Exception as e:
        LOG.debug("MyCloud: no compute host states: %s", e)
        return None


@register.simple_tag
def mycloud_batch_idle(rows):
    """Whether a table's batch actions start disabled (R21-01).

    True when at least one row has a selection checkbox (its multi_select
    cell is not empty: Horizon leaves it empty when the row cannot be
    selected). Rows are never checked on the server, so horizon.tables.js
    will disable the batch buttons as soon as it runs; an empty table or
    one without selectable rows keeps them enabled, as the script does.
    """
    try:
        for row in rows or []:
            cell = row.cells.get('multi_select')
            if cell is not None and cell.data:
                return True
    except Exception as e:
        LOG.debug("MyCloud: batch state unknown: %s", e)
    return False


def _active_provider_rows(tab_group):
    """Rows of the Resource Provider tab when it is the tab shown at load.

    Horizon loads that tab only when it is selected (?tab=...__provider);
    its table data is then already loaded and is the same set the theme
    script reads from the rows (data-mc-raw). None otherwise.
    """
    try:
        tab = tab_group.get_tab('provider')
        if tab is None or not tab.is_active():
            return None
        table = tab.get_context_data(tab.request)['providers_table']
        return [_provider_entry(d) for d in table.data or []]
    except Exception as e:
        LOG.debug("MyCloud: no Resource Provider rows: %s", e)
        return None


def _unavailable_card():
    return {'used': _NONE, 'total': _NONE,
            'trend': _("Placement data unavailable"), 'cls': ''}


def _card(used, total, fmt, neutral=False):
    value = _pct(used, total)
    if value is None:
        trend = _NONE
    else:
        trend = '%s%%' % value + (' ' + _("physical") if neutral else '')
    return {'used': fmt(used), 'total': fmt(total), 'trend': trend,
            'cls': '' if value is None or neutral else _meter_class(value)}


def _nova_card(used, physical, committed, fmt):
    if _is_num(committed):
        return _card(used, committed, fmt)
    return _card(used, physical, fmt, True)


def _placement_card(rows, key, fmt):
    capacity = _sum(rows, key + '_capacity')
    if not _is_num(capacity):
        return _unavailable_card()
    return _card(_sum(rows, key + '_used') or 0, capacity, fmt)


@register.simple_tag
def mycloud_hv_cards(stats=None, providers=None, tab_group=None):
    """Summary cards of the Hypervisors page.

    As the theme script draws them for the tab shown at load (R20-12,
    R20c P2-3):

    * Hypervisor / Compute Host tab: Nova usage against the committed
      Placement capacity (total x allocation ratio, per placement.py) when
      known, else against the physical total (neutral, "physical");
    * Resource Provider tab: Placement usage against the committed capacity
      of the providers listed in that tab, or "Placement data unavailable".

    The host card says "N up · M down" when the Compute Host tab has rows.
    """
    phys = {}
    for name in ('vcpus', 'vcpus_used', 'memory_mb', 'memory_mb_used'):
        phys[name] = _number(_field(stats, name)) if stats else None
    rows = _active_provider_rows(tab_group) if tab_group else None
    if rows is not None:
        vcpu = _placement_card(rows, 'vcpus', _fmt_num)
        ram = _placement_card(rows, 'memory_mb', _fmt_mb)
    else:
        entries = [_provider_entry(p) for p in providers or []]
        vcpu = _nova_card(phys['vcpus_used'], phys['vcpus'],
                          _sum(entries, 'vcpus_capacity'), _fmt_num)
        ram = _nova_card(phys['memory_mb_used'], phys['memory_mb'],
                         _sum(entries, 'memory_mb_capacity'), _fmt_mb)
    hosts = None
    states = _compute_states(tab_group) if tab_group else None
    if states and (states[0] or states[1]):
        hosts = _("%(up)s up · %(down)s down") % {'up': states[0],
                                                  'down': states[1]}
    return {'vcpu': vcpu, 'ram': ram, 'hosts': hosts}
