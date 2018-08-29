from django.db.models.functions import Lower
from rest_framework import serializers
from .models import *
from role.models import *
from game.models import GameType, GameProfile
from bet.models import BetSelectionTypeDetail
from django.core.exceptions import ObjectDoesNotExist
from cerberus import Validator
from django.conf import settings
from django.db.models import Q
import re, collections

class CompetitionSerializer(serializers.ModelSerializer):
	game_type = serializers.PrimaryKeyRelatedField(required=True, queryset=GameType.objects.all())
	game_profile = serializers.PrimaryKeyRelatedField(required=True, queryset=GameProfile.objects.all())

	class Meta:
		model = Competition
		fields = ('id','name','short_name', 'game_type','game_profile','market_profile','status','combo_bet',
				  'order_number','start_date','end_date','live_stream','competition_logo')

	def validate(self, data):
		request = self.context['request']

		if request.method == 'POST':
			if 'game_profile' in data and 'game_type' in data:
				game_type = data['game_type']
				game_profile = data['game_profile'].id
				
				try:
					gprofile = GameProfile.objects.get(pk=game_profile, game_type=game_type)
				except ObjectDoesNotExist:
					raise serializers.ValidationError({'game_profile': 'Game profile is invalid.'})
		return data

	def create(self, validated_data):
		competition = Competition.objects.create(**validated_data)

		validated_data['game_type'] = competition.game_type.id
		validated_data['game_profile'] = competition.game_profile.id
		validated_data['market_profile'] = None
		validated_data['start_date'] = competition.start_date.strftime('%Y-%m-%d %H:%M:%S')
		validated_data['end_date'] = competition.end_date.strftime('%Y-%m-%d %H:%M:%S')
		validated_data['competition_logo'] = None
		
		audit = AuditLogs.esport_audit_logs(competition.name, 'Create', 'Competition', 'Competition', validated_data)

		return competition

	def update(self, instance, validated_data):
		instance.name = validated_data.get('name', instance.name)
		instance.short_name = validated_data.get('short_name', instance.short_name)
		instance.game_type = validated_data.get('game_type', instance.game_type)
		instance.game_profile = validated_data.get('game_profile', instance.game_profile)
		instance.market_profile = validated_data.get('market_profile', instance.market_profile)
		instance.status = validated_data.get('status', instance.status)
		instance.combo_bet = validated_data.get('combo_bet', instance.combo_bet)
		instance.order_number = validated_data.get('order_number', instance.order_number)
		instance.start_date = validated_data.get('start_date', instance.start_date)
		instance.end_date = validated_data.get('end_date', instance.end_date)
		instance.live_stream = validated_data.get('live_stream', instance.live_stream)
		instance.competition_logo = validated_data.get('competition_logo', instance.competition_logo)

		validated_data['game_type'] = instance.game_type.id
		validated_data['game_profile'] = instance.game_profile.id
		validated_data['market_profile'] = instance.market_profile.id
		validated_data['start_date'] = instance.start_date.strftime('%Y-%m-%d %H:%M:%S') if validated_data.get('start_date', False) else None
		validated_data['end_date'] = instance.end_date.strftime('%Y-%m-%d %H:%M:%S') if validated_data.get('end_date', False) else None
		validated_data['competition_logo'] = None

		audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'Competition', 'Competition', validated_data)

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
		return {
			'id' : obj.id,
			'name' : obj.name,
			'short_name' : obj.short_name,
			'game_type_id' : obj.game_type.id,
			'game_type_name' : obj.game_type.name,
			'game_profile_id' : obj.game_profile.id,
			'game_profile_name' : obj.game_profile.game_profile_name,
			'market_profile_id' : None,
			'market_profile_name' : None,
			'order_number': obj.order_number,
			'status' : obj.status,
			'combo_bet': obj.combo_bet,
			'start_date': obj.start_date,
			'end_date' : obj.end_date,
			'live_stream' : obj.live_stream,
			'competition_logo' : settings.BASE_URL + settings.MEDIA_URL + str(obj.competition_logo) if obj.competition_logo else None,
		}

class EventSerializer(serializers.ModelSerializer):
	in_play = serializers.BooleanField(required=False, default=False)
	in_play_trigger = serializers.BooleanField(required=False, default=False)
	event_closed_date =  serializers.DateTimeField(required=False)

	class Meta:
		model = Event
		fields = ('id', 'name','competition', 'home_participant', 'away_participant','description','live_stream','max_bet','max_payout','in_play','in_play_trigger','auto_pause',
				  'event_date','event_closed_date','ground_type','order_number', 'status','scoreline')

	def validate(self, data):
		request = self.context['request']

		if request.method == 'POST':
			home_participant = data['home_participant']
			away_participant = data['away_participant']

			if home_participant == away_participant:
				raise serializers.ValidationError({"participants": "Home and Away participant should be different."})

		scoreline = data.get('scoreline', False)

		if scoreline:
			if not re.match(r"[0-9][0-9]{0,2}[:][0-9][0-9]{0,2}$", scoreline):
				raise serializers.ValidationError({'scoreline': 'Invalid Scoreline pattern. (ex: 5:1)'})

		return data

	def create(self, validated_data):
		event = Event.objects.create(**validated_data)

		game_profile = event.competition.game_profile.profilemarket.filter(selected=True)
		num_maps = event.competition.game_profile.num_maps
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
						'event' : event,
						'game_market_profile' : rm,
						'bet_type': rm.market_type.bet_type,
						'game_market_name' : 'MAP {} {}'.format(i, rm.game_market_name),
						'market_type_name' : rm.market_type.name,
						'market_type_short_name' : rm.market_type.short_name,
						'market_option': rm.market_option,
						'order_number': rm.order_number,
						'interval' : rm.market_type.interval,
						'handicap_from' : rm.market_type.handicap_from,
						'handicap_to' : rm.market_type.handicap_to,
						'lock_bets' : True,
						'bet_type_name' : rm.market_type.bet_type.short_name,
						'bet_category' : rm.market_type.bet_type.category,
						'bet_result_type' : rm.market_type.bet_type.result_type,
						'bet_type_selection' : [sel.bet_selection_type_details.name.lower() for sel in rm_bet_sel],
						'base_spread' : rm.market_type.bet_type.base_spread,
						'max_bet_weightage' : rm.market_type.bet_type.max_bet_weightage,
						'game_type_id' : event.competition.game_type.id,
						'game_type_name' : event.competition.game_type.name,
						# 'market_profile_name' : event.competition.market_profile.name,
						# 'market_profile_id' : event.competition.market_profile.id,
						'participant_home_name' : event.home_participant.name,
						'participant_away_name' : event.away_participant.name,
						'competition_stream_url' : event.competition.live_stream,
						'odds' : rm_data
					}

					odds_id = Odds.objects.create(**odds)

		for row in game_profile.exclude(market_option='round'):
			odd_data = {}

			bet_selection_type = row.market_type.bet_type.bet_selection_type.filter(selected=True)

			for bet_selection in bet_selection_type:
				odd_data[bet_selection.bet_selection_type_details.name.lower()] = float(0.00)

			odds  = {
				'event' : event, 
				'game_market_profile' : row,
				'odds' : odd_data,
				'bet_type' : row.market_type.bet_type,
				'game_market_name' : row.game_market_name,
				'market_type_name' : row.market_type.name,
				'market_type_short_name' : row.market_type.short_name,
				'market_option': row.market_option,
				'interval' : row.market_type.interval,
				'handicap_from' : row.market_type.handicap_from,
				'handicap_to' : row.market_type.handicap_to,
				'order_number': row.order_number,
				'bet_type_name' : row.market_type.bet_type.short_name,
				'bet_category' : row.market_type.bet_type.category,
				'bet_result_type' : row.market_type.bet_type.result_type,
				'bet_type_selection' : [sel.bet_selection_type_details.name.lower() for sel in bet_selection_type],
				'base_spread' : row.market_type.bet_type.base_spread,
				'max_bet_weightage' : row.market_type.bet_type.max_bet_weightage,
				'game_type_id' : event.competition.game_type.id,
				'game_type_name' : event.competition.game_type.name,
				'participant_home_name' : event.home_participant.name,
				'participant_away_name' : event.away_participant.name,
				'competition_stream_url' : event.competition.live_stream
			}

			odds = Odds.objects.create(**odds)

		validated_data['competition'] = event.competition.id
		validated_data['home_participant'] = event.home_participant.id
		validated_data['away_participant'] = event.away_participant.id
		validated_data['event_date'] = event.event_date.strftime('%Y-%m-%d %H:%M:%S')
		validated_data['event_closed_date'] = event.event_closed_date.strftime('%Y-%m-%d %H:%M:%S') if event.event_closed_date else None

		audit = AuditLogs.esport_audit_logs(event.name, 'Create', 'Event', 'Event', validated_data)

		return event

	def update(self, instance, validated_data):
		instance.name = validated_data.get('name', instance.name)
		instance.competition = validated_data.get('competition', instance.competition)
		instance.home_participant = validated_data.get('home_participant', instance.home_participant)
		instance.away_participant = validated_data.get('away_participant', instance.away_participant)
		instance.description = validated_data.get('description', instance.description)
		instance.in_play = validated_data.get('in_play', instance.in_play)
		instance.auto_pause = validated_data.get('auto_pause', instance.auto_pause)
		instance.event_date = validated_data.get('event_date', instance.event_date)
		instance.event_closed_date = validated_data.get('event_closed_date', instance.event_closed_date)
		instance.ground_type = validated_data.get('ground_type', instance.ground_type)
		instance.live_stream  = validated_data.get('live_stream', instance.live_stream)
		instance.status = validated_data.get('status', instance.status)
		instance.scoreline = validated_data.get('scoreline', instance.scoreline)
		instance.max_bet = validated_data.get('max_bet', instance.max_bet)
		instance.max_payout = validated_data.get('max_payout', instance.max_payout)

		if validated_data.get('event_date'):
			event_date = instance.event_date.strftime("%Y%m%d%H%M%S")
			now = datetime.now().strftime("%Y%m%d%H%M%S")
			if (event_date > now):
				instance.in_play_trigger = False
	
		validated_data['competition'] = instance.competition.id
		validated_data['home_participant'] = instance.home_participant.id
		validated_data['away_participant'] = instance.away_participant.id
		validated_data['event_date'] = instance.event_date.strftime('%Y-%m-%d %H:%M:%S') if validated_data.get('event_date', False) else None
		validated_data['event_closed_date'] = instance.event_closed_date.strftime('%Y-%m-%d %H:%M:%S') if validated_data.get('event_closed_date', False) else None

		audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'Event', 'Event', validated_data)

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
		return {
			"id": obj.id,
			"game_type_id" : obj.competition.game_type.id,
			"game_type_name" : obj.competition.game_type.name,
			"competition_id": obj.competition.id,
			"competition_name": obj.competition.name,
			"home_participant_id": obj.home_participant.id,
			"home_participant_name": obj.home_participant.name,
			"away_participant_id": obj.away_participant.id,
			"away_participant_name": obj.away_participant.name,
			"name": obj.name,
			"description": obj.description,
			"live_stream" : obj.live_stream,
			"in_play": obj.in_play,
			"in_play_tigger": obj.in_play_trigger,
			"auto_pause": obj.auto_pause,
			"event_date": obj.event_date,
			"event_closed_date": obj.event_closed_date,
			"ground_type": obj.ground_type,
			"order_number": obj.order_number,
			"status": obj.status,
			"scoreline" : obj.scoreline,
			"max_bet" : obj.max_bet,
			"max_payout" : obj.max_payout
		}

class ParticipantSerializer(serializers.ModelSerializer):

	class Meta:
		model = Participant
		fields = ('id','game_type','name', 'short_name', 'participant_type','participant_logo','status')
	
	def validate(self, data):
		request = self.context['request']

		if request.method == 'POST':
			game_type = data['game_type']
			name = data['name']
			duplicate = Participant.objects.filter(game_type=game_type,name=name)
			
			if duplicate.count() != 0:
				raise serializers.ValidationError({"name": "Participant name should be unique."})

		if request.method == 'PUT' or request.method == 'PATCH':
			path_info = request.META['PATH_INFO']
			pk = "".join(re.findall(r'\b\d+\b', path_info))
			participant = Participant.objects.get(pk=pk)

			game_type = data.get('game_type', False)
			name = data.get('name', False)

			if name:
				if name != participant.name:
					duplicate = Participant.objects.filter(Q(game_type=participant.game_type,name=name) | Q(game_type=game_type,name=name))
					
					if duplicate.count() != 0:
						raise serializers.ValidationError({"name": "Participant name should be unique."})
		return data

	def create(self, validated_data):
		participant = Participant.objects.create(**validated_data)

		validated_data['game_type'] = participant.game_type.id
		validated_data.pop('participant_logo',False)
		
		audit = AuditLogs.esport_audit_logs(participant.name, 'Create', 'Participant', 'Participant', validated_data)

		return participant

	def update(self, instance, validated_data):
		instance.name = validated_data.get('name', instance.name)
		instance.game_type = validated_data.get('game_type', instance.game_type)
		instance.short_name = validated_data.get('short_name', instance.short_name)
		instance.participant_type = validated_data.get('participant_type', instance.participant_type)
		instance.participant_logo = validated_data.get('participant_logo', instance.participant_logo)
		instance.status = validated_data.get('status', instance.status)

		validated_data['game_type'] = instance.game_type.id
		validated_data.pop('participant_logo', False)

		audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'Participant', 'Participant', validated_data)
		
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
		return {
			'id' : obj.id,
			'game_type_id' : obj.game_type.id,
			'game_type_name' : obj.game_type.name,
			'name' : obj.name,
			'short_name' : obj.short_name,
			'participant_type' : obj.participant_type,
			'participant_logo' : settings.BASE_URL + settings.MEDIA_URL + str(obj.participant_logo) if obj.participant_logo else None,
			'status' : obj.status
		}

class NewOddsSerializer(serializers.ModelSerializer):
	odds = serializers.JSONField(default={})
	accumulative_home_amount = serializers.DecimalField(required=False, max_digits=5, decimal_places=2)
	accumulative_away_amount = serializers.DecimalField(required=False, max_digits=5, decimal_places=2)

	class Meta:
		model = Odds
		fields = ( 'id', 
				   'odds', 
				   'event', 
				   'game_market_profile', 
				   'lock_bets', 
				   'total_bets_home',
				   'total_bets_away',
				   'total_bets_draw',
				   'accumulative_home_amount', 
				   'accumulative_away_amount',
				   'status'
				 )


class PlaceBetSerializer(serializers.BaseSerializer):
	odds_id = serializers.PrimaryKeyRelatedField(required=True, queryset=Odds.objects.all())
	odds = serializers.DecimalField(required=True, max_digits=5, decimal_places=2)
	bet_amount = serializers.IntegerField(required=True)
	participant_type = serializers.ChoiceField(required=True, 
		choices=BetSelectionTypeDetail.objects.values_list(Lower('name'), flat=True))

	def to_internal_value(self, data):
		odds_id = data.get('odds_id')
		odds = data.get('odds')
		bet_amount = data.get('bet_amount')
		participant_type = data.get('participant_type')
		print("PARTICIPANT TYPE: {}".format(participant_type))

		if not odds_id:
			raise serializers.ValidationError({'odds_id': 'This field is required.'})

		if not odds:
			raise serializers.ValidationError({'odds': 'This field is required.'})

		if not participant_type:
			raise serializers.ValidationError({'participant_type': 'This field is required.'})

		try:
			odds_id = Odds.objects.get(pk=odds_id)
		except ObjectDoesNotExist:
			raise serializers.ValidationError({"odds_id": "Odds id is invalid."})
		
		setting_id = odds_id.event.competition.market_profile.id
		market_profile_setting = odds_id.market_type.get_market_profile_setting(setting_id)

		print("GET SPREAD: {}".format(odds_id.market_type.get_spread_type))

		if participant_type == 'home':
			odds_id.total_bets_home.append(bet_amount)
		elif participant_type == 'away':
			odds_id.total_bets_away.append(bet_amount)
		elif participant_type == 'draw':
			odds_id.total_bets_draw.append(bet_amount)

		if odds_id.market_type.get_spread_type == 'with_spread':
			self.with_spread_calculations(odds_id, market_profile_setting, data)

		if odds_id.market_type.get_spread_type == 'without_spread':
			self.without_spread_calculations(odds_id, market_profile_setting, data)

		return data

	def check_accumulative(self, obj, bet_amount, accumulative_trigger_amount, single_bet_is_triggered, home_or_away):
		if home_or_away == 'home':
			if bet_amount >= accumulative_trigger_amount or single_bet_is_triggered:
				obj.accumulative_home_amount = 0
			else:
				# reset accumulative if the bet goes up that it will equal to the accumulative_trigger_amount
				if (obj.accumulative_home_amount + bet_amount) >= accumulative_trigger_amount:
					obj.accumulative_home_amount = 0
				else:
					obj.accumulative_home_amount = float(obj.accumulative_home_amount) + float(bet_amount)
			print("accumulative_home_amount: {}".format(obj.accumulative_home_amount))
			# obj.save()

		if home_or_away == 'away':
			if bet_amount >= accumulative_trigger_amount or single_bet_is_triggered:
				obj.accumulative_away_amount = 0
			else:
				# reset accumulative if the bet goes up that it will equal to the accumulative_trigger_amount
				if (obj.accumulative_away_amount + bet_amount) >= accumulative_trigger_amount:
					obj.accumulative_away_amount = 0
				else:
					obj.accumulative_away_amount = float(obj.accumulative_away_amount) + float(bet_amount)
			print("accumulative_away_amount: {}".format(obj.accumulative_away_amount))

		
		# obj.save()
		return obj

	def update_odds(self, obj, new_odds, home_or_away):
		obj.odds[home_or_away] = new_odds
		# obj.save()
		return obj

	def without_spread_calculations(self, obj, market_profile_setting, data):
		odds = data.get('odds')
		bet_amount = data.get('bet_amount')
		participant_type = data.get('participant_type')

		# Market Profile Settings
		max_payout = market_profile_setting.get('mtsp')['max_payout']
		min_bet_multiplier = market_profile_setting.get('mtsp')['min_bet_multiplier']
		selection_trigger_payout_tier1 = market_profile_setting.get('mtsp')['selection_trigger_payout_tier1']
		selection_trigger_payout_tier2 = market_profile_setting.get('mtsp')['selection_trigger_payout_tier2']
		selection_trigger_payout_tier3 = market_profile_setting.get('mtsp')['selection_trigger_payout_tier3']
		selection_auto_odds_change_percent_tier1 = market_profile_setting.get('mtsp')['selection_auto_odds_change_percent_tier1']
		selection_auto_odds_change_percent_tier2 = market_profile_setting.get('mtsp')['selection_auto_odds_change_percent_tier2']
		selection_auto_odds_change_percent_tier3 = market_profile_setting.get('mtsp')['selection_auto_odds_change_percent_tier3']

		print("Max Payout: {}".format(max_payout))
		print("Bet Amount: {}".format(bet_amount))
		print("\n\r{} Odds: {}".format(participant_type.title(), odds))

		# Raise error if bet_amount is more than the max_payout set
		if bet_amount > max_payout:
			raise serializers.ValidationError({'error_message': 'Bet amount is more than the maximum allowed bet amount.'})

		payout = bet_amount * odds

		# If payout is triggered, get the percentage drop depending on tier
		if payout >= selection_trigger_payout_tier1:
			odds_drop_percentage = selection_auto_odds_change_percent_tier1
		elif payout >= selection_trigger_payout_tier2:
			odds_drop_percentage = selection_auto_odds_change_percent_tier2
		elif payout >= selection_trigger_payout_tier3:
			odds_drop_percentage = selection_auto_odds_change_percent_tier3
		else:
			raise serializers.ValidationError({'error_message': 'Check tiers section.'})

		new_odds = odds - ((odds_drop_percentage * odds) / 100)
		# limit decimal places without rounding
		new_odds = int(new_odds*10**3)/10**3
		print(type(new_odds))
		print("Odds Drop Percentage: {}".format(odds_drop_percentage))
		print("Payout: {}".format(payout))
		print("New Odds: {}".format(new_odds))


	def with_spread_calculations(self, obj, market_profile_setting, data):
		# odds_id = data.get('odds_id')
		odds = data.get('odds')
		bet_amount = data.get('bet_amount')
		participant_type = data.get('participant_type')

		if participant_type == 'home':

			max_payout = market_profile_setting.get('mtsp')['max_payout']
			max_bet_amount = market_profile_setting.get('mtsp')['max_bet_amount']
			single_bet_trigger_point_home = market_profile_setting.get('mtsp')['single_bet_trigger_point_home']
			single_bet_trigger_amount_home = market_profile_setting.get('mtsp')['single_bet_trigger_amount_home']
			accumulative_trigger_amount_point_home = market_profile_setting.get('mtsp')['accumulative_trigger_amount_point_home']
			accumulative_trigger_amount_home = market_profile_setting.get('mtsp')['accumulative_trigger_amount_home']


			# print("MAX PAYOUT: {}".format(max_payout))
			# print("MAX BET AMOUNT: {}".format(max_bet_amount))
			# print("BET AMOUNT: {}".format(bet_amount))

			# 1. if max_bet_amount is grater than max_payout, set max_bet_amount = max_payout
			# E.g maximum bet amount set as $500, maximum payout set as $300, odds now is 0.9. 
			# The maximum bet amount allowed to be placed is only set as $300 as it has hit the maximum payout 
			# (0.9 x $500 = $400 therefore whichever is lower and $300 will be the maximum bet amount)
			if max_bet_amount > max_payout:
				max_bet_amount = max_payout

			if bet_amount > max_bet_amount:
				raise serializers.ValidationError({'error_message': 'Bet amount is more than the maximum allowed bet amount.'})
			else:
				if bet_amount > max_payout:
					raise serializers.ValidationError({'error_message': 'Bet amount is more than the maximum allowed payout.'})
					print("bet is more than the maximum allowed payout")
				else:
					# if single bet is triggered, adjust odds
					if bet_amount >= single_bet_trigger_amount_home:
						single_bet_is_triggered = True

						# check bet amount how many times it triggers single bet mechanism
						trigger_times = int(bet_amount / single_bet_trigger_amount_home)

						point_home = round(single_bet_trigger_point_home / 100 * trigger_times,2)
						new_odds = round(obj.odds['home'] - point_home,2)

						# print("accumulative_trigger_amount_home: {}".format(accumulative_trigger_amount_home))
						# print("single_bet_trigger_amount_home: {}".format(single_bet_trigger_amount_home))
						# print("Old odds: {}".format(obj.odds['home']))

						obj = self.update_odds(obj, new_odds, 'home')

						# check if accumulative is triggered
						obj = self.check_accumulative(obj, bet_amount, accumulative_trigger_amount_home, single_bet_is_triggered, 'home')

						# print("Trigger times: {}".format(trigger_times))
						# print("Point home: {}".format(point_home))
						# print("New odds: {}".format(new_odds))
					else:
						single_bet_is_triggered = False
						# if bet_amount < single_bet_amount_trigger, check accumulative amount
						obj = self.check_accumulative(obj, bet_amount, accumulative_trigger_amount_home, single_bet_is_triggered, 'home')

						print("waley")
					obj.save()

		elif participant_type == 'away':

			max_payout = market_profile_setting.get('mtsp')['max_payout']
			max_bet_amount = market_profile_setting.get('mtsp')['max_bet_amount']
			single_bet_trigger_point_away = market_profile_setting.get('mtsp')['single_bet_trigger_point_away']
			single_bet_trigger_amount_away = market_profile_setting.get('mtsp')['single_bet_trigger_amount_away']
			accumulative_trigger_amount_point_away = market_profile_setting.get('mtsp')['accumulative_trigger_amount_point_away']
			accumulative_trigger_amount_away = market_profile_setting.get('mtsp')['accumulative_trigger_amount_away']


			# print("MAX PAYOUT: {}".format(max_payout))
			# print("MAX BET AMOUNT: {}".format(max_bet_amount))
			# print("BET AMOUNT: {}".format(bet_amount))

			# 1. if max_bet_amount is grater than max_payout, set max_bet_amount = max_payout
			# E.g maximum bet amount set as $500, maximum payout set as $300, odds now is 0.9. 
			# The maximum bet amount allowed to be placed is only set as $300 as it has hit the maximum payout 
			# (0.9 x $500 = $400 therefore whichever is lower and $300 will be the maximum bet amount)
			if max_bet_amount > max_payout:
				max_bet_amount = max_payout

			if bet_amount > max_bet_amount:
				raise serializers.ValidationError({'error_message': 'Bet amount is more than the maximum allowed bet amount.'})
			else:
				if bet_amount > max_payout:
					raise serializers.ValidationError({'error_message': 'Bet amount is more than the maximum allowed payout.'})
					# print("bet is more than the maximum allowed payout")
				else:
					# if single bet is triggered, adjust odds
					if bet_amount >= single_bet_trigger_amount_away:
						single_bet_is_triggered = True

						# check bet amount how many times it triggers single bet mechanism
						trigger_times = int(bet_amount / single_bet_trigger_amount_away)

						point_away = round(single_bet_trigger_point_away / 100 * trigger_times,2)
						new_odds = round(obj.odds['away'] - point_away,2)

						# print("accumulative_trigger_amount_away: {}".format(accumulative_trigger_amount_away))
						# print("single_bet_trigger_amount_away: {}".format(single_bet_trigger_amount_away))
						# print("Old odds: {}".format(odds_id.odds['away']))

						obj = self.update_odds(obj, new_odds, 'away')

						# check if accumulative is triggered
						obj = self.check_accumulative(obj, bet_amount, accumulative_trigger_amount_away, single_bet_is_triggered, 'away')

						# print("Trigger times: {}".format(trigger_times))
						# print("Point home: {}".format(point_away))
						# print("New odds: {}".format(new_odds))
					else:
						single_bet_is_triggered = False
						# if bet_amount < single_bet_amount_trigger, check accumulative amount
						obj = self.check_accumulative(obj, bet_amount, accumulative_trigger_amount_away, single_bet_is_triggered, 'away')

						print("waley")
					obj.save()

	def to_representation(self, obj):
		odds = Odds.objects.get(pk=obj['odds_id'])
		serializers = NewOddsSerializer(odds)
		return serializers.data

class OddsSerializer(serializers.ModelSerializer):
	odds = serializers.JSONField(default={})
	accumulative_home_amount = serializers.DecimalField(required=False, max_digits=5, decimal_places=2)
	accumulative_away_amount = serializers.DecimalField(required=False, max_digits=5, decimal_places=2)
	lock_bets = serializers.BooleanField(default=True)
	game_market_profile = serializers.CharField(required=False)

	class Meta:
		model = Odds
		fields = ( 'id', 
				   'odds', 
				   'event', 
				   'game_market_profile', 
				   'game_market_name', 

				   'bet_type', 
				   'market_type_name', 
				   'market_type_short_name', 
				   'handicap_from', 
				   'handicap_to', 
				   'interval', 
				   
				   'lock_bets', 
				   'total_bets_home',
				   'total_bets_away',
				   'total_bets_draw',
				   'accumulative_home_amount', 
				   'accumulative_away_amount',
				   'handicap',
				   'status',
				   'base_spread'
				 )

	def validate_odds(self, data):
		if isinstance(data, dict):
			validation = Validator(ODDS_SCHEMA)
			validation.validate(data)
			if validation.errors:
				raise serializers.ValidationError(validation.errors)
		else:
			raise serializers.ValidationError("Invalid json format.")

		return data


	def validate(self, data):
		request = self.context['request']
		
		if request.method == 'POST':
			if 'event' in data and 'game_market_profile' in data:
				event = data['event']
				game_market_profile = data['game_market_profile']
				bet_type_selection = [row.bet_selection_type_details.short_name.lower() for row in game_market_profile.market_type.bet_type.bet_selection_type.filter(selected=True)]
				bet_category = game_market_profile.market_type.bet_type.bet_category
				setting_id = event.competition.market_profile.id
				market_profile_setting = game_market_profile.market_type.get_market_profile_setting(setting_id)

				event_odds = Odds.objects.filter(event=event, game_market_profile=game_market_profile)

				validation_error = {}
			
				if(event_odds.count() != 0):
					validation_error.update({"market_type": "Event already has this market_type."})

				if not market_profile_setting:
					validation_error.update({"market_type" : "Invalid market setting profile."})

				if bet_category == 'without_spread' and 'away' not in data.get('odds'):

					for selection in bet_type_selection:
						if selection not in data.get('odds'):
							validation_error.update({"odds" : "Without spread requires '{}' parameter.".format(selection)})

				if validation_error:
					raise serializers.ValidationError(validation_error)

		return data

	def create(self, validated_data):
		setting_id = validated_data['event'].competition.market_profile.id
		bet_type = validated_data['bet_type']

		market_profile = validated_data['event'].competition.market_profile
		spread = bet_type.bet_category
		mtsp_g = validated_data['event'].competition.market_profile.mtsp
	
		mtsp = market_profile.get_market_profile_setting(spread, bet_type.short_name, mtsp_g)
		
		odds = validated_data.get('odds', False)
		base_spread = validated_data.get('base_spread')

		if spread == 'without_spread':
			print(">>>without")
			print(mtsp)
		elif spread == 'with_spread':
			print(">>>with")
			b = float(base_spread) / 100
			h = float(odds['home'])
			a = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)
			validated_data['odds']['away'] = a

		return Odds.objects.create(**validated_data)

	def update(self, instance, validated_data):
		market_profile = instance.event.competition.market_profile
		spread = instance.bet_type.bet_category
		# mtsp_g = instance.event.competition.market_profile.mtsp
	
		# mtsp = market_profile.get_market_profile_setting(spread, instance.bet_type.short_name, mtsp_g)

		odds = validated_data.get('odds', False)
		base_spread = validated_data.get('base_spread', instance.base_spread)
		print(base_spread)

		old_odds = json.dumps(instance.odds)

		if odds:
			home = ['home','odd', 'over', 'yes']
			away = ['away','even', 'under', 'no']
			draw = ['draw']
			
			odds_home_value = ''
			odds_away_value = ''
			odds_home_name = ''
			odds_away_name = ''

			if 0 in odds.values():
				for row in instance.odds:
					instance.odds[row] = 0
				instance.status = 'closed'

			else:
				if spread == 'with_spread':
					b = float(base_spread) / 100

					for row in odds:
						if row in home:
							second_bst = away[home.index(row)]
							h = odds.get(row)
							a = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2) #opposite odds
							instance.odds[second_bst] = a
							instance.odds[row] = h

						if row in away:
							second_bst = home[away.index(row)]
							h = odds.get(row)
							a = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)
							instance.odds[second_bst] = a
							instance.odds[row] = h
				else:
					for row in odds:
						instance.odds[row] = odds.get(row)

		instance.event = validated_data.get('event', instance.event)
		instance.lock_bets = validated_data.get('lock_bets', instance.lock_bets)
		instance.total_bets_home = validated_data.get('total_bets_home', instance.total_bets_home)
		instance.total_bets_away = validated_data.get('total_bets_away', instance.total_bets_away)
		instance.total_bets_draw = validated_data.get('total_bets_draw', instance.total_bets_draw)
		instance.accumulative_home_amount = validated_data.get('accumulative_home_amount', instance.accumulative_home_amount)
		instance.accumulative_away_amount = validated_data.get('accumulative_away_amount', instance.accumulative_away_amount)
		instance.status = validated_data.get('status', instance.status)
		instance.handicap = validated_data.get('handicap', instance.handicap)
		instance.interval = validated_data.get('interval', instance.interval)
		instance.handicap_from = validated_data.get('handicap_from', instance.handicap_from)
		instance.handicap_to = validated_data.get('handicap_to', instance.handicap_to)
		instance.game_market_name = validated_data.get('game_market_name', instance.game_market_name)
		instance.base_spread = validated_data.get('base_spread', instance.base_spread)
		instance.max_bet_weightage = validated_data.get('max_bet_weightage', instance.max_bet_weightage)
		
		audit_data = {
			'event' : instance.event.id,
			'lock_bets' : instance.lock_bets,
			'status' : instance.status,
			'handicap' : instance.handicap
		}

		audit = AuditLogs.esport_audit_logs(instance.id, 'Update', 'Odds', 'Odds', audit_data)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				AuditChanges.data_changes(audit, field_name, old_value, new_value)

		instance.save()
		
		if 0 in instance.odds.values():
			instance.status = 'closed'
			instance.save()

		if json.loads(old_odds) != instance.odds:
			odds_socket = instance.odds_socket

		return instance

	def to_representation(self, obj):
		odds = obj.odds
		sort_odds = collections.OrderedDict(reversed(sorted(odds.items(), key=lambda t: t[0]))) if obj.bet_type.short_name != 'OU' else collections.OrderedDict(sorted(odds.items(), key=lambda t: t[0]))
		
		odds_data =  {
			"id": obj.id,
			"odds" : sort_odds,
			"event_id": obj.event.id,
			"bet_type_id": obj.bet_type.id,
			"handicap_from": obj.handicap_from,
			"handicap_to": obj.handicap_to,
			"event_name": obj.event.name,
			"game_market_name": obj.game_market_name,
			"market_option": obj.market_option,
			"market_option" : obj.market_option,
			"lock_bets": obj.lock_bets,
			# "total_bets_home": obj.total_bets_home,
			# "total_bets_away": obj.total_bets_away,
			# "total_bets_draw": obj.total_bets_draw,
			"accumulative_home_amount": obj.accumulative_home_amount,
			"accumulative_away_amount": obj.accumulative_away_amount,
			'status' : obj.status,
			'handicap' : obj.handicap,
			'bet_selection_won' : obj.bet_selection_won,
			'base_spread' : obj.base_spread,
			'max_bet_weightage' : obj.max_bet_weightage
		}

		return odds_data


class ResultProcessingSerializer(serializers.ModelSerializer):

	class Meta:
		model = ResultProcessing
		fields = ( 'event',  
				   'result',
				   'result_status',
				   'settlement_status'
				 )

	def validate(self, data):
		if not data.get('event'):
			raise serializers.ValidationError({'event': 'This field is required. Please provide event ID.'})

		result = data.get('result')

		result_type_options = ['Scoreline', 'Proposition']

		for row in result:
			if row.get('result_type') not in result_type_options:
				raise serializers.ValidationError({'result_type': 'Invalid result type. (options: Scoreline or Proposition)'})
			if row.get('result_type') == 'Scoreline':
				# Check Scoreline value pattern (ex: 5:1)
				if not re.match(r"[0-9][0-9]{0,2}[:][0-9][0-9]{0,2}$", row.get('value')):
					raise serializers.ValidationError({'value': 'Invalid Scoreline pattern. (ex: 5:1)'})

		return data
	
	def get_result_dict(self, seq, key):
		return dict((d[key], dict(d, index=index)) for (index, d) in enumerate(seq))

	def create(self, data):
		data_event_id = data.get('event').id
		data_result = data.get('result')
		data_result_status = data.get('result_status')
		data_settlement_status = data.get('settlement_status')
		data["event_id"] = data_event_id

		rp = None
		try:
			rp = ResultProcessing.objects.get(event=data_event_id)
		except:
			pass

		if rp:
			game_profile = rp.event.competition.game_profile

			print("UPDATELANG")
			rp_event_id = rp.event.id
			rp_result = rp.result
			rp_result_status = rp.result_status
			rp_settlement_status = rp.settlement_status

			if data_result:
				for row in data_result:
					odds_id = row.get('odds_id')
					market_type_name = row.get('market_type_name')
					game_market_name = row.get('game_market_name')
					result_type = row.get('result_type')
					value = row.get('value')
					winner = ''
								
					odds = Odds.objects.get(pk=odds_id)
					selection = [sel.bet_selection_type_details.name.lower() for sel in odds.bet_type.bet_selection_type.filter(selected=True)]
					allow_handicap = odds.bet_type.allow_handicap
					handicap_value = float(odds.handicap) if odds.handicap is not 'NA' and odds.handicap is not None else False

					if not any(d.get('odds_id', None) == odds_id for d in rp.result):
						rp.result.append({
							"odds_id": odds_id,
							"game_market_name": game_market_name,
							"market_option" : odds.market_option,
							"result_type": result_type,
							"value": value
						})
					else:

						for i, j in enumerate(rp.result):
							if j.get('odds_id') == odds_id:
								rp.result[i]['result_type'] = result_type
								rp.result[i]['game_market_name'] = odds.game_market_name if odds.game_market_name else odds.market_type_name
								rp.result[i]['market_option'] = odds.market_option
								rp.result[i]['value'] = value

					if odds.market_option == 'map' and odds.bet_type.name.lower() == 'winner':
						map_market_name = odds.game_market_name
						# maps, number, map_name = map_market_name.split(" ")

						# map_number = '{} {}'.format(maps, number)
						map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
						map_markets = rp.event.odds_event.filter(market_option='map').exclude(bet_type__name='Winner')
						map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)})
						
						if result_type == 'Scoreline':
							home, away = value.split(':', 1)
							home = float(home)
							away = float(away)

							if home > away:
								winner = selection[0]
							elif home < away:
								winner = selection[1]
							else:
								winner = "draw"

						odds.bet_selection_won = winner
						odds.save()

						for markets in map_markets:
							map_selection = [sel.bet_selection_type_details.name.lower() for sel in markets.bet_type.bet_selection_type.filter(selected=True)]
							map_allow_handicap = markets.bet_type.allow_handicap
							map_handicap_value = float(markets.handicap) if markets.handicap is not 'NA' and markets.handicap is not None else False
							map_winnner = ''
							
							map_res = self.get_result_dict(rp.result, key='odds_id')
							map_result_data = map_res.get(markets.id)
							map_idx = map_result_data.pop('index')

							rp.result[map_idx]['game_market_name'] = markets.game_market_name if markets.game_market_name else markets.market_type_name
							rp.result[map_idx]['market_option'] = markets.market_option

							if ('even' or 'odd') in map_selection:
								if (home+away) % 2 == 0:
									map_winnner = 'even'
								else:
									map_winnner = 'odd'
								markets.bet_selection_won = map_winnner
								markets.save()

							if map_allow_handicap and map_handicap_value:
								if 'over' in map_selection:
									if (home+away) > map_handicap_value:
										map_winnner = map_selection[0]
									elif (home+away) < map_handicap_value:
										map_winnner = map_selection[1]
									markets.bet_selection_won = map_winnner
									markets.save()
								elif 'home' in map_selection:
									if map_handicap_value < 0:
										home = home + (map_handicap_value)
									elif map_handicap_value > 0:
										away = away + (map_handicap_value)

									if home > away:
										map_winnner = map_selection[0]
									elif home < away:
										map_winnner = map_selection[1]
									else:
										map_winnner = "draw"
									markets.bet_selection_won = map_winnner
									markets.save()

					if result_type == 'Scoreline':
						home, away = value.split(':', 1)
						home = float(home)
						away = float(away)

						if allow_handicap and handicap_value:
							if 'over' in selection:
								print("over under flow")
								if (home+away) > handicap_value:
									winner = selection[0]
								elif (home+away) < handicap_value:
									winner = selection[1]

							elif 'home' in selection:
								print("Asian Handicap Flow")
								if handicap_value < 0:
									home = home + (handicap_value)
								elif handicap_value > 0:
									away = away + (handicap_value)

								if home > away:
									winner = selection[0]
								elif home < away:
									winner = selection[1]
								else:
									winner = "draw"
						else:
							if ('even' or 'odd') in selection:
								if (home+away) % 2 == 0:
									winner = 'even'
								else:
									winner = 'odd'
							else:
								if home > away:
									winner = selection[0]
								elif home < away:
									winner = selection[1]
								else:
									winner = "draw"


					elif result_type == 'Proposition':
						winner = value
	
					row.bet_selection_won = winner
					row.save()


			# Check if all market has values. If all markets has result, then settlement_status can be changed to process
			can_settle = True
			for row in rp_result:
				if not row.get('value'):
					can_settle = False
					break

			if data_settlement_status == 'Processed' and can_settle == False:
				raise serializers.ValidationError({'error_message': 'Cannot process settlement_status. Some markets does not have result yet.'})
			
			odds = rp.event.odds_event.all()

			for row in odds:
				row.odd_bets.filter(status='settled').update(status='confirmed')

			rp.result_status = 'Resulted'
			rp.settlement_status = 'Opened'
			rp.save()
		else:
			print("CREATELANG")
			try:
				event = data.get('event')
				odds = Odds.objects.filter(event=event.id)
				can_settle = True
				
				for row in odds:
					odds_id = row.id
					status = row.status
					market_type_name = row.market_type_name
					game_market_name = row.game_market_name
					allow_handicap = row.bet_type.allow_handicap
					handicap_value = float(row.handicap) if row.handicap is not 'NA' and row.handicap is not None else False

					result_type = 'Scoreline' if row.bet_type.result_type == 'S' else 'Proposition'

					if not any(d.get('odds_id', None) == odds_id for d in data.get('result')):
						result_type = 'Scoreline' if row.bet_type.result_type == 'S' else 'Proposition'
						data.get('result').append({
							"odds_id": odds_id,
							"game_market_name": game_market_name,
							"market_option" : row.market_option,
							"result_type": result_type,
							"value": ""
						})
						can_settle = False
					else:
						for i, j in enumerate(data_result):
							if j.get('odds_id') == odds_id:
								value = j.get('value')
								selection = j.get('selection')
								winner = ''
								
								selection = [sel.bet_selection_type_details.name.lower() for sel in row.bet_type.bet_selection_type.filter(selected=True)]

								if row.market_option == 'match' or (row.market_option == 'round' and j.get('result_type') == 'Proposition'):
									if j.get('result_type') == 'S' or j.get('result_type') == 'Scoreline':
										result_type = 'Scoreline'
										home, away = value.split(':', 1)
										home = float(home)
										away = float(away)

										if allow_handicap and handicap_value:
											if 'over' in selection:
												print("over under flow")
												if (home+away) > handicap_value:
													winner = selection[0]
												elif (home+away) < handicap_value:
													winner = selection[1]

											elif 'home' in selection:
												print("Asian Handicap Flow")
												if handicap_value < 0:
													home = home + (handicap_value)
												elif handicap_value > 0:
													away = away + (handicap_value)

												if home > away:
													winner = selection[0]
												elif home < away:
													winner = selection[1]
												else:
													winner = "draw"
										else:
											if ('even' or 'odd') in selection:
												if (home+away) % 2 == 0:
													winner = 'even'
												else:
													winner = 'odd'
											else:
												if home > away:
													winner = selection[0]
												elif home < away:
													winner = selection[1]
												else:
													winner = "draw"

									elif j.get('result_type') == 'P' or j.get('result_type') == 'Proposition':
										result_type = 'Proposition'
										winner = value

								if row.market_option == 'map' and row.bet_type.name.lower() == 'winner':
									selection = [sel.bet_selection_type_details.name.lower() for sel in row.bet_type.bet_selection_type.filter(selected=True)]
									map_market_name = row.game_market_name
									# maps, number, map_name = map_market_name.split(" ")

									# map_number = '{} {}'.format(maps, number)
									map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
									map_markets = event.odds_event.filter(market_option='map').exclude(bet_type__name='Winner')
									map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)})

									if j.get('result_type') == 'Scoreline':
										home, away = value.split(':', 1)
										home = float(home)
										away = float(away)

										if home > away:
											winner = selection[0]
										elif home < away:
											winner = selection[1]
										else:
											winner = "draw"

										row.bet_selection_won = winner
										row.save()
										
										for markets in map_markets:
											map_selection = [sel.bet_selection_type_details.name.lower() for sel in markets.bet_type.bet_selection_type.filter(selected=True)]
											map_allow_handicap = markets.bet_type.allow_handicap
											map_handicap_value = float(markets.handicap) if markets.handicap is not 'NA' and markets.handicap is not None else False
											map_winnner = ''

											if ('even' or 'odd') in map_selection:
												if (home+away) % 2 == 0:
													map_winnner = 'even'
												else:
													map_winnner = 'odd'
												markets.bet_selection_won = map_winnner
												markets.save()

											if map_allow_handicap and map_handicap_value:
												print("over under flow")
												if 'over' in map_selection:
													if (home+away) > map_handicap_value:
														map_winnner = map_selection[0]
													elif (home+away) < map_handicap_value:
														map_winnner = map_selection[1]
													markets.bet_selection_won = map_winnner
													markets.save()
												elif 'home' in map_selection:
													print("Asian Handicap Flow")
													if map_handicap_value < 0:
														home = home + (map_handicap_value)
													elif map_handicap_value > 0:
														away = away + (map_handicap_value)

													if home > away:
														map_winnner = map_selection[0]
													elif home < away:
														map_winnner = map_selection[1]
													else:
														map_winnner = "draw"
												markets.bet_selection_won = map_winnner
												markets.save()
											
								row.bet_selection_won = winner
								row.save()

								data_result[i]['game_market_name'] = game_market_name
								data_result[i]['market_option'] = row.market_option
								data_result[i]['value'] = value
				
				for i, j in enumerate(data.get('result')):
					if j.get('result_type') == 'Proposition':
						data.get('result')[i].update({"selection" : [row.bet_selection_type_details.name.lower() for row in row.bet_type.bet_selection_type.filter(selected=True)]})

				for row in data.get('result'):
					if not row.get('value'):
						can_settle = False
						break

				if data_settlement_status == 'Processed' and can_settle == False:
					raise serializers.ValidationError({'error_message': 'Cannot process settlement_status. Some markets does not have result yet.'})

				data['result_status'] = 'Resulted'
				rp = ResultProcessing.objects.create(**data)
			except ValueError:
				raise serializers.ValidationError({'error_message': 'No event found.', 'result' : row})

		return rp


	def to_representation(self, obj):
		return {
			# "id": obj.id,
			"event_id": obj.event.id,
			"event_name": obj.event.name,
			"event_date": obj.event.event_date,
			"game_type_name": obj.event.competition.game_type.name,
			"competition_name": obj.event.competition.name,
			"result": obj.result,
			"result_status": 'Not Resulted' if obj.result_status == 'NR' else 'Resulted',
			"settlement_status": obj.settlement_status,
			"num_maps" : obj.event.competition.game_profile.num_maps
		}


class ResultProcessingV2Serializer(serializers.ModelSerializer):

	class Meta:
		model = ResultProcessing
		fields = ( 'event',  
				   'result',
				   'result_status',
				   'settlement_status'
				 )

	def validate(self, data):
		if not data.get('event'):
			raise serializers.ValidationError({'event': 'This field is required. Please provide event ID.'})

		result = data.get('result')

		result_type_options = ['Scoreline', 'Proposition']

		for row in result:
			if row.get('result_type') not in result_type_options:
				raise serializers.ValidationError({'result_type': 'Invalid result type. (options: Scoreline or Proposition)'})
			if row.get('result_type') == 'Scoreline':
				# Check Scoreline value pattern (ex: 5:1)
				if not re.match(r"[0-9][0-9]{0,2}[:][0-9][0-9]{0,2}$", row.get('value')):
					raise serializers.ValidationError({'value': 'Invalid Scoreline pattern. (ex: 5:1)'})

		return data
	
	def get_result_dict(self, seq, key):
		return dict((d[key], dict(d, index=index)) for (index, d) in enumerate(seq))

	def create(self, data):
		data_event_id = data.get('event').id
		data_result = data.get('result')
		data_result_status = data.get('result_status')
		data_settlement_status = data.get('settlement_status')
		data["event_id"] = data_event_id

		rp = None
		try:
			rp = ResultProcessing.objects.get(event=data_event_id)
			print("UPDATELANG")
			game_profile = rp.event.competition.game_profile
			rp_event_id = rp.event.id
			rp_result = rp.result
			rp_result_status = rp.result_status
			rp_settlement_status = rp.settlement_status

			event_odds = data.get('event').odds_event.filter(status='resulting')

			if data_result:
				for row in event_odds:
					odds_search = next((item for item in rp_result if item["odds_id"] == row.id), False)
					odds_result_search = next((item for item in data_result if item["odds_id"] == row.id), False)
					if not odds_search and odds_result_search:
						rp_result.append({
							"odds_id": row.id,
							"game_market_name": row.game_market_name,
							"market_option" : row.market_option,
							"result_type": odds_result_search['result_type'],
							"value": odds_result_search['value']
						})
					elif odds_search and odds_result_search:
						odd_res = self.get_result_dict(rp_result, key='odds_id')
						odd_res_data = odd_res.get(row.id)
						odd_idx = odd_res_data.pop('index')
						
						rp.result[odd_idx].update({
							'result_type' : odds_result_search['result_type'],
							'value' : odds_result_search['value']
						})
					
					odds_result_search = next((item for item in data_result if item["odds_id"] == row.id), False)
					
					if odds_result_search:
						odds_id = odds_result_search.get('odds_id')
						market_type_name = odds_result_search.get('market_type_name')
						game_market_name = odds_result_search.get('game_market_name')
						result_type = odds_result_search.get('result_type')
						value = odds_result_search.get('value')
						winner = ''

						selection = [sel.bet_selection_type_details.name.lower() for sel in row.bet_type.bet_selection_type.filter(selected=True)]
						allow_handicap = row.bet_type.allow_handicap
						handicap_value = float(row.handicap) if row.handicap is not 'NA' and row.handicap is not None else False

						if row.market_option == 'map' and row.bet_type.name.lower() == 'winner':
							if result_type == 'Scoreline':
								home, away = value.split(':', 1)
								home = float(home)
								away = float(away)

								if ('even' or 'odd') in selection:
									if (home+away) % 2 == 0:
										winner = 'even'
									else:
										winner = 'odd'
								else:
									if home > away:
										winner = selection[0]
									elif home < away:
										winner = selection[1]
									else:
										winner = "draw"

							row.bet_selection_won = winner
							row.save()

							map_market_name = row.game_market_name
							map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
							map_markets = event_odds.filter(market_option='map').exclude(bet_type__name='Winner')
							map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)})

							for markets in map_markets:
								map_selection = [sel.bet_selection_type_details.name.lower() for sel in markets.bet_type.bet_selection_type.filter(selected=True)]
								map_allow_handicap = markets.bet_type.allow_handicap
								map_handicap_value = float(markets.handicap) if markets.handicap is not 'NA' and markets.handicap is not None else False
								map_winnner = ''
								
								if ('even' or 'odd') in map_selection:
									if (home+away) % 2 == 0:
										map_winnner = 'even'
									else:
										map_winnner = 'odd'
									markets.bet_selection_won = map_winnner
									markets.save()

								if map_allow_handicap and map_handicap_value:
									if 'over' in map_selection:
										if (home+away) > map_handicap_value:
											map_winnner = map_selection[0]
										elif (home+away) < map_handicap_value:
											map_winnner = map_selection[1]
										markets.bet_selection_won = map_winnner
										markets.save()

									elif 'home' in map_selection:
										home = home + (map_handicap_value) if map_handicap_value < 0 else home + abs(map_handicap_value)
										away = away + (abs(map_handicap_value)) if map_handicap_value < 0 else away + (-map_handicap_value)

										if home > away:
											map_winnner = map_selection[0]
										elif home < away:
											map_winnner = map_selection[1]
										else:
											map_winnner = "draw"
										markets.bet_selection_won = map_winnner
										markets.save()

						if result_type == 'Scoreline':
							home, away = value.split(':', 1)
							home = float(home)
							away = float(away)

							if allow_handicap and handicap_value:
								if 'over' in selection:
									print("over under flow")
									if (home+away) > handicap_value:
										winner = selection[0]
									elif (home+away) < handicap_value:
										winner = selection[1]

								elif 'home' in selection:
									home = home + (handicap_value) if handicap_value < 0 else home + abs(handicap_value)
									away = away + (abs(handicap_value)) if handicap_value < 0 else away + (-handicap_value)
									
									if home > away:
										winner = selection[0]
									elif home < away:
										winner = selection[1]
									else:
										winner = "draw"
							else:
								if ('even' or 'odd') in selection:
									if (home+away) % 2 == 0:
										winner = 'even'
									else:
										winner = 'odd'
								else:
									if home > away:
										winner = selection[0]
									elif home < away:
										winner = selection[1]
									else:
										winner = "draw"

						elif result_type == 'Proposition':
							winner = value

						row.bet_selection_won = winner
						row.save()

			# Check if all market has values. If all markets has result, then settlement_status can be changed to process
			for row in data.get('result'):
				if not row.get('value'):
					can_settle = False
					break

			if data_settlement_status == 'Processed' and can_settle == False:
				raise serializers.ValidationError({'error_message': 'Cannot process settlement_status. Some markets does not have result yet.'})

			rp.result_status = 'Resulted'
			rp.settlement_status = 'Opened'
			rp.save()

		except ObjectDoesNotExist:
			print("CREATELANG")
			try:
				event = data.get('event')
				odds = Odds.objects.filter(event=event.id, status='resulting')
				can_settle = True
				
				for row in odds:
					odds_id = row.id
					status = row.status
					market_type_name = row.market_type_name
					game_market_name = row.game_market_name
					allow_handicap = row.bet_type.allow_handicap
					handicap_value = float(row.handicap) if row.handicap is not 'NA' and row.handicap is not None else False

					result_type = 'Scoreline' if row.bet_type.result_type == 'S' else 'Proposition'

					if not any(d.get('odds_id', None) == odds_id for d in data.get('result')):
						result_type = 'Scoreline' if row.bet_type.result_type == 'S' else 'Proposition'
						data.get('result').append({
							"odds_id": odds_id,
							"game_market_name": game_market_name,
							"market_option" : row.market_option,
							"result_type": result_type,
							"value": ""
						})
						can_settle = False
					else:
						for i, j in enumerate(data_result):
							if j.get('odds_id') == odds_id:
								value = j.get('value')
								selection = j.get('selection')
								winner = ''
								
								selection = [sel.bet_selection_type_details.name.lower() for sel in row.bet_type.bet_selection_type.filter(selected=True)]

								if row.market_option == 'match' or (row.market_option == 'round' and j.get('result_type') == 'Proposition'):
									if j.get('result_type') == 'S' or j.get('result_type') == 'Scoreline':
										result_type = 'Scoreline'
										home, away = value.split(':', 1)
										home = float(home)
										away = float(away)

										if allow_handicap and handicap_value:
											if 'over' in selection:
												print("over under flow")
												if (home+away) > handicap_value:
													winner = selection[0]
												elif (home+away) < handicap_value:
													winner = selection[1]

											elif 'home' in selection:
												print("Asian Handicap Flow")
												home = home + (handicap_value) if handicap_value < 0 else home + abs(handicap_value)
												away = away + (abs(handicap_value)) if handicap_value < 0 else away + (-handicap_value)

												if home > away:
													winner = selection[0]
												elif home < away:
													winner = selection[1]
												else:
													winner = "draw"
										else:
											if ('even' or 'odd') in selection:
												if (home+away) % 2 == 0:
													winner = 'even'
												else:
													winner = 'odd'
											else:
												if home > away:
													winner = selection[0]
												elif home < away:
													winner = selection[1]
												else:
													winner = "draw"
									elif j.get('result_type') == 'P' or j.get('result_type') == 'Proposition':
										result_type = 'Proposition'
										winner = value

								if row.market_option == 'map' and row.bet_type.name.lower() == 'winner':
									selection = [sel.bet_selection_type_details.name.lower() for sel in row.bet_type.bet_selection_type.filter(selected=True)]
									map_market_name = row.game_market_name
									# maps, number, map_name = map_market_name.split(" ")

									# map_number = '{} {}'.format(maps, number)
									map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
									map_markets = event.odds_event.filter(market_option='map').exclude(bet_type__name='Winner')
									map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)})

									if j.get('result_type') == 'Scoreline':
										home, away = value.split(':', 1)
										home = float(home)
										away = float(away)

										if home > away:
											winner = selection[0]
										elif home < away:
											winner = selection[1]
										else:
											winner = "draw"

										row.bet_selection_won = winner
										row.save()
										
										for markets in map_markets:
											map_selection = [sel.bet_selection_type_details.name.lower() for sel in markets.bet_type.bet_selection_type.filter(selected=True)]
											map_allow_handicap = markets.bet_type.allow_handicap
											map_handicap_value = float(markets.handicap) if markets.handicap is not 'NA' and markets.handicap is not None else False
											map_winnner = ''

											if ('even' or 'odd') in map_selection:
												if (home+away) % 2 == 0:
													map_winnner = 'even'
												else:
													map_winnner = 'odd'
												markets.bet_selection_won = map_winnner
												markets.save()

											if map_allow_handicap and map_handicap_value:
												print("over under flow")
												if 'over' in map_selection:
													if (home+away) > map_handicap_value:
														map_winnner = map_selection[0]
													elif (home+away) < map_handicap_value:
														map_winnner = map_selection[1]
													markets.bet_selection_won = map_winnner
													markets.save()
												elif 'home' in map_selection:
													print("Asian Handicap Flow")
													home = home + (map_handicap_value) if map_handicap_value < 0 else home + abs(map_handicap_value)
													away = away + (abs(map_handicap_value)) if map_handicap_value < 0 else away + (-map_handicap_value)
										
													if home > away:
														map_winnner = map_selection[0]
													elif home < away:
														map_winnner = map_selection[1]
													else:
														map_winnner = "draw"
												markets.bet_selection_won = map_winnner
												markets.save()
											
								row.bet_selection_won = winner
								row.save()

								data_result[i]['game_market_name'] = game_market_name
								data_result[i]['market_option'] = row.market_option
								data_result[i]['value'] = value
				
				for i, j in enumerate(data.get('result')):
					if j.get('result_type') == 'Proposition':
						data.get('result')[i].update({"selection" : [row.bet_selection_type_details.name.lower() for row in row.bet_type.bet_selection_type.filter(selected=True)]})

				for row in data.get('result'):
					if not row.get('value'):
						can_settle = False
						break

				if data_settlement_status == 'Processed' and can_settle == False:
					raise serializers.ValidationError({'error_message': 'Cannot process settlement_status. Some markets does not have result yet.'})

				data['result_status'] = 'Resulted'
				rp = ResultProcessing.objects.create(**data)
			except ValueError:
				raise serializers.ValidationError({'error_message': 'No event found.', 'result' : row})

		return rp


	def to_representation(self, obj):
		return {
			# "id": obj.id,
			"event_id": obj.event.id,
			"event_name": obj.event.name,
			"event_date": obj.event.event_date,
			"game_type_name": obj.event.competition.game_type.name,
			"competition_name": obj.event.competition.name,
			"result": obj.result,
			"result_status": 'Not Resulted' if obj.result_status == 'NR' else 'Resulted',
			"settlement_status": obj.settlement_status,
			"num_maps" : obj.event.competition.game_profile.num_maps
		}

class ListResultProcessingSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id', 'event_date', 'name', 'status')

	def to_representation(self, obj):

		game_profile = obj.competition.game_profile
		result_process_id = None

		try:
			result_processing = ResultProcessing.objects.get(event=obj.id)
			results = result_processing.result
			result_status = 'Not Resulted' if result_processing.result_status == 'NR' else 'Resulted'
			settlement_status = result_processing.settlement_status
			
			result_process_id = result_processing.id

			result_json = []

			for row in results:
				odds = obj.odds_event.filter(id=row['odds_id']).first()

				row.update({
					'game_market_name' : odds.game_market_name if odds.game_market_name is not None else odds.market_type_name,
					'selection' : [od.bet_selection_type_details.name.lower() for od in odds.bet_type.bet_selection_type.filter(selected=True)],
					'selection_won' : odds.bet_selection_won if odds.bet_selection_won else None,
					'bet_short_name' : odds.bet_type.short_name.upper(),
					'value' : row['value']
				})
				
				result_json.append(row)

		except:
			result_json = []
			for row in obj.odds_event.filter(status='resulting'):
				odds_id = row.id
				market_type_name = row.market_type_name
				game_market_name = row.game_market_name  if row.game_market_name is not None else market_type_name
				game_market_name = row.market_type_name if game_market_name is None else game_market_name
				if game_market_name is None:
					game_market_name = ""
				
				result_type = 'Scoreline' if row.bet_type.result_type == 'S' else 'proposition'

				if row.market_option =='match' or (row.market_option =='map' and row.bet_type.name.lower() == 'winner') or (row.market_option =='round' and result_type.lower() == 'proposition'):
					x = {
						"odds_id": odds_id,
						"game_market_name": game_market_name,
						"market_option" : row.market_option,
						"result_type": result_type,
						"selection_won" : row.bet_selection_won if row.bet_selection_won != "" else None,
						"bet_short_name" : row.bet_type.short_name.upper(),
						"value": None
					}
				
					if result_type.lower() == 'proposition':
						x.update({"selection" : [row.bet_selection_type_details.name.lower() for row in row.bet_type.bet_selection_type.filter(selected=True)]})
				
					result_json.append(x)

			result_json = result_json
			result_status = "Not Resulted"
			settlement_status = "Opened"
		
		return {
			"event_id": obj.id,
			"result_process_id" : result_process_id,
			"event_name": obj.name,
			"event_date": obj.event_date,
			"game_type_name": obj.competition.game_type.name,
			"competition_name": obj.competition.name,
			"result_status": result_status,
			"settlement_status": settlement_status,
			"num_maps" : game_profile.num_maps,
			"result": result_json,
		}