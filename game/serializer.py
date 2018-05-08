from rest_framework import serializers
from .models import *
from market.models import MarketType, MarketProfileSetting

class GameProfileSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameProfile
		fields = ('id','game_type','game_profile_name', 'description', 'status')

class GameSerializer(serializers.ModelSerializer):
	game_type_profile = GameProfileSerializer(required=False, many=True)
	market_type_profile = serializers.SerializerMethodField()

	class Meta:
		model = GameType
		fields = ('id','name','short_name','game_type_profile', 'market_type_profile')

	def get_market_type_profile(self, obj):
		queryset = MarketProfileSetting.objects.filter(market_type__game_type=obj.id)
		
		return [{ 'id' : row.id ,  
		          'name' : row.name , 
		          'short_name' : row.short_name } for row in queryset]

