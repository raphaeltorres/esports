from django.db.models.functions import Lower
from rest_framework import serializers
from .models import *
from game.models import GameType, GameProfile
from bet.models import BetSelectionTypeDetail
from django.core.exceptions import ObjectDoesNotExist
from cerberus import Validator

class CompetitionSerializer(serializers.ModelSerializer):
	game_type = serializers.PrimaryKeyRelatedField(required=True, queryset=GameType.objects.all())
	game_profile = serializers.PrimaryKeyRelatedField(required=True, queryset=GameProfile.objects.all())

	class Meta:
		model = Competition
		fields = ('id','name','short_name', 'game_type','game_profile','market_profile','status','combo_bet',
				  'order_number','start_date','end_date')

	def validate(self, data):
		request = self.context['request']

		if request.method == 'POST':
			if 'game_profile' in data and 'game_type' in data:
				game_type = data['game_type']
				game_profile = data['game_profile']
				
				try:
					gprofile = GameProfile.objects.filter(game_profile_name=game_profile, game_type=game_type).get()
				except ObjectDoesNotExist:
					raise serializers.ValidationError({"game_profile": "Game profile is invalid."})
		return data

class EventSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id','competition', 'home_participant', 'away_participant','description','in_play', 'auto_pause',
				  'event_date','event_closed_date','ground_type','order_number', 'status')

	def validate(self, data):
		request = self.context['request']

		if request.method == 'POST':
			home_participant = data['home_participant']
			away_participant = data['away_participant']

			if home_participant == away_participant:
				raise serializers.ValidationError({"participants": "Home and Away participant should be different."})

		return data

class ParticipantSerializer(serializers.ModelSerializer):

	class Meta:
		model = Participant
		fields = ('id','game_type','name', 'short_name', 'participant_type','status')

class PlaceBetSerializer(serializers.BaseSerializer):
	odds_id = serializers.PrimaryKeyRelatedField(required=True, queryset=Odds.objects.all())
	odds = serializers.DecimalField(required=True, max_digits=5, decimal_places=2)
	bet_amount = serializers.IntegerField(required=True)
	participant_type = serializers.ChoiceField(required=True, 
		choices=BetSelectionTypeDetail.objects.values_list(Lower('name'), flat=True))

	def to_internal_value(self, data):
		odds_id = data.get('odds_id')
		odds = data.get('odds')
		bet_amount = data.get('bet_amount')
		participant_type = data.get('participant_type')

		if not odds_id:
			raise serializers.ValidationError({'odds_id': 'This field is required.'})

		if not odds:
			raise serializers.ValidationError({'odds': 'This field is required.'})

		if not participant_type:
			raise serializers.ValidationError({'participant_type': 'This field is required.'})

		odds_id = Odds.objects.get(pk=odds_id)
		
		setting_id = odds_id.event.competition.market_profile.id
		market_profile_setting = odds_id.market_type.get_market_profile_setting(setting_id)

		odds_id.total_bets.append(bet_amount)

		if participant_type == 'home':

			single_bet_trigger_point_home = market_profile_setting.get('mtsp')['single_bet_trigger_point_home']
			accumulative_trigger_amount_point_home = market_profile_setting.get('mtsp')['accumulative_trigger_amount_point_home']
			accumulative_trigger_amount_home = market_profile_setting.get('mtsp')['accumulative_trigger_amount_home']

			if accumulative_trigger_amount_home >= bet_amount:
				point_home = float(accumulative_trigger_amount_point_home) / 100
				new_odds = odds - point_home
				print(new_odds)

			odds_id.accumulative_home_amount = float(odds_id.accumulative_home_amount) + float(bet_amount)
		elif participant_type == 'away':

			single_bet_trigger_point_away = market_profile_setting.get('mtsp')['single_bet_trigger_point_away']
			accumulative_trigger_amount_away = market_profile_setting.get('mtsp')['accumulative_trigger_amount_away']
			accumulative_trigger_amount_point_away = market_profile_setting.get('mtsp')['accumulative_trigger_amount_point_away']
			
			odds_id.accumulative_away_amount = float(odds_id.accumulative_away_amoun) + float(bet_amount)


		
		# odds_id.accumulative_amount = odds_id.accumulative_amount + bet_amount
		# odds_id.save()

		return data

	def to_representation(self, obj):
		return obj

class OddsSerializer(serializers.ModelSerializer):
	odds = serializers.JSONField(default={})
	accumulative_home_amount = serializers.DecimalField(required=False, max_digits=5, decimal_places=2)
	accumulative_away_amount = serializers.DecimalField(required=False, max_digits=5, decimal_places=2)

	class Meta:
		model = Odds
		fields = ('id', 'odds', 'event', 'market_type', 'lock_bets','total_bets', 'accumulative_home_amount', 'accumulative_away_amount')

	def validate_odds(self, data):
		if isinstance(data, dict):
			validation = Validator(ODDS_SCHEMA)
			validation.validate(data)
			if validation.errors:
				raise serializers.ValidationError(validation.errors)
		else:
			raise serializers.ValidationError("Invalid json format.")

		return data


	def validate(self, data):
		if 'event' in data and 'market_type' in data:
			event = data['event']
			market_type = data['market_type']

			setting_id = event.competition.market_profile.id
			market_profile_setting = market_type.get_market_profile_setting(setting_id)

			print(market_profile_setting)

			event_odds = Odds.objects.filter(event=event, market_type=market_type)
			
			if(event_odds.count() != 0):
				raise serializers.ValidationError({"market_type": "Event already has this market_type."})

			if not market_profile_setting:
				raise serializers.ValidationError({"market_type" : "Invalid market setting profile."})

		return data

	def create(self, validated_data):
		setting_id = validated_data['event'].competition.market_profile.id
		mtsp = validated_data['market_type'].get_market_profile_setting(setting_id)
		spread = validated_data['market_type'].bet_type.bet_category
		odds = validated_data.get('odds', False)

		if spread == 'without_spread':
			print(mtsp)
		elif spread == 'with_spread':
			b = float(mtsp.get('mtsp')['base_spread']) / 100
			h = float(odds['home'])
			a = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)
			validated_data['odds']['away'] = a

		return Odds.objects.create(**validated_data)

	def update(self, instance, validated_data):
		
		odds = validated_data.get('odds', False)

		if odds:
			for row in validated_data.get('odds'):
				instance.odds[row] = odds[row]

		instance.event = validated_data.get('event', instance.event)
		instance.market_type = validated_data.get('market_type', instance.market_type)
		instance.lock_bets = validated_data.get('lock_bets', instance.lock_bets)
		instance.save()

		return instance