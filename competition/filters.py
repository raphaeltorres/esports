import django_filters
from django_filters import filters
from competition.models import *

class ResultProcessFilter(django_filters.FilterSet):
	competition_id = django_filters.CharFilter(name='competition', lookup_expr='exact')
	game_type_id = django_filters.CharFilter(name='competition__game_type', lookup_expr='exact')
	event_name = django_filters.CharFilter(name='name', lookup_expr='iexact')
	event_id = django_filters.CharFilter(name='id', lookup_expr='exact')

	class Meta:
		model = Event
		fields = ['id', 'competition_id']