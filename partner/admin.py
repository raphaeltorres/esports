from django.contrib import admin
from .models import *

class PartnerAccountAdmin(admin.ModelAdmin):
	search_fields = ['member_code',]
	list_display = ['id', 'member_code',]

# Register your models here.
admin.site.register(TokenExpiry)
admin.site.register(Partner)
admin.site.register(PartnerAccount, PartnerAccountAdmin)
admin.site.register(Bets)
admin.site.register(BetSettlement)
admin.site.register(AccountCategory)
admin.site.register(Currency)
