import django_filters
from django_filters import filters
from market.models import MarketType, MarketProfileSetting
from competition.models import *

class MarketStraightFilter(django_filters.FilterSet):
	competition_id = django_filters.CharFilter(name='competition', lookup_expr='exact')
	game_type_id = django_filters.CharFilter(name='competition__game_type', lookup_expr='exact')
	event_date_from = django_filters.DateFilter(name='event_date',lookup_expr=('gte'),) 
	event_date_to = django_filters.DateFilter(name='event_date',lookup_expr=('lte'),) 

	class Meta:
		model = Event
		fields = ['id', 'competition_id']

class MarketTypeFilter(django_filters.FilterSet):

	class Meta:
		model = MarketType
		fields = ['game_type_id', 'status']

class MarketProfileSettingFilter(django_filters.FilterSet):

	class Meta:
		model = MarketProfileSetting
		fields = ['game_type_id']