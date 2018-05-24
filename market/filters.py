import django_filters
from django_filters import filters
from market.models import MarketType, MarketProfileSetting

class MarketTypeFilter(django_filters.FilterSet):

	class Meta:
		model = MarketType
		fields = ['game_type_id']

class MarketProfileSettingFilter(django_filters.FilterSet):

	class Meta:
		model = MarketProfileSetting
		fields = ['game_type_id']