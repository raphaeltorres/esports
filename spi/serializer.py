import requests
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from partner.models import *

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
