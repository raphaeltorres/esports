from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from .models import *
from role.models import *

class BetSelectionTypeSerializer(serializers.ModelSerializer):

	class Meta:
		model = BetSelectionTypeDetail
		fields = ('id','name','short_name')

class BetOutcomeDetailSerializer(serializers.ModelSerializer):

	class Meta:
		model = BetOutcomeDetail
		fields = ('id','name','short_name', 'multiplier', 'scale')

class BetSelectionSerializer(serializers.ModelSerializer):
	bet_type = serializers.PrimaryKeyRelatedField(required=False, queryset=BetType.objects.all())
	selected = serializers.BooleanField(required=False, default=False)

	class Meta:
		model = BetSelectionType
		fields = ('id','bet_type','bet_selection_type_details','handicap', 'selected')

	def to_representation(self, obj):
		return {
			'id' : obj.bet_selection_type_details.id, 
			'name' : obj.bet_selection_type_details.name,
			'short_name' : obj.bet_selection_type_details.short_name,
			'handicap' : obj.handicap,
			'selected' : obj.selected
		}

class BetOutcomeSerializer(serializers.ModelSerializer):
	bet_type = serializers.PrimaryKeyRelatedField(required=False, queryset=BetType.objects.all())
	selected = serializers.BooleanField(required=False, default=False)

	class Meta:
		model = BetOutcome
		fields = ('id','bet_type','bet_outcome_details','selected')

	def to_representation(self, obj):
		return {
			'id' : obj.bet_outcome_details.id,
			'short_name' : obj.bet_outcome_details.short_name,
			'multiplier' : obj.bet_outcome_details.multiplier,
			'scale' : obj.bet_outcome_details.scale,
			'selected' : obj.selected
		}

class BetTypeSerializer(serializers.ModelSerializer):
	bet_selection_type = BetSelectionSerializer(required=False, many=True)
	bet_outcome = BetOutcomeSerializer(required=False, many=True)

	class Meta:
		model = BetType
		fields = (
				'id',
				'name',
				'short_name', 
				'category',
				'result_type',
				'settle_rule',
				'base_spread',
				'max_bet_weightage',
				'status',
				'allow_handicap',
				'allow_swap',
				'auto_pause',
				'bet_selection_type',
				'bet_outcome')

	def create(self, validated_data):
		bet_outcome = validated_data.pop('bet_outcome', False)
		bet_selection_type = validated_data.pop('bet_selection_type', False)
		bet_type = BetType.objects.create(**validated_data)
		
		validated_data['bet_outcome'] = []
		validated_data['bet_selection_type'] = []
		
		for selection_type in bet_selection_type:

			selection_data = {
				'bet_type' : bet_type.id,
				'bet_selection_type_details' : selection_type['bet_selection_type_details'].id,
				'selected' : selection_type.get('selected'),
				'handicap' : selection_type.get('handicap')
			}

			serializer = BetSelectionSerializer(data=selection_data)

			if serializer.is_valid():
				serializer.save()
				validated_data['bet_selection_type'].append(selection_data)
			else:
				raise serializers.ValidationError(serializer.errors)


		for outcome in bet_outcome:
			
			outcome_data = {
				'bet_type' : bet_type.id,
				'bet_outcome_details' : outcome['bet_outcome_details'].id,
				'selected' : outcome.get('selected')
			}

			serializer  = BetOutcomeSerializer(data=outcome_data)

			if serializer.is_valid():
				serializer.save()
				validated_data['bet_outcome'].append(outcome_data)
			else:
				raise serializers.ValidationError(serializer.errors)

		audit = AuditLogs.esport_audit_logs(bet_type.name, 'Create', 'BetType', 'BetType', validated_data)

		return bet_type

	def update(self, instance, validated_data):
		bet_outcome = validated_data.pop('bet_outcome', False)
		bet_selection_type = validated_data.pop('bet_selection_type', False)

		validated_data['bet_outcome'] = []
		validated_data['bet_selection_type'] = []

		instance.name = validated_data.get('name', instance.name)
		instance.short_name = validated_data.get('short_name', instance.short_name)
		instance.category = validated_data.get('category', instance.category)
		instance.result_type = validated_data.get('result_type', instance.result_type)
		instance.settle_rule = validated_data.get('settle_rule', instance.settle_rule)
		instance.status = validated_data.get('status', instance.status)
		instance.allow_handicap = validated_data.get('allow_handicap', instance.allow_handicap)
		instance.allow_swap = validated_data.get('allow_swap', instance.allow_swap)
		instance.auto_pause = validated_data.get('auto_pause', instance.auto_pause)
		instance.base_spread = validated_data.get('base_spread', instance.base_spread)
		instance.max_bet_weightage = validated_data.get('max_bet_weightage', instance.max_bet_weightage)

		if bet_outcome:
			
			BetOutcome.objects.filter(bet_type=instance.id).delete()

			for outcome in bet_outcome:

				data = {
				 'bet_type' : instance.id,
				 'bet_outcome_details' : outcome.get('bet_outcome_details').id,
				 'selected' : outcome.get('selected')
				}

				try:
					details = BetOutcome.objects.filter(
						bet_type=instance.id, 
						bet_outcome_details=outcome.get('bet_outcome_details')).get()

					serializer  = BetOutcomeSerializer(details, data=data)
				except ObjectDoesNotExist:
					serializer  = BetOutcomeSerializer(data=data)

				if serializer.is_valid():
					serializer.save()
					validated_data['bet_outcome'].append(data)
				else:
					raise serializers.ValidationError(serializer.errors)

		if bet_selection_type:

			BetSelectionType.objects.filter(bet_type=instance.id).delete()
			
			for selection_type in bet_selection_type:
				
				selection_data = {
				 'bet_type' : instance.id,
				 'bet_selection_type_details' : selection_type.get('bet_selection_type_details').id,
				 'selected' : selection_type.get('selected'),
				 'handicap' : selection_type.get('handicap')
				}

				try:
					details = BetSelectionType.objects.filter(
						bet_type=instance.id, 
						bet_selection_type_details=selection_type.get('bet_selection_type_details')).get()

					serializer  = BetSelectionSerializer(details, data=selection_data)
				except ObjectDoesNotExist:
					serializer  = BetSelectionSerializer(data=selection_data)

				if serializer.is_valid():
					serializer.save()
					validated_data['bet_selection_type'].append(selection_data)
				else:
					raise serializers.ValidationError(serializer.errors)

		audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'BetType', 'BetType', validated_data)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				AuditChanges.data_changes(audit, field_name, old_value, new_value)

		instance.save()
		return instance

class GameBetTypeSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameBetType
		fields = ('id','game_type','name','game_bet')

	def to_representation(self, obj):
		return {
			'id' : obj.id,
			'game_type' : obj.game_type.id,
			'game_name' : obj.game_type.name,
			'name' : obj.name,
			'selection' : obj.bet_short_name
		}