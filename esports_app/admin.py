from django.contrib import admin

from esports_app.models import (
    Config,
    OddsComparisonGameMap,
    OddsComparisonMarket,
    OddsComparisonMarketMap,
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
                ('odds_comparison_game_map'),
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
    list_display = (
        '__str__', 'event_id', 'source_name',
        'source_game', 'source_event_date', 'date_time_created'
    )
    list_filter = ('source_game', 'source_name')
    search_fields = ['source_name', 'source_game', 'odds_comparison_participants__source_name']
    inlines = [OddsComparisonParticipantInline, OddsComparisonMarketInline]


class OddsComparisonMarketMapAdmin(admin.ModelAdmin):
    fieldsets = (
        (None, {
            'fields': (
                ('source_name', 'source_game', 'source_market_name'),
                'market_type'
            ),
        }),
        ('Advanced options', {
            'classes': ('collapse',),
            'fields': (
                ('date_time_created', 'date_time_modified'),
            )
        })
    )
    readonly_fields = ('date_time_created', 'date_time_modified')
    list_filter = ('source_game', 'source_name')
    search_fields = ['source_name', 'source_game', 'source_market_name']
    list_display = ('__str__', 'date_time_created')


class OddsComparisonGameMapAdmin(admin.ModelAdmin):
    fieldsets = (
        (None, {
            'fields': (
                ('source_name', 'source_game'),
                'game_type'
            ),
        }),
        ('Advanced options', {
            'classes': ('collapse',),
            'fields': (
                ('date_time_created', 'date_time_modified'),
            )
        })
    )
    readonly_fields = ('date_time_created', 'date_time_modified')
    list_filter = ('source_game', 'source_name')
    search_fields = ['source_name', 'source_game', 'source_market_name']
    list_display = ('__str__', 'date_time_created')


admin.site.register(Config)
admin.site.register(OddsComparisonMarket)
admin.site.register(OddsComparisonParticipant)
admin.site.register(OddsComparisonSource, OddsComparisonSourceAdmin)
admin.site.register(OddsComparisonGameMap, OddsComparisonGameMapAdmin)
admin.site.register(OddsComparisonMarketMap, OddsComparisonMarketMapAdmin)
