import django_filters
from django_filters import filters
from partner.models import PartnerAccount, Bets

class PartnerAccountFilter(django_filters.FilterSet):
	partner_id = django_filters.CharFilter(name='partner_account__id', lookup_expr='exact')
	category_id = django_filters.CharFilter(name='category__id', lookup_expr='exact')

	class Meta:
		model = PartnerAccount
		fields = ['member_code', 'partner_id','category_id']

class CancelBetsFilter(django_filters.FilterSet):
	partner_id = django_filters.CharFilter(name='partner_account__partner_account__id', lookup_expr='exact')

	class Meta:
		model = Bets
		fields = ['partner_id']
