from rest_framework import serializers
from .models import *

class MarketTypeSerializer(serializers.ModelSerializer):
	
	class Meta:
		model = MarketType
		fields = ('id','name','short_name', 'game_type','bet_type','handicap_from','handicap_to','interval','status')

class MarketProfileSerializer(serializers.ModelSerializer):

	class Meta:
		model = MarketProfileSetting
		fields = ('id','name','short_name', 'market_type','mtsp')