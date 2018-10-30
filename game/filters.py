import django_filters
from django_filters import filters
from game.models import * 

class GameProfileFilter(django_filters.FilterSet):
	status = django_filters.BooleanFilter()

	class Meta:
		model = GameProfile
		fields = ['game_type_id','status']