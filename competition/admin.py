from itertools import chain

from django.contrib import admin
from django.db.models import Count
from django.utils.translation import gettext_lazy as _

from .models import Competition, Event, Odds, Participant, ParticipantAlias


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


class ParticipantAliasInline(admin.StackedInline):
    model = ParticipantAlias
    fields = ('id', 'alias')


class ParticipantAdmin(admin.ModelAdmin):
    list_filter = (DataSourceFilter,)
    list_display = ('__str__', 'game_type')
    inlines = [ParticipantAliasInline]
    search_fields = ['alias', 'game_type__name', 'participant__name']


class ParticipantAliasAdmin(admin.ModelAdmin):
    model = ParticipantAlias
    search_fields = ['alias', 'game_type.name', 'participant.name']
    list_display = ('__str__', 'game_type')
    raw_id_fields = ('game_type', 'participant')


class EventOddsTabularInline(admin.StackedInline):
    model = Odds
    fields = ('id', 'bet_type_name', 'status', 'odds')


class EventAdmin(admin.ModelAdmin):
    fieldsets = (
        (None, {
            'fields': (
                ('name', 'competition'),
                ('home_participant', 'away_participant'),
                'description',
                ('status', 'in_play', 'auto_pause'),
                ('event_date', 'event_closed_date'),
                ('ground_type', 'scoreline', 'order_number'),
                ('max_bet', 'max_payout'),
                ('game_profile', 'live_stream'),
            ),
        }),
        ('Advanced options', {
            'classes': ('collapse',),
            'fields': (
                ('source', 'source_id', 'unlink_source'),
            ),
        })
    )
    list_filter = ('competition__game_type', 'status', DataSourceFilter,)
    list_display = ('__str__', 'competition', 'game_type', 'event_date')
    search_fields = ['name', 'competition__name']
    inlines = [EventOddsTabularInline]

    def game_type(self, obj):
        return obj.competition.game_type.name
    game_type.short_description = 'Game Type Name'


# Register your models here.
admin.site.register(Competition, CompetitionAdmin)
admin.site.register(Participant, ParticipantAdmin)
admin.site.register(Event, EventAdmin)
admin.site.register(Odds)
admin.site.register(ParticipantAlias, ParticipantAliasAdmin)
