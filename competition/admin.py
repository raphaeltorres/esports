from itertools import chain

from django.contrib import admin
from django.db.models import Count
from django.utils.translation import gettext_lazy as _

from .models import Competition, Event, Participant


class DataSourceFilter(admin.SimpleListFilter):
    title = _('Data Source')
    parameter_name = 'data-source'

    def lookups(self, request, model_admin):
        qs = (
            model_admin.get_queryset(request)
            .exclude(source=None)
            .values('source')
            .order_by('source')
            .annotate(source_count=Count('source'))
        )

        return chain(
            [('inhouse', _('Inhouse'))],
            ((v['source'], v['source'].capitalize()) for v in qs)
        )

    def queryset(self, request, queryset):
        if self.value() == 'inhouse':
            return queryset.filter(source=None)
        return queryset.filter(source=self.value())


class CompetitionAdmin(admin.ModelAdmin):
    list_filter = (DataSourceFilter,)
    list_display = ('__str__', 'game_type', 'start_date')


class ParticipantAdmin(admin.ModelAdmin):
    list_filter = (DataSourceFilter,)
    list_display = ('__str__', 'game_type')


class EventAdmin(admin.ModelAdmin):
    list_filter = ('competition__game_type', DataSourceFilter,)
    list_display = ('__str__', 'competition', 'game_type', 'event_date')

    def game_type(self, obj):
        return obj.competition.game_type.name
    game_type.short_description = 'Game Type Name'


# Register your models here.
admin.site.register(Competition, CompetitionAdmin)
admin.site.register(Participant, ParticipantAdmin)
admin.site.register(Event, EventAdmin)
