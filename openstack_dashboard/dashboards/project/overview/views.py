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


from django.conf import settings
from django.template.defaultfilters import capfirst
from django.template.defaultfilters import floatformat
from django.utils.translation import gettext_lazy as _

from horizon import exceptions
from horizon.utils import csvbase
from horizon import views

from openstack_dashboard import usage
from openstack_dashboard.usage import az as az_usage

from openstack_dashboard.dashboards.project.instances \
    import tables as project_tables

from openstack_dashboard.utils import filters


class ProjectUsageCsvRenderer(csvbase.BaseCsvResponse):

    columns = [_("Instance Name"), _("vCPUs"), _("RAM (MB)"),
               _("Disk (GB)"), _("Usage (Hours)"),
               _("Age (Seconds)"), _("State")]

    def get_row_data(self):

        choices = project_tables.STATUS_DISPLAY_CHOICES
        for inst in self.context['usage'].get_instances():
            state_label = (
                filters.get_display_label(choices, inst['state']))
            yield (inst['name'],
                   inst['vcpus'],
                   inst['memory_mb'],
                   inst['local_gb'],
                   floatformat(inst['hours'], 2),
                   inst['uptime'],
                   capfirst(state_label))


class ProjectOverview(usage.ProjectUsageView):
    table_class = usage.ProjectUsageTable
    usage_class = usage.ProjectUsage
    template_name = 'project/overview/usage.html'
    csv_response_class = ProjectUsageCsvRenderer

    def get_data(self):
        super().get_data()
        return self.usage.get_instances()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # The per-AZ breakdown is opt-in (OVERVIEW_SHOW_AZ_USAGE): it lists
        # every server, volume and snapshot of the project. The CSV export
        # does not show it, so it is never collected for format=csv. The
        # getattr default matches defaults.py, so this view does not depend on
        # the settings change being applied.
        az_enabled = (getattr(settings, 'OVERVIEW_SHOW_AZ_USAGE', False) and
                      self.request.GET.get('format', 'html') != 'csv')
        context['az_usage_enabled'] = az_enabled
        if az_enabled:
            try:
                az_charts, errors = az_usage.build_az_charts(
                    self.request, self.usage.limits)
            except Exception:
                az_charts = []
                errors = {'compute': True, 'volume': True}
                exceptions.handle(self.request,
                                  _('Unable to retrieve per-AZ usage.'))
            context['az_charts'] = az_charts
            context['az_usage_errors'] = errors
            context['az_usage_partial'] = any(errors.values())
        return context


class WarningView(views.HorizonTemplateView):
    template_name = "project/_warning.html"
