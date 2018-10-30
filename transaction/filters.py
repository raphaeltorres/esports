import django_filters
from django_filters import filters
from transaction.models import *

class TransferStatusFilter(django_filters.FilterSet):
	operator_id = django_filters.CharFilter(name='member__partner_account__id', lookup_expr='exact')
	reference_no = django_filters.CharFilter(name='reference_no', lookup_expr='exact')

	class Meta:
		model = Transaction
		fields = ['operator_id', 'reference_no']