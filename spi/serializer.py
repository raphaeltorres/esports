import requests
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from partner.models import *


class BetTransactionSerializer(serializers.BaseSerializer):
	def to_representation(self, obj):

		earnings = 'N/A'

		if obj['result']:
			earnings = round(obj['winnings'],2) if obj['result'] == 'win' else -obj['bet_amount']

		return {
			'reference_no' : obj['id'],
			'odds' : round(obj['odds'],2),
			'game_type_name' : obj['game_type_name'],
			'competition_name' : obj['competition_name'],
			'event_name' : obj['event_name'],
			'status' : obj['status'],
			'date_created' : obj['date_created'],
			'earnings' : earnings,
			'bet_selection' : obj['bet_selection_type'],
			'currency' : obj['currency'],
			'amount' : obj['bet_amount'],
			'handicap' : obj['handicap']
		}

class FreezeSerializer(serializers.ModelSerializer):
	freeze = serializers.BooleanField(required=True)
	member_code = serializers.CharField(required=False)

	class Meta:
		model = PartnerAccount
		fields = ('member_code', 'freeze')

	def update(self, instance, validated_data):
		instance.freeze = validated_data.get('freeze', instance.freeze)
		instance.save()
		return instance

class LogoutSerializer(serializers.ModelSerializer):
	member_code = serializers.CharField(required=False)

	class Meta:
		model = PartnerAccount
		fields = ('member_code', 'freeze')

	def update(self, instance, validated_data):
		instance.freeze = validated_data.get('freeze', instance.freeze)
		instance.save()
		return instance 
