from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from competition.models import Competition, Event, Odds
from game.models import GameProfileMarket
from cerberus import Validator
from bet.models import BetType, BetSelectionType
from game.models import GameType
from role.models import *
from .models import *
import re

class EventOddsSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id', )

	def to_representation(self, obj):

		game_profile = obj.competition.game_profile.profilemarket.filter(selected=True)
		num_maps = obj.competition.game_profile.num_maps

		odd_event = obj.odds_event.all().exclude(market_option='match')

		serializers = MarketOddSerializer(odd_event, many=True)

		return {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'competition_id' : obj.competition.id,
			'competition' : obj.competition.name,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'market_profile' : None,
			'market_profile_id' : None,
			# 'market_profile' : obj.competition.market_profile.name,
			# 'market_profile_id' : obj.competition.market_profile.id,
			'participant_home' : obj.home_participant.name,
			'participant_away' : obj.away_participant.name,
			'stream_url' : obj.competition.live_stream,
			'scoreline' : obj.scoreline,
			'num_markets' : odd_event.count(),
			'odds' : serializers.data
		}


class MarketStraightDetailSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id', )

	def frange(self, x, y, jump):
		while x < y:
			yield x
			x += jump

	def to_representation(self, obj):

		game_profile = obj.competition.game_profile.profilemarket.filter(selected=True)
		num_maps = obj.competition.game_profile.num_maps

		odd_event = obj.odds_event.all()

		if odd_event.count() <= 0:
			round_maps = game_profile.filter(market_option='round')

			if round_maps.count() > 0 and num_maps > 0:
				i = 1
				for i in range(i, num_maps + 1):
					for rm in round_maps:
						rm_data = {}
						rm_bet_sel = rm.market_type.bet_type.bet_selection_type.filter(selected=True)

						for sel in rm_bet_sel:
							rm_data[sel.bet_selection_type_details.name.lower()] = float(0.00)

						odds  = {
							'event' : obj,
							'game_market_profile' : rm, 
							'bet_type': rm.market_type.bet_type,
							'game_market_name' : 'MAP {} {}'.format(i, rm.game_market_name),
							'market_type_name' : 'MAP {} {}'.format(i, rm.game_market_name),
							'market_option': rm.market_option,
							'order_number': rm.order_number,
							'lock_bets' : True,
							'odds' : rm_data
						}

						odds_id = Odds.objects.create(**odds)

			for row in game_profile.exclude(market_option='round'):
				odd_data = {}
				bet_sel = row.market_type.bet_type.bet_selection_type.filter(selected=True)
			
				for selec in bet_sel:
					odd_data[selec.bet_selection_type_details.name.lower()] = float(0.00)

				odds  = {
					'event' : obj,
					'game_market_profile' : row,
					'bet_type': rm.market_type.bet_type,
					'game_market_name' : row.game_market_name,
					'market_type_name' : row.game_market_name,
					'market_option': row.market_option,
					'order_number': row.order_number,
					'lock_bets' : True,
					'odds' : odd_data
				}

				odds_id = Odds.objects.create(**odds)


		serializers = MarketOddSerializer(odd_event, many=True)

		return {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'competition_id' : obj.competition.id,
			'competition' : obj.competition.name,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'market_profile' : None,
			'market_profile_id' : None,
			# 'market_profile' : obj.competition.market_profile.name,
			# 'market_profile_id' : obj.competition.market_profile.id,
			'participant_home' : obj.home_participant.name,
			'participant_away' : obj.away_participant.name,
			'stream_url' : obj.competition.live_stream,
			'scoreline' : obj.scoreline,
			'num_markets' : odd_event.count(),
			'odds' : serializers.data
		}

class MarketOddSerializer(serializers.ModelSerializer):
	
	class Meta:
		model = Odds
		fields = ('id', )

	def frange(self, x, y, jump):
		while x < y:
			yield x
			x += jump

	def to_representation(self, obj):
		h = ['home', 'odd', 'over', 'yes']
		a = ['away', 'even', 'under', 'no']
		d = ['draw']
		
		handicap = False

		if obj.bet_type.allow_handicap and (obj.handicap_from != 0 and obj.handicap_to != 0):
			handicap_from = obj.handicap_from
			handicap_to = obj.handicap_to

			try:
				hf = float(handicap_from)
				ht = float(handicap_to)
				interval = float(obj.interval)

				handcap = list(self.frange(hf, ht, interval))
				if handcap[-1] < ht:
					handcap.append(ht)

				handicap = [x for x in handcap if not x.is_integer()]
			except:
				pass

		market_data = {
			'odds_id' : obj.id,
			'market_option' : obj.market_option,
			'game_market_name' : obj.game_market_name if obj.game_market_name else obj.market_type_name,
			'market_name' : obj.market_type_name,
			'lock_bets': obj.lock_bets,
			'handicap' : False if not handicap else handicap,
			'status' : obj.status,
			'selection': obj.bet_type_selection,
			'market_type_name' : obj.market_type_name,
			'market_type_short_name' : obj.market_type_short_name,
			'handicap_from' : obj.handicap_from,
			'handicap_to' : obj.handicap_to,
			'handicap_value' : obj.handicap,
			'interval' : obj.interval,
			'base_spread' : obj.base_spread
		}

		bet_selection_type = obj.bet_type.bet_selection_type.filter(selected=True)

		for st in bet_selection_type:
			selection_type_name = st.bet_selection_type_details.name.lower()

			if selection_type_name in h:
				total_bets = obj.total_bets_home

			if selection_type_name in a:
				total_bets = obj.total_bets_away
			
			if selection_type_name in d:
				total_bets_draw = obj.total_bets_draw
			try:
				if selection_type_name in obj.odds:
					market_data.update({
						selection_type_name : "%.2f" % round(obj.odds[selection_type_name], 2),
						'total_bets_{}'.format(selection_type_name): sum(total_bets),
						'number_bets_{}'.format(selection_type_name): len(total_bets)
					})
			except:
				market_data.update({
					'total_bets_draw' : sum(total_bets_draw),
					'total_bets_draw' : len(total_bets_draw)
				})

			if selection_type_name == 'home':
				market_data.update({
					'total_bets_draw': 0,
					'number_bets_draw': 0
			})

		return market_data

class MarketStraightSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id', )

	def frange(self, x, y, jump):
		while x < y:
			yield x
			x += jump

	def to_representation(self, obj):

		game_profile = obj.competition.game_profile.profilemarket.filter(selected=True)
		num_maps = obj.competition.game_profile.num_maps

		odd_event = obj.odds_event.all()

		if odd_event.filter(market_option='match').count() <= 0:
			round_maps = game_profile.filter(market_option='round')

			if round_maps.count() > 0 and num_maps > 0:
				i = 1
				for i in range(i, num_maps + 1):
					for rm in round_maps:
						rm_data = {}
						rm_bet_sel = rm.market_type.bet_type.bet_selection_type.filter(selected=True)

						for sel in rm_bet_sel:
							rm_data[sel.bet_selection_type_details.name.lower()] = float(0.00)

						odds = {
								'event' : obj,
								'game_market_profile' : rm, 
								'bet_type': rm.market_type.bet_type,
								'game_market_name' : 'MAP {} {}'.format(i, rm.game_market_name),
								'market_type_name' : 'MAP {} {}'.format(i, rm.game_market_name),
								'market_option': rm.market_option,
								'order_number': rm.order_number,
								'lock_bets' : True,
								'odds' : rm_data
						}

						odds_id = Odds.objects.create(**odds)

			for row in game_profile.exclude(market_option='round'):
				odd_data = {}
				bet_sel = row.market_type.bet_type.bet_selection_type.filter(selected=True)
			
				for selec in bet_sel:
					odd_data[selec.bet_selection_type_details.name.lower()] = float(0.00)

				odds  = {
					'event' : obj,
					'game_market_profile' : row, 
					'bet_type': row.market_type.bet_type,
					'game_market_name' : row.game_market_name,
					'market_type_name' : row.game_market_name,
					'market_option': row.market_option,
					'order_number': row.order_number,
					'lock_bets' : True,
					'odds' : odd_data
				}

				odds_id = Odds.objects.create(**odds)

		serializers = MarketOddSerializer(odd_event.filter(market_option='match'), many=True)

		return {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'scoreline' : obj.scoreline,
			'competition_id' : obj.competition.id,
			'competition' : obj.competition.name,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'market_profile' : None,
			'market_profile_id' : None,
			# 'market_profile' : obj.competition.market_profile.name,
			# 'market_profile_id' : obj.competition.market_profile.id,
			'participant_home' : obj.home_participant.name,
			'participant_away' : obj.away_participant.name,
			'stream_url' : obj.competition.live_stream,
			'num_markets' : odd_event.count(),
			'odds' : serializers.data
		}

class MarketTypeSerializer(serializers.ModelSerializer):
	
	class Meta:
		model = MarketType
		fields = ('id','name','short_name', 'game_type','bet_type','handicap_from','handicap_to','interval','status')

	def validate(self, data):
		request = self.context['request']

		if request.method == 'POST':
			if 'bet_type' in data:
				bet_type = data['bet_type']
				if bet_type.allow_handicap == True:
					handicap_from = data.get('handicap_from', False)
					handicap_to = data.get('handicap_to', False)
					interval = data.get('interval', False)
					
					if interval and interval == 'NA':
						raise serializers.ValidationError({'interval': 'Allow handicap is enabled, interval is required'})

					if handicap_from and handicap_from == 'NA':
						raise serializers.ValidationError({'handicap': 'Allow handicap is enabled, handicap_from is required'})

					if handicap_to and handicap_to == 'NA':
						raise serializers.ValidationError({'handicap': 'Allow handicap is enabled, handicap_to is required'})

					if (handicap_from > handicap_to) or (handicap_from == handicap_to):
						raise serializers.ValidationError({'handicap': 'Invalid handicap_from and handicap_to range.'})
		
		if request.method == 'PUT' or request.method == 'PATCH':
			path_info = request.META['PATH_INFO']
			pk = "".join(re.findall(r'\b\d+\b', path_info))
			
			market_type = MarketType.objects.get(pk=pk)
			
			if market_type.bet_type.allow_handicap == True:
				handicap_from = data.get('handicap_from', False)
				handicap_to = data.get('handicap_to', False)
				interval = data.get('interval', False)

				if interval and interval == 'NA':
					raise serializers.ValidationError({'interval': 'Allow handicap is enabled, interval is required'})

				if handicap_from and handicap_from == 'NA':
					raise serializers.ValidationError({'handicap': 'Allow handicap is enabled, handicap_from is required'})

				if handicap_to and handicap_to == 'NA':
					raise serializers.ValidationError({'handicap': 'Allow handicap is enabled, handicap_to is required'})

				if (handicap_from > handicap_to) or (handicap_from == handicap_to):
					raise serializers.ValidationError({'handicap': 'Invalid handicap_from and handicap_to range.'})

		return data

	def create(self, validated_data):
		market = MarketType.objects.create(**validated_data)

		validated_data['bet_type'] = market.bet_type.id
		validated_data['game_type'] = market.game_type.id
		
		audit = AuditLogs.esport_audit_logs(market.name, 'Create', 'market', 'market', validated_data)

		return market

	def update(self, instance, validated_data):
		instance.name = validated_data.get('name', instance.name)
		instance.short_name = validated_data.get('short_name', instance.short_name)
		instance.game_type = validated_data.get('game_type', instance.game_type)
		instance.bet_type = validated_data.get('bet_type', instance.bet_type)
		instance.handicap_from = validated_data.get('handicap_from', instance.handicap_from)
		instance.handicap_to = validated_data.get('handicap_to', instance.handicap_to)
		instance.interval = validated_data.get('interval', instance.interval)
		instance.status = validated_data.get('status', instance.status)
		
		validated_data['bet_type'] = instance.bet_type.id
		validated_data['game_type'] = instance.game_type.id
		
		audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'market', 'market', validated_data)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				AuditChanges.data_changes(audit, field_name, old_value, new_value)
		
		instance.save()

		return instance

	def to_representation(self, obj):
		bet_selection_type_data = []
		try:
			selection_type = BetSelectionType.objects.filter(bet_type=obj.bet_type.id)
			for row in selection_type:
				bet_selection_type_data.append({
					"id": row.bet_selection_type_details.id,
					"name": row.bet_selection_type_details.name
					})
		except:
			pass
		
		result_type = 'Scoreline' if obj.bet_type.result_type == 'S' else 'Proposition'
		return {
			"id": obj.id,
			"name": obj.name,
			"short_name": obj.short_name,
			"game_type_id": obj.game_type.id,
			"game_type_name": obj.game_type.name,
			"bet_type_id": obj.bet_type.id,
			"bet_type_name": obj.bet_type.name,
			"bet_type_short_name": obj.bet_type.short_name,
			"bet_type_result_type": result_type,
			"bet_type_category": obj.bet_type.category,
			"bet_type_selection": bet_selection_type_data,
			"handicap_from": obj.handicap_from,
			"handicap_to": obj.handicap_to,
			"allow_handicap": obj.bet_type.allow_handicap,
			"interval": obj.interval,
			"status": obj.status
		}

class MarketProfileSerializer(serializers.ModelSerializer):
	mtsp = serializers.JSONField(default={})
	game_type = serializers.PrimaryKeyRelatedField(required=True, queryset=GameType.objects.all())

	class Meta:
		model = MarketProfileSetting
		fields = ('id','name','short_name', 'game_type', 'game_bet_type','status', 'mtsp')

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
		without_spread = mtsp.get('without_spread')

		if with_spread:
			for x in with_spread:
				if isinstance(x, dict):
					validation = Validator(MTSP_WS_SCHEMA)
					validation.validate(x)
					if validation.errors:
						raise serializers.ValidationError(validation.errors)
				else:
					raise serializers.ValidationError("Invalid json format.")

		if without_spread:
			for x in without_spread:
				if isinstance(x, dict):
					validation = Validator(MTSP_WO_SCHEMA)
					validation.validate(x)
					if validation.errors:
						raise serializers.ValidationError(validation.errors)
				else:
					raise serializers.ValidationError("Invalid json format.")

		return data


	def create(self , validated_data):
		market_profile_setting = MarketProfileSetting.objects.create(**validated_data)

		validated_data['game_type'] = market_profile_setting.game_type.id

		if validated_data.get('game_bet_type', False):
			validated_data['game_bet_type'] = market_profile_setting.game_bet_type.id

		audit = AuditLogs.esport_audit_logs(market_profile_setting.name, 'Create', 'market-profile-setting', 'market-profile-setting', validated_data)

		return market_profile_setting


	def update(self, instance, validated_data):
		
		mtsp = validated_data.get('mtsp', False)
		with_spread = mtsp.get('with_spread')
		without_spread = mtsp.get('without_spread')

		instance_with_spread = instance.mtsp.get('with_spread')
		instance_without_spread = instance.mtsp.get('without_spread')

		if with_spread:
			for row in with_spread:
				# Does not exists
				if not any(d.get('market_type', None) == row.get('market_type') for d in instance_with_spread):
					instance_with_spread.append(row)
				else:
					for i, j in enumerate(instance_with_spread):
						if j.get('market_type') == row.get('market_type'):
							instance_with_spread[i]['mtsp'] = row.get('mtsp')

		if without_spread:
			for row in without_spread:
				# Does not exists
				if not any(d.get('market_type', None) == row.get('market_type') for d in instance_without_spread):
					instance_without_spread.append(row)
					print("APPENDLANG")
				else:
					print("UPDATELANG")
					for i, j in enumerate(instance_without_spread):
						if j.get('market_type') == row.get('market_type'):
							instance_without_spread[i]['mtsp'] = row.get('mtsp')

		instance.name = validated_data.get('name', instance.name)
		instance.short_name = validated_data.get('short_name', instance.short_name)
		instance.game_type = validated_data.get('game_type', instance.game_type)
		instance.game_bet_type = validated_data.get('game_bet_type', instance.game_bet_type)
		instance.status = validated_data.get('status', instance.status)
		
		validated_data['game_type'] = instance.game_type.id
		
		if validated_data.get('game_bet_type', False):
			validated_data['game_bet_type'] = instance.game_bet_type.id

		audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'market-profile-setting', 'market-profile-setting', validated_data)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				AuditChanges.data_changes(audit, field_name, old_value, new_value)
		
		instance.save()

		return instance

	def to_representation(self, obj):

		if obj.game_type:
			game_type_id = obj.game_type.id
			game_type_name = obj.game_type.name
		else:
			game_type_id = None
			game_type_name = None

		return {
			"id": obj.id,
			"name": obj.name,
			"short_name": obj.short_name,
			"game_type_id":  game_type_id,
			"game_type_name": game_type_name,
			"status": "Active" if obj.status else "Inactive",
			"game_bet_type" : obj.game_bet_type.id if obj.game_bet_type else None,
			"mtsp": obj.mtsp
		}


class MarketOddsSerializer(serializers.ModelSerializer):
	bet_type = serializers.PrimaryKeyRelatedField(required=True, queryset=BetType.objects.all())
	market_type_name = serializers.CharField(required=True)
	market_type_short_name = serializers.CharField(required=True)

	class Meta:
		model = Odds
		fields = ('id','event','bet_type','game_market_name','market_option', 'market_type_name', 'market_type_short_name', 'handicap_from', 'handicap_to', 'interval', 'odds')

	def validate(self, data):
		request = self.context['request']

		if request.method == 'POST':
			if 'bet_type' in data:
				bet_type = data['bet_type']
				if bet_type.allow_handicap == True:
					handicap_from = data.get('handicap_from', False)
					handicap_to = data.get('handicap_to', False)
					interval = data.get('interval', False)
					
					if not interval or interval == 'NA':
						raise serializers.ValidationError({'interval': 'Allow handicap is enabled, interval is required'})

					if not handicap_from or handicap_from == 'NA':
						raise serializers.ValidationError({'handicap': 'Allow handicap is enabled, handicap_from is required'})

					if not handicap_to or handicap_to == 'NA':
						raise serializers.ValidationError({'handicap': 'Allow handicap is enabled, handicap_to is required'})

					if (handicap_from > handicap_to) or (handicap_from == handicap_to):
						raise serializers.ValidationError({'handicap': 'Invalid handicap_from and handicap_to range.'})
		return data

	def create(self, validated_data):

		odds_data = {}

		bet_type = validated_data.get('bet_type')

		for row in bet_type.bet_selection_type.filter(selected=True):
			odds_data[row.bet_selection_type_details.name.lower()] = float(0.00)

		# event = validated_data.get('event')
		# event.in_play_trigger = False
		# event.save()

		validated_data['game_market_name'] = validated_data.get('market_type_name')
		validated_data['odds'] = odds_data
		
		odds = Odds.objects.create(**validated_data)

		validated_data['event'] = odds.event.id
		validated_data['bet_type'] = odds.bet_type.id

		audit = AuditLogs.esport_audit_logs(odds.id, 'Create', 'odds', 'odds', validated_data)

		return odds

class CalculationSerializer(serializers.Serializer):
	odds = serializers.DecimalField(required=True, max_digits=5, decimal_places=3)
	bet_amount = serializers.DecimalField(required=True, max_digits=5, decimal_places=2)
	market_type_id = serializers.IntegerField(required=True)
	market_profile_id = serializers.IntegerField(required=True)

	def validate(self, data):
		odds = data.get('odds')
		bet_amt = data.get('bet_amount')
		market_type_id = data.get('market_type_id')
		market_profile_id = data.get('market_profile_id')

		market_type = MarketType.objects.get(pk=market_type_id)
		market_profile = MarketProfileSetting.objects.get(pk=market_profile_id)

		markettype_shortname = market_type.short_name

		if market_type.bet_type.category == 'WO':
			spread = 'without_spread'
		elif market_type.bet_type.category == 'WS':
			spread = 'with_spread'

		mtsp = market_profile.mtsp
		mtsp_spread = mtsp.get(spread)

		mtsp_settings = [row.get('mtsp') for row in mtsp_spread if row.get('market_type') == markettype_shortname][0]
		
		# without spread
		wo_max_payout = mtsp_settings.get('max_payout')
		wo_min_bet_multiplier = mtsp_settings.get('min_bet_multiplier')
		wo_selection_trigger_payout_tier1 = mtsp_settings.get('selection_trigger_payout_tier1')
		wo_selection_trigger_payout_tier2 = mtsp_settings.get('selection_trigger_payout_tier2')
		wo_selection_trigger_payout_tier3 = mtsp_settings.get('selection_trigger_payout_tier3')
		wo_selection_auto_odds_change_percent_tier1 = mtsp_settings.get('selection_auto_odds_change_percent_tier1')
		wo_selection_auto_odds_change_percent_tier2 = mtsp_settings.get('selection_auto_odds_change_percent_tier2')
		wo_selection_auto_odds_change_percent_tier3 = mtsp_settings.get('selection_auto_odds_change_percent_tier3')

		if (bet_amt * odds) > wo_max_payout:
			raise serializers.ValidationError({'detail': 'Adjust maximum bet amount'}) 

		return data






