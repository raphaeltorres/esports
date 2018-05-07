from rest_framework import serializers
from .models import *


class BetOutcomeSerializer(serializers.ModelSerializer):

	class Meta:
		model = BetOutcome
		fields = ('bet_type','bet_outcome_details')

class BetTypeSerializer(serializers.ModelSerializer):

	class Meta:
		model = BetType
		fields = ('id','name','short_name', 'category','result_type','settle_rule','status','allow_handicap','allow_swap','auto_pause','selection_type_bet','bet_type_outcome')