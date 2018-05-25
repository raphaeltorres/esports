from rest_framework import serializers
from .models import *
from competition.models import Competition, Event, Odds
from game.models import GameProfileMarket
from django.core.exceptions import ObjectDoesNotExist
import operator, collections
from cerberus import Validator
from bet.models import BetSelectionType
# import numpy as np

class MarketStraightSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id', )

	def frange(self, x, y, jump):
		while x < y:
			yield x
			x += jump

	def to_representation(self, obj):

		game_profile = obj.competition.game_profile.profilemarket.filter(selected=True)
		market_selected = []
		market_odds = []
		events = []

		odds_data = []

		for row in game_profile:
			market_selected.append(row.market_type.name)

			handicap = False

			if row.market_type.bet_type.allow_handicap:
				handicap_from = row.market_type.handicap_from
				handicap_to = row.market_type.handicap_to

				try:
					hf = float(handicap_from)
					ht = float(handicap_to)
					interval = float(row.market_type.interval)

					handicap = list(self.frange(hf, ht, interval))
					if handicap[-1] < ht:
						handicap.append(ht)
				except ValueError:
					pass

			market_odds_data = {
				'market_option' : row.market_option,
				'game_market_name' : row.game_market_name,
				'game_market_profile_id' : row.id,
				'market_name' : row.market_type.name,
				'lock_bets': False,
				'handicap' : handicap,
				'selection': [row.bet_selection_type_details.name.lower() for row in row.market_type.bet_type.bet_selection_type.all() if row.selected] 	
			}

			bet_selection_type = row.market_type.bet_type.bet_selection_type.all()
			for st in bet_selection_type:
				if st.selected:

					selection_type_name = st.bet_selection_type_details.name.lower()
					market_odds_data.update({
						selection_type_name: 0.00,
						'total_bets_{}'.format(selection_type_name): 0,
						'number_bets_{}'.format(selection_type_name): 0,
					})

					if selection_type_name == 'home':
						market_odds_data.update({
							'total_bet_draw': 0,
							'number_bet_draw': 0
						})

			market_odds.append(collections.OrderedDict(sorted(market_odds_data.items(), key=lambda t: t[0])))


		for i, j in enumerate(market_odds):
			try:
				event_odds = obj.odds_event.get(game_market_profile=j['game_market_profile_id'])
				event_odds_data = {
					'odds_id': event_odds.id
				}
				event_odds_data.update(j)
				odds_data.append(collections.OrderedDict(sorted(event_odds_data.items(), key=lambda t: t[0])))
			
			except ObjectDoesNotExist:
				odd_data = {}

				for bet_selection in j.get('selection'):
					odd_data[bet_selection] = float(0.00)

				odds  = {
					'event' : obj, 
					'game_market_profile' : GameProfileMarket.objects.get(pk=j.get('game_market_profile_id')),
					'odds' : odd_data
				}

				oddsid = Odds.objects.create(**odds)
				event_odds_data = {
					'odds_id': oddsid.id
				}
				event_odds_data.update(j)
				odds_data.append(collections.OrderedDict(sorted(event_odds_data.items(), key=lambda t: t[0])))
	
		return {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'competition' : obj.competition.name,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'market_profile' : obj.competition.market_profile.name,
			'market_profile_id' : obj.competition.market_profile.id,
			'odds' : odds_data
		}
		return {}

class MarketStraightSerializer2(serializers.ModelSerializer):

	class Meta:
		model = Competition
		fields = ('id','name','short_name', 'game_type','game_profile','market_profile','status','combo_bet',
				  'order_number','start_date','end_date')

	def to_representation(self, obj):
		
		game_profile = obj.game_profile.profilemarket.all()
		market_selected = []
		market_odds = []
		events = []

		for row in game_profile:
			market_selected.append(row.market_type.name)

			market_odds_data = {
				'game_market_name' : row.game_market_name,
				'game_market_profile_id' : row.id,
				'market_name' : row.market_type.name,
				'market_option' : row.market_option,
				'home' : 0.00 , 
				'away': 0.00, 
				'total_bets_home' : 0, 
				'total_bets_away' : 0,
				'total_bet_draw' : 0,
				'number_bets_home' : 0,
				'number_bets_away' : 0,
				'number_bets_draw' : 0,
				'lock_bets': False 	
			}

			market_odds.append(collections.OrderedDict(sorted(market_odds_data.items(), key=lambda t: t[0])))

		odds = [i for i, j in enumerate(market_odds)]

		for event in obj.event_set.all():
			data = {
				'event_id' : event.id,
				'event_date' : event.event_date,
				'home' : event.home_participant.name,
				'away' : event.away_participant.name,
				'odds' : []
			}

			for i, j in enumerate(market_odds):
				try:
					event_odds = event.odds_event.get(game_market_profile=j['game_market_profile_id'])
					
					event_odds_data = {
						'odds_id' : event_odds.id,
						'home' : event_odds.odds['home'],
						'away' : event_odds.odds['away'],
						'game_market_profile_id' : event_odds.game_market_profile.id,
						'market_name' : j['market_name'],
						'total_bets_home' : sum(event_odds.total_bets_home),
						'total_bets_away' : sum(event_odds.total_bets_away),
						'total_bet_draw' : sum(event_odds.total_bets_draw),
						'number_bets_home' : len(event_odds.total_bets_home),
						'number_bets_away' : len(event_odds.total_bets_away),
						'number_bets_draw': len(event_odds.total_bets_draw),
						'lock_bets' : event_odds.lock_bets
					}

					data['odds'].append(collections.OrderedDict(sorted(event_odds_data.items(), key=lambda t: t[0])))

				except ObjectDoesNotExist:
					data['odds'].append(j)
				
			events.append(data)

		data = {
			'competition' : obj.short_name,
			'market_profile' : obj.market_profile.name,
			'market_profile_id' : obj.market_profile.id,
			'event' : events,
		}

		return data

class MarketTypeSerializer(serializers.ModelSerializer):
	
	class Meta:
		model = MarketType
		fields = ('id','name','short_name', 'game_type','bet_type','handicap_from','handicap_to','interval','status')

	def to_representation(self, obj):
		bet_selection_type_data = []
		try:
			selection_type = BetSelectionType.objects.filter(bet_type=obj.bet_type.id)
			for row in selection_type:
				bet_selection_type_data.append({
					"id": row.bet_selection_type_details.id,
					"name": row.bet_selection_type_details.name
					})
		except:
			pass
		
		result_type = 'Scoreline' if obj.bet_type.result_type == 'S' else 'Proposition'
		return {
			"id": obj.id,
			"name": obj.name,
			"short_name": obj.short_name,
			"game_type_id": obj.game_type.id,
			"game_type_name": obj.game_type.name,
			"bet_type_id": obj.bet_type.id,
			"bet_type_name": obj.bet_type.name,
			"bet_type_short_name": obj.bet_type.short_name,
			"bet_type_result_type": result_type,
			"bet_type_category": obj.bet_type.category,
			"bet_type_selection": bet_selection_type_data,
			"handicap_from": obj.handicap_from,
			"handicap_to": obj.handicap_to,
			"allow_handicap": obj.bet_type.allow_handicap,
			"interval": obj.interval,
			"status": obj.status
		}

class MarketProfileSerializer(serializers.ModelSerializer):
	mtsp = serializers.JSONField(default={})

	class Meta:
		model = MarketProfileSetting
		fields = ('id','name','short_name', 'game_type', 'status', 'mtsp')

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
		without_spread = mtsp.get('without_spread')

		if with_spread:
			for x in with_spread:
				if isinstance(x, dict):
					validation = Validator(MTSP_WS_SCHEMA)
					validation.validate(x)
					if validation.errors:
						raise serializers.ValidationError(validation.errors)
				else:
					raise serializers.ValidationError("Invalid json format.")

		if without_spread:
			for x in without_spread:
				if isinstance(x, dict):
					validation = Validator(MTSP_WO_SCHEMA)
					validation.validate(x)
					if validation.errors:
						raise serializers.ValidationError(validation.errors)
				else:
					raise serializers.ValidationError("Invalid json format.")

		return data

	def update(self, instance, validated_data):
		
		mtsp = validated_data.get('mtsp', False)
		with_spread = mtsp.get('with_spread')
		without_spread = mtsp.get('without_spread')

		instance_with_spread = instance.mtsp.get('with_spread')
		instance_without_spread = instance.mtsp.get('without_spread')

		if with_spread:
			for row in with_spread:
				# Does not exists
				if not any(d.get('market_type', None) == row.get('market_type') for d in instance_with_spread):
					instance_with_spread.append(row)
				else:
					for i, j in enumerate(instance_with_spread):
						if j.get('market_type') == row.get('market_type'):
							instance_with_spread[i]['mtsp'] = row.get('mtsp')

		if without_spread:
			for row in without_spread:
				# Does not exists
				if not any(d.get('market_type', None) == row.get('market_type') for d in instance_without_spread):
					instance_without_spread.append(row)
					print("APPENDLANG")
				else:
					print("UPDATELANG")
					for i, j in enumerate(instance_without_spread):
						if j.get('market_type') == row.get('market_type'):
							instance_without_spread[i]['mtsp'] = row.get('mtsp')

		instance.name = validated_data.get('name', instance.name)
		instance.short_name = validated_data.get('short_name', instance.short_name)
		instance.game_type = validated_data.get('game_type', instance.game_type)
		instance.status = validated_data.get('status', instance.status)
		instance.save()

		return instance

	def to_representation(self, obj):

		if obj.game_type:
			game_type_id = obj.game_type.id
			game_type_name = obj.game_type.name
		else:
			game_type_id = None
			game_type_name = None

		return {
			"id": obj.id,
			"name": obj.name,
			"short_name": obj.short_name,
			"game_type_id":  game_type_id,
			"game_type_name": game_type_name,
			"status": "Active" if obj.status else "Inactive",
			"mtsp": obj.mtsp
		}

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






