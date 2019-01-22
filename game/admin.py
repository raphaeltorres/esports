from rest_framework.authtoken.admin import TokenAdmin
from django.contrib import admin
from .models import *

# Register your models here.
class GameProfileInline(admin.TabularInline):
    model = GameProfile
    fk_name = "game_type"

class GameTypeAdmin(admin.ModelAdmin):
    search_fields = ['name', 'short_name',]
    list_display = ['id', 'name', 'short_name', 'date_created', 'date_created']
    inlines = [GameProfileInline, ]

class GameProfileAdmin(admin.ModelAdmin):
    search_fields = ['game_profile_name', 'description',]
    list_display = ['id', 'game_profile_name', 'game_type', 'description', 'status']
    list_filter = ['status', 'game_profile_name', 'game_type']

class GameProfileMarketAdmin(admin.ModelAdmin):
    list_filter = ['selected', 'game_profile__game_profile_name', 'market_option']

admin.site.register(GameType, GameTypeAdmin)
admin.site.register(GameProfile, GameProfileAdmin)
admin.site.register(GameProfileMarket, GameProfileMarketAdmin)
admin.site.register(GameSettings)
TokenAdmin.raw_id_fields = ('user',)
