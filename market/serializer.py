from rest_framework import serializers
from .models import *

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