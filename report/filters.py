import django_filters
from django_filters import filters
from partner.models import *



class WagerReportFilter(django_filters.FilterSet):
	partner_id = django_filters.CharFilter(name='id', lookup_expr='exact')
	from_date = django_filters.DateFilter(name='partner_accounts__account_bets__date_created',lookup_expr=('gte'),) 
	to_date = django_filters.DateFilter(name='partner_accounts__account_bets__date_created',lookup_expr=('lte'),) 

	class Meta:
		model = Partner
		fields = ['partner_id', 'from_date', 'to_date']