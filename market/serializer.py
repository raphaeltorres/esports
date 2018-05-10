from rest_framework import serializers
from .models import *
from competition.models import Competition, Event
from game.models import GameProfileMarket

class MarketStraightSerializer(serializers.ModelSerializer):

	class Meta:
		model = Competition
		fields = ('id','name','short_name', 'game_type','game_profile','market_profile','status','combo_bet',
				  'order_number','start_date','end_date')

	def to_representation(self, obj):
		
		game_profile = obj.game_profile.profilemarket.all()
		market_selected = []

		for row in game_profile:
			market_selected.append(row.market_type.name)

		data = {
			'competition' : obj.short_name,
			'market_profile' : obj.market_profile.name,
			'market_profile_id' : obj.market_profile.id,
			'event' : [{
					'markets' : market_selected,
					'event_id' : row.id,
					'home' : row.home_participant.name, 
					'away' : row.away_participant.name
					} for row in obj.event_set.all() ]
		}

		return data

class MarketTypeSerializer(serializers.ModelSerializer):
	
	class Meta:
		model = MarketType
		fields = ('id','name','short_name', 'game_type','bet_type','handicap_from','handicap_to','interval','status')

class MarketProfileSerializer(serializers.ModelSerializer):

	class Meta:
		model = MarketProfileSetting
		fields = ('id','name','short_name','mtsp')

	def validate(self, data):
		'''
		@fn validate
		@brief
			- market_type should be string and is an existing market_type
			- mtsp should be a json object and not a string
			- mtsp json keys should be a valid keys under the 'with spread' and 'without spread' category
		'''
		mtsp = data.get('mtsp')
		with_spread = mtsp.get('with_spread')

		# vals = [val for d in with_spread for val in d.values()]
		for row in with_spread:
			for k,v in row.items():
				if k == 'mtsp': 
					print(type(v))
				# print("{} - {}".format(k,v))
		return data

class OddsSerializer(serializers.ModelSerializer):

	class Meta:
		model = Odds
		fields = ('id', 'odds', 'event', 'market_type', 'selection_type')