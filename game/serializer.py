from rest_framework import serializers
from .models import *

class GameSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameType
		fields = ('id','name','short_name', 'date_created')

class GameProfileSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameProfile
		fields = ('id','game_type','game_profile_name', 'description', 'status')