from django.contrib import admin

from esports_app.models import (
    Config,
    OddsComparisonMarket,
    OddsComparisonParticipant,
    OddsComparisonSource
)


class OddsComparisonMarketInline(admin.StackedInline):
    model = OddsComparisonMarket
    fields = ('id', 'odds_data', 'source_market_name', 'source_url')
    extra = 0


class OddsComparisonParticipantInline(admin.StackedInline):
    model = OddsComparisonParticipant
    fields = ('id', 'source_name')
    extra = 0


class OddsComparisonSourceAdmin(admin.ModelAdmin):
    fieldsets = (
        (None, {
            'fields': (
                ('source_name', 'source_game'),
                ('source_event_date'),
                'event'
            ),
        }),
        ('Advanced options', {
            'classes': ('collapse',),
            'fields': (
                ('date_time_created', 'date_time_modified'),
            )
        })
    )
    raw_id_fields = ('event',)
    readonly_fields = ('date_time_created', 'date_time_modified')
    list_display = ('__str__', 'event_id', 'source_name', 'source_game', 'source_event_date')
    list_filter = ('source_game', 'source_name')
    search_fields = ['source_name', 'source_game', 'odds_comparison_participants__source_name']
    inlines = [OddsComparisonParticipantInline, OddsComparisonMarketInline]


admin.site.register(Config)
admin.site.register(OddsComparisonMarket)
admin.site.register(OddsComparisonParticipant)
admin.site.register(OddsComparisonSource, OddsComparisonSourceAdmin)
