import django_filters
from django_filters import filters
from partner.models import *
from competition.models import Odds


class WagerReportFilter(django_filters.FilterSet):
	partner_id = django_filters.CharFilter(name='id', lookup_expr='exact')
	from_date = django_filters.DateFilter(name='partner_accounts__account_bets__date_created',lookup_expr=('gte'),) 
	to_date = django_filters.DateFilter(name='partner_accounts__account_bets__date_created',lookup_expr=('lte'),) 

	class Meta:
		model = Partner
		fields = ['partner_id', 'from_date', 'to_date']


class WagerEnquiryFilter(django_filters.FilterSet):
	partner_id = django_filters.CharFilter(name='partner_account__partner_account__id', lookup_expr='exact')
	member_code = django_filters.CharFilter(name='partner_account__member_code', lookup_expr='exact')
	bet_id = django_filters.CharFilter(name='bet_id', lookup_expr='exact')
	# game_type_id = django_filters.MethodFilter(action='game_type_id')
	from_date = django_filters.DateFilter(name='date_created',lookup_expr=('gte'),) 
	to_date = django_filters.DateFilter(name='date_created',lookup_expr=('lte'),) 

	# def game_type_id(self, queryset, value):
		# return Odds.objects.all()

	class Meta:
		model = Bets
		fields = ['partner_id', 'from_date', 'to_date']