import django_filters
from django_filters import filters
from market.models import MarketType

class MarketTypeFilter(django_filters.FilterSet):
	# game_type_q = django_filters.CharFilter(name='game_type_id', lookup_type='exact')

	class Meta:
		model = MarketType
		fields = ['game_type_id']