import django_filters
from django_filters import filters
from bet.models import *

class GameBetTypeFilter(django_filters.FilterSet):
	game_id = django_filters.CharFilter(name='game_type__id', lookup_expr='exact')

	class Meta:
		model = GameBetType
		fields = ['id', 'game_id']