import json
from .models import *
from bet.models import *
from role.models import *
from market.models import *
from django.conf import settings
from rest_framework import serializers
from django.core.exceptions import ObjectDoesNotExist

class GameMarketProfileSerializer(serializers.ModelSerializer):
	id = serializers.IntegerField(required=False)

	class Meta:
		model = GameProfileMarket
		fields = ('id','game_market_name','market_type','market_option', 'order_number', 'selected')

	def to_representation(self, obj):

		result_type = dict(RESULT_TYPE_OPTIONS)

		data = {
			'id' : obj.id,
			'market_type' : obj.market_type.id,
			'order_number' : obj.order_number,
			'name' : obj.market_type.name,
			'game_market_name' : obj.game_market_name,
			'bet_type' : obj.market_type.bet_type.short_name,
			'market_option' : obj.market_option,
			'selection' : [row.bet_selection_type_details.name for row in obj.market_type.bet_type.bet_selection_type.all() if row.selected],
			# 'selection' : [row.bet_selection_type_details.name for row in obj.market_type.bet_type.betselectiontype_set.all() if row.selected],
			'handicap' : obj.market_type.bet_type.allow_handicap,
			'result_type' : result_type.get(obj.market_type.bet_type.result_type),
			'selected' : obj.selected
		}

		return data

class GameProfileSerializer(serializers.ModelSerializer):
	profilemarket = GameMarketProfileSerializer(required=False,many=True)

	class Meta:
		model = GameProfile
		fields = ('id','game_type','game_profile_name', 'description', 'status','num_maps','num_rounds','profilemarket')

	def create(self, validated_data):
		game_profile_market = validated_data.pop('profilemarket', False)
		game_profile = GameProfile.objects.create(**validated_data)

		validated_data['game_type'] = game_profile.game_type.name
		validated_data['profilemarket'] = []	

		if game_profile_market:
			profile_market = []
			for row in game_profile_market:
				profile_market.append(GameProfileMarket(game_profile=game_profile,**row))
				validated_data['profilemarket'].append({
					'game_market_name' : row['game_market_name'],
					'market_type' : row['market_type'].name,
					'market_option' : row['market_option'],
					'order_number' : row['order_number']if row.get('order_number') else 0,
					'selected' : row['selected']})
			GameProfileMarket.objects.bulk_create(profile_market)
		
		audit = AuditLogs.esport_audit_logs(game_profile.game_profile_name, 'Create', 'game-profile', 'game-profile', validated_data)
		return game_profile

	def to_representation(self, obj):
		profilemarket_list = []
		for row in obj.profilemarket.all():
			serializer = GameMarketProfileSerializer(row)
			profilemarket_list.append(serializer.data)

		return {
			'id': obj.id,
			'game_type_id': obj.game_type.id,
			'game_type_name': obj.game_type.name,
			'game_profile_name': obj.game_profile_name,
			'description': obj.description,
			'status': obj.status,
			'num_maps' : obj.num_maps,
			'num_rounds' : obj.num_rounds,
			'profilemarket': profilemarket_list
		}

	def update(self, instance, validated_data):
		profile_market = []
		game_profile_market = validated_data.pop('profilemarket', False)

		instance.game_type = validated_data.get('game_type', instance.game_type)
		instance.game_profile_name = validated_data.get('game_profile_name', instance.game_profile_name)
		instance.description = validated_data.get('description', instance.description)
		instance.status = validated_data.get('status', instance.status)
		instance.num_maps = validated_data.get('num_maps', instance.num_maps)
		instance.num_rounds = validated_data.get('num_rounds', instance.num_rounds)
		
		validated_data['game_type'] = instance.game_type.name
		validated_data['profilemarket'] = [{
					'game_market_name' : row['game_market_name'],
					'market_type' : row['market_type'].id,
					'market_option' : row['market_option'],
					'order_number' : row['order_number'],
					'selected' : row['selected']
				} for row in game_profile_market]

		audit = AuditLogs.esport_audit_logs(instance.game_profile_name, 'Update', 'game-profile', 'game-profile', validated_data)
		
		if game_profile_market:
			ids = [row['id'] for row in game_profile_market if 'id' in row]

			GameProfileMarket.objects.filter(game_profile=instance.id).exclude(pk__in=ids).update(selected=False)

			for row in game_profile_market:
				if 'id' in row:
					
					try:
						game_market_prof = GameProfileMarket.objects.get(pk=row['id'])
						game_market_prof.game_market_name = row.get('game_market_name', game_market_prof.game_market_name)
						game_market_prof.market_type = row.get('market_type', game_market_prof.market_type)
						game_market_prof.market_option = row.get('market_option', game_market_prof.market_option)
						game_market_prof.order_number = row.get('order_number', game_market_prof.order_number)
						game_market_prof.selected = row.get('selected', game_market_prof.selected)

						if game_market_prof.changes():
							changes = game_market_prof.changes()
							for row in changes:
								field_name = row
								old_value = changes[row][0]
								new_value = changes[row][1]
								AuditChanges.data_changes(audit, field_name, old_value, new_value)

						game_market_prof.save()
					except ObjectDoesNotExist:
						pass
				else:
					GameProfileMarket.objects.create(game_profile=instance, **row)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				AuditChanges.data_changes(audit, field_name, old_value, new_value)

		instance.save()

		return instance

class GameSettingSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameSettings
		fields = ('id','setting_key', 'setting_value')

	def to_representation(self, obj):

		return {
			'id' : obj.id,
			'setting_key' : obj.setting_key,
			'setting_value' : float(obj.setting_value) 
		}

class GameProfileSerial(serializers.ModelSerializer):

	class Meta:
		model = GameProfile
		fields = ('id','game_profile_name', 'description', 'status')

class GameSerializer(serializers.ModelSerializer):
	# game_type_profile = GameProfileSerial(required=False, many=True)
	# market_type_profile = serializers.SerializerMethodField()

	class Meta:
		model = GameType
		fields = ('id','name','short_name','game_logo')

	def to_representation(self, obj):
		return {
			'id':  obj.id,
			'name': obj.name,
			'short_name': obj.short_name,
			'game_logo': settings.S3_URL + str(obj.game_logo) if obj.game_logo else None,
		}

	def create(self, validated_data):
		game_type = GameType.objects.create(**validated_data)

		return game_type

	def update(self, instance, validated_data):
		instance.name = validated_data.get('name', instance.name)
		instance.short_name = validated_data.get('short_name', instance.short_name)
		instance.game_logo = validated_data.get('game_logo', instance.game_logo)
		instance.save()

		return instance

	def get_market_type_profile(self, obj):
		queryset = MarketType.objects.filter(game_type=obj.id)
		
		return [{ 'id' : row.id ,  
		          'name' : row.name , 
		          'short_name' : row.short_name } for row in queryset]

class GameAdsSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameAds
		fields = ('id','ads_image','ads_url')

class UpdateSettingSerializer(serializers.ModelSerializer):
	id = serializers.IntegerField(required=True)

	class Meta:
		model = GameSettings
		fields = ('id','setting_key', 'setting_value')
