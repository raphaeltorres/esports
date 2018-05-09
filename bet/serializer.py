from rest_framework import serializers
from .models import *


class BetOutcomeSerializer(serializers.ModelSerializer):

	class Meta:
		model = BetOutcome
		fields = ('bet_type','bet_outcome_details')

class BetTypeSerializer(serializers.ModelSerializer):
	selection_type_bet = serializers.SerializerMethodField()
	bet_type_outcome = serializers.SerializerMethodField()

	class Meta:
		model = BetType
		fields = ('id','name','short_name', 'category','result_type','settle_rule','status','allow_handicap','allow_swap','auto_pause','selection_type_bet','bet_type_outcome')

	def get_selection_type_bet(self, obj):
		return [{'id' : row.id, 
				'name' : row.bet_selection_type_details.name,
				'short_name' : row.bet_selection_type_details.short_name,
				'handicap' : row.handicap,
				'selected' : row.selected
				} for row in obj.betselectiontype_set.all()]

	def get_bet_type_outcome(self, obj):
		return [{'id' : row.id,
				 'name' : row.bet_outcome_details.name,
				 'short_name': row.bet_outcome_details.short_name,
				 'multiplier' : row.bet_outcome_details.multiplier,
				 'scale' : row.bet_outcome_details.scale,
				 'selected' : row.selected
		        } for row in obj.betoutcome_set.all()]