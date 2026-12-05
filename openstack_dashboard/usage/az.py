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

"""Aggregate the current project's resource usage per availability zone.

OpenStack quotas/limits are project-scoped, not AZ-scoped, so the per-AZ
"used" values cannot be obtained from the limits API.  Instead we aggregate
the project's actual resources (servers, volumes, snapshots) grouped by their
availability zone, and reuse the project quota as the (shared) denominator for
every AZ so the charts match the existing "Used X of Y" donuts.

Security note: every API call here is scoped to the requesting user's project
token.  We never pass ``all_tenants`` (which is admin-only); doing so would
leak other tenants' resources.
"""

import collections
import logging

from django.contrib.humanize.templatetags import humanize as humanize_filters
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from openstack_dashboard import api
from openstack_dashboard.dashboards.project.instances import utils as \
    instance_utils
from openstack_dashboard.usage import views as usage_views

LOG = logging.getLogger(__name__)

# Bucket for resources that report no availability zone (for example a server
# that is still being scheduled).  Templates render it as "Not assigned"; it
# is never folded into a real zone such as "nova".
UNASSIGNED_AZ = None

# Only Compute and Volume resources are meaningful per AZ.  Network resources
# (floating IPs, security groups, ...) are not AZ-scoped, so we filter them out
# by quota key (locale-independent, unlike comparing section titles).
COMPUTE_KEYS = ('instances', 'cores', 'ram')
VOLUME_KEYS = ('volumes', 'snapshots', 'gigabytes')
AZ_QUOTA_KEYS = COMPUTE_KEYS + VOLUME_KEYS

# Per-AZ labels that differ from the project-wide chart labels.  The AZ
# "gigabytes" value only adds up volume sizes (snapshots are counted, not
# sized), so it must not be presented as the whole storage quota usage.
AZ_CHART_LABELS = {
    'gigabytes': _("Volumes (GB)"),
}


def _list_servers(request):
    """Return every server of the current project, across all pages.

    ``limit=-1`` makes novaclient follow the pagination links until the last
    page, so a project with more servers than Nova's ``max_limit`` is counted
    in full.  Only ``project_id`` is passed, never ``all_tenants``.
    """
    client = api.nova.get_novaclient_with_locked_status(request)
    servers = client.servers.list(
        detailed=True,
        search_opts={'project_id': request.user.tenant_id},
        limit=-1)
    return [api.nova.Server(s, request) for s in servers]


def _flavor_needs_lookup(server):
    flavor = getattr(server, 'flavor', None) or {}
    return not ('vcpus' in flavor and 'ram' in flavor)


def _collect_compute(request):
    usage = collections.defaultdict(lambda: dict.fromkeys(COMPUTE_KEYS, 0))
    servers = _list_servers(request)
    if not servers:
        return usage
    # Nova >= 2.47 embeds the flavor (vcpus, ram, ...) in each server;
    # older microversions only give its id. The flavor catalogue is fetched
    # only when some server needs it, so a flavor-list failure cannot hide
    # usage that is already known.
    flavors = {}
    if any(_flavor_needs_lookup(server) for server in servers):
        flavors = {f.id: f for f in api.nova.flavor_list(request)}
    for server in servers:
        zone = getattr(server, 'OS-EXT-AZ:availability_zone', None) or \
            UNASSIGNED_AZ
        # resolve_flavor handles every Nova microversion and falls back to a
        # zero-valued flavor if the flavor was deleted.
        flavor = instance_utils.resolve_flavor(request, server, flavors)
        bucket = usage[zone]
        bucket['instances'] += 1
        bucket['cores'] += getattr(flavor, 'vcpus', 0) or 0
        bucket['ram'] += getattr(flavor, 'ram', 0) or 0
    return usage


def _collect_volume(request):
    # Tenant isolation: volume_list()/volume_snapshot_list() default to the
    # requesting tenant only.
    usage = collections.defaultdict(lambda: dict.fromkeys(VOLUME_KEYS, 0))
    volume_zone = {}
    for volume in api.cinder.volume_list(request):
        zone = getattr(volume, 'availability_zone', None) or UNASSIGNED_AZ
        volume_zone[volume.id] = zone
        bucket = usage[zone]
        bucket['volumes'] += 1
        bucket['gigabytes'] += getattr(volume, 'size', 0) or 0
    # Snapshots carry no AZ of their own; inherit it from the source volume.
    for snapshot in api.cinder.volume_snapshot_list(request):
        zone = volume_zone.get(getattr(snapshot, 'volume_id', None),
                               UNASSIGNED_AZ)
        usage[zone]['snapshots'] += 1
    return usage


def _add_empty_zones(request, usage, list_zones, service):
    """Include visible AZs with no project resources when listing succeeds."""
    try:
        for zone in list_zones(request):
            name = getattr(zone, 'zoneName', None)
            if name:
                usage.setdefault(name, {})
    except Exception:
        # Resource usage is still valid if the AZ catalogue is unavailable.
        LOG.exception("Unable to list %s availability zones", service)


def get_az_usage(request):
    """Return ``(usage_by_az, errors)`` for the current project.

    ``usage_by_az`` maps an AZ name (or ``UNASSIGNED_AZ``) to the used values
    of the services that were collected successfully.  ``errors`` is
    ``{'compute': bool, 'volume': bool}``.  When a service fails, its partial
    numbers are discarded and its keys are left out, so callers never show
    an incomplete total (or a zero) as if it were real data.  A volume
    service that is not deployed is not an error; its keys are just absent.
    """
    errors = {'compute': False, 'volume': False}
    collected = []

    try:
        compute = _collect_compute(request)
        observed = set(compute)
        _add_empty_zones(request, compute, api.nova.availability_zone_list,
                         'compute')
        collected.append((COMPUTE_KEYS, compute, observed))
    except Exception:
        LOG.exception("Unable to collect per-AZ compute usage")
        errors['compute'] = True

    if api.cinder.is_volume_service_enabled(request):
        try:
            volume = _collect_volume(request)
            observed = set(volume)
            _add_empty_zones(request, volume, api.cinder.availability_zone_list,
                             'volume')
            collected.append((VOLUME_KEYS, volume, observed))
        except Exception:
            LOG.exception("Unable to collect per-AZ volume usage")
            errors['volume'] = True

    zones = set()
    observed_zones = set()
    for keys, usage, observed in collected:
        zones.update(usage)
        observed_zones.update(observed)
    usage_by_az = {}
    for zone in zones:
        values = {}
        for keys, usage, observed in collected:
            # Existing resource AZs retain the previous cross-service zero.
            # A catalogue-only AZ shows only its own service's columns.
            if zone in usage or zone in observed_zones:
                values.update(usage.get(zone) or dict.fromkeys(keys, 0))
        usage_by_az[zone] = values
    return usage_by_az, errors


def _zone_sort_key(zone):
    # Named zones first (alphabetically), the unassigned bucket last.
    return (zone is UNASSIGNED_AZ, zone or '')


def build_az_charts(request, limits):
    """Build per-AZ chart data mirroring ``ProjectUsageView._get_charts_data``.

    ``limits`` is ``usage.limits`` (``{key: {'used', 'quota'}}``).  The per-AZ
    "used" value comes from the aggregation above, while ``quota`` stays the
    project quota: a denominator shared by every AZ, not an AZ capacity.

    Returns ``(az_charts, errors)``; see ``get_az_usage`` for ``errors``.
    """
    usage_by_az, errors = get_az_usage(request)
    az_charts = []
    for zone in sorted(usage_by_az, key=_zone_sort_key):
        used_map = usage_by_az[zone]
        sections = []
        for section in usage_views.CHART_DEFS:
            charts = []
            for chart_def in section['charts']:
                key = chart_def.quota_key
                if key not in AZ_QUOTA_KEYS:
                    continue
                if key not in limits or key not in used_map:
                    continue
                used = used_map[key]
                quota = limits[key]['quota']
                filters = chart_def.filters
                if filters is None:
                    filters = (humanize_filters.intcomma,)
                quota_display = quota
                if quota != float('inf'):
                    quota_display = usage_views._apply_filters(quota, filters)
                charts.append({
                    'type': key,
                    'name': AZ_CHART_LABELS.get(key, chart_def.label),
                    'used': used,
                    'quota': quota,
                    'used_display': usage_views._apply_filters(used, filters),
                    'quota_display': quota_display,
                    'text': chart_def.used_phrase or pgettext_lazy(
                        'Label in the limit summary', 'Used'),
                })
            if charts:
                sections.append({'title': section['title'], 'charts': charts})
        # An AZ without any chart to show (e.g. the matching limits are
        # missing) is left out rather than rendered as an empty card.
        if sections:
            az_charts.append({
                'zone': zone,
                'charts': sections,
                'types': [c['type'] for s in sections for c in s['charts']],
            })
    return az_charts, errors
