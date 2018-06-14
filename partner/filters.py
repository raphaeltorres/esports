import django_filters
from django_filters import filters
from partner.models import PartnerAccount

class PartnerAccountFilter(django_filters.FilterSet):

	class Meta:
		model = PartnerAccount
		fields = ['member_code']