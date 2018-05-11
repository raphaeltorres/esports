from rest_framework import serializers
from .models import *
from competition.models import Competition, Event
from game.models import GameProfileMarket
from cerberus import Validator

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

class CalculationSerializer(serializers.Serializer):
	odds = serializers.DecimalField(required=True, max_digits=5, decimal_places=3)
	bet_amount = serializers.DecimalField(required=True, max_digits=5, decimal_places=2)
	market_type_id = serializers.IntegerField(required=True)
	market_profile_id = serializers.IntegerField(required=True)

	def validate(self, data):
		odds = data.get('odds')
		bet_amt = data.get('bet_amount')
		market_type_id = data.get('market_type_id')
		market_profile_id = data.get('market_profile_id')

		market_type = MarketType.objects.get(pk=market_type_id)
		market_profile = MarketProfileSetting.objects.get(pk=market_profile_id)

		markettype_shortname = market_type.short_name

		if market_type.bet_type.category == 'WO':
			spread = 'without_spread'
		elif market_type.bet_type.category == 'WS':
			spread = 'with_spread'

		mtsp = market_profile.mtsp
		mtsp_spread = mtsp.get(spread)

		mtsp_settings = [row.get('mtsp') for row in mtsp_spread if row.get('market_type') == markettype_shortname][0]
		
		# without spread
		wo_max_payout = mtsp_settings.get('max_payout')
		wo_min_bet_multiplier = mtsp_settings.get('min_bet_multiplier')
		wo_selection_trigger_payout_tier1 = mtsp_settings.get('selection_trigger_payout_tier1')
		wo_selection_trigger_payout_tier2 = mtsp_settings.get('selection_trigger_payout_tier2')
		wo_selection_trigger_payout_tier3 = mtsp_settings.get('selection_trigger_payout_tier3')
		wo_selection_auto_odds_change_percent_tier1 = mtsp_settings.get('selection_auto_odds_change_percent_tier1')
		wo_selection_auto_odds_change_percent_tier2 = mtsp_settings.get('selection_auto_odds_change_percent_tier2')
		wo_selection_auto_odds_change_percent_tier3 = mtsp_settings.get('selection_auto_odds_change_percent_tier3')

		if (bet_amt * odds) > wo_max_payout:
			raise serializers.ValidationError({'detail': 'Adjust maximum bet amount'}) 

		return data






