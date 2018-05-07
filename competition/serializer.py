from rest_framework import serializers
from .models import *

class CompetitionSerializer(serializers.ModelSerializer):

	class Meta:
		model = Competition
		fields = ('id','name','short_name', 'game_type','game_profile','market_profile','status','combo_bet',
				  'order_number','start_date','end_date')

class EventSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id','competition','participant_type', 'home', 'away','description','in_play', 'auto_pause',
				  'event_date','event_closed_date','ground_type','order_number', 'status')

class ParticipantSerializer(serializers.ModelSerializer):

	class Meta:
		model = Participant
		fields = ('id','game_type','name', 'short_name', 'participant_type','status')