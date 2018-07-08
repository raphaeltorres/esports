from django.contrib import admin
from .models import *

class BetSelectionTypeInline(admin.TabularInline):
    model = BetSelectionType
    fk_name = "bet_type"
    max_num = 5

class BetOutcomeInline(admin.TabularInline):
    model = BetOutcome
    fk_name = "bet_type"
    max_num = 8

class BetTypeAdmin(admin.ModelAdmin):
	search_fields = ['name', 'short_name',]
	list_display = ['id', 'short_name', 'category', 'status']
	inlines = [BetSelectionTypeInline, BetOutcomeInline]

admin.site.register(BetType, BetTypeAdmin)
admin.site.register(BetSelectionTypeDetail)
admin.site.register(BetOutcomeDetail)
admin.site.register(BetOutcome)
admin.site.register(BetSelectionType)
admin.site.register(GameBetType)