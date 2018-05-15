from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from .models import *

class PartnerSerializer(serializers.ModelSerializer):

	class Meta:
		model = Partner
		fields = ('id','user','name', 'partner_code', 'url', 'currency', 'royalty_settings', 'status')