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

class EventFilter(django_filters.FilterSet):
	competition_name = django_filters.CharFilter(name='competition__name', lookup_expr='exact')
	game_name = django_filters.CharFilter(name='competition__game_type__name', lookup_expr='exact')

	class Meta:
		model = Event
		fields = ['id', 'competition_id']

class CompetitionFilter(django_filters.FilterSet):
	status = django_filters.BooleanFilter()

	class Meta:
		model = Competition
		fields = ['id','game_type_id','game_profile_id','market_profile_id', 'name','status']

class ParticipantFilter(django_filters.FilterSet):

	class Meta:
		model = Participant
		fields = ['id','game_type_id','name','status','participant_type']