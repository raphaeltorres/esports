from rest_framework import serializers
from .models import *
from game.models import GameType, GameProfile
from django.core.exceptions import ObjectDoesNotExist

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

class OddsSerializer(serializers.ModelSerializer):
	odds = serializers.JSONField(default={})

	class Meta:
		model = Odds
		fields = ('id', 'odds', 'event', 'market_type', 'event_play')

	def validate_odds(self, data):
		if isinstance(data, dict):
			validation = Validator(ODDS_SCHEMA)
			validation.validate(data)
			if validation.errors:
				raise serializers.ValidationError(validation.errors)
		else:
			raise serializers.ValidationError("Invalid json format.")

		return data

	def update(self, instance, validated_data):
		
		odds = validated_data.get('odds', False)

		if odds:
			for row in validated_data.get('odds'):
				instance.odds[row] = odds[row]

		instance.event = validated_data.get('event', instance.event)
		instance.market_type = validated_data.get('market_type', instance.market_type)
		instance.event_play = validated_data.get('event_play', instance.event_play)
		instance.save()

		return instance