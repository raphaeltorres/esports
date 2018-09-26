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
from cass.models import CassAuditLogs, CassAuditChanges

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

		request = self.context['request']
		audit = CassAuditLogs.esport_audit_logs(competition.name, 'Create', 'Competition', 'Competition', validated_data, request.user.username)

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
		validated_data['start_date'] = instance.start_date.strftime('%Y-%m-%d %H:%M:%S') if validated_data.get('start_date', False) else None
		validated_data['end_date'] = instance.end_date.strftime('%Y-%m-%d %H:%M:%S') if validated_data.get('end_date', False) else None
		validated_data['competition_logo'] = None

		request = self.context['request']
		audit = CassAuditLogs.esport_audit_logs(instance.name, 'Update', 'Competition', 'Competition', validated_data, request.user.username)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				CassAuditChanges.data_changes(audit.id, field_name, old_value, new_value)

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

		request = self.context['request']
		audit = CassAuditLogs.esport_audit_logs(event.name, 'Create', 'Event', 'Event', validated_data, request.user.username)
		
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

		# request = self.context['request']
		# audit = CassAuditLogs.esport_audit_logs(instance.name, 'Update', 'Event', 'Event', validated_data, request.user.username)

		# if instance.changes():
		# 	changes = instance.changes()
		# 	for row in changes:
		# 		field_name = row
		# 		old_value = changes[row][0]
		# 		new_value = changes[row][1]
		# 		CassAuditChanges.data_changes(audit.id, field_name, old_value, new_value)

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
			odds_len = len(self.instance.odds.keys()) - 1
			odds = self.instance.odds
			
			if odds_len != len(data.keys()):
				if sum(odds.values()) <= 0:
					raise serializers.ValidationError("Provide {} selection type for this odds.".format(odds_len))
			validation = Validator(ODDS_SCHEMA)
			validation.validate(data)
			if validation.errors:
				raise serializers.ValidationError(validation.errors)
		else:
			raise serializers.ValidationError("Invalid json format.")

		return data

	def validate_status(self, data):
		if data == 'open':
			result_process = self.instance.event.resultprocessing_event.all().first()
			if result_process and result_process.settlement_status == 'Processed':
				raise serializers.ValidationError("Cannot reopen market event has been processed.")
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

		old_odds = json.dumps(instance.odds)

		if odds:
			home = ['home','odd', 'over', 'yes']
			away = ['away','even', 'under', 'no']
			draw = ['draw']
			
			odds_home_value = ''
			odds_away_value = ''
			odds_home_name = ''
			odds_away_name = ''

			if spread == 'with_spread':
				b = float(base_spread) / 100
				print(odds)

				if 'draw' in odds:

					if 'draw' in odds and len(odds) == 1:
						min_key = min(instance.odds, key=instance.odds.get)
						odds.update({min_key:instance.odds.get(min_key)})
						print("DRAW LANG!!!!!!!!!!!!!!!!!!!{}:{}".format(min_key, instance.odds.get(min_key)))
					
					print(odds)
					odds_draw = 0
					total_spread = 0
					for row in odds:
						odds_val = odds.get(row)
						print("ODDS_VAL: {}".format(odds_val))

						if row in home:
							second_bst = away[home.index(row)]

						if row in away:
							second_bst = home[away.index(row)]

						# if row == 'draw' and len(odds) == 1:
						# 	min_key = min(instance.odds, key=instance.odds.get)
						# 	if min_key in home:
						# 		second_bst = 'away'
						# 	if min_key in away:
						# 		second_bst = 'home'
						# 	# second_bst = min_key
						# 	instance.odds[min_key] = odds.get(min_key)
						# 	print("MIN KEY: {}".format(min_key))
						# else:
						# 	print("ROW: {}".format(row))

						instance.odds[row] = odds.get(row)
						odds_draw += odds[row]

						# Check if odds is a negative value
						if odds_val < 0:
							selection_spread = round((-1)-(odds_val),2)
						else:
							selection_spread = round(1-odds_val,2)

						print("{} spread of {}".format(odds_val,selection_spread))
						
						total_spread += selection_spread

					if total_spread == 0:
						a = round(1-b,2)
					elif total_spread > b:
						a = round(total_spread - b, 2) - 1
					else:
						a = 1-(b-round(2-(odds_draw),2))

					print("total_spread: {}".format(total_spread))
					print("second_bst: {}".format(second_bst))
					print("spread: {}".format(b))

					instance.odds['draw'] = odds.get('draw')
					instance.odds[second_bst] = a


				else:
					for row in odds:
						if row in home:
							second_bst = away[home.index(row)] # Opposite bet selection type

						if row in away:
							second_bst = home[away.index(row)] # Opposite bet selection type

						# If odds is set to 0, set other selection to 0
						if float(odds.get(row)) == 0:
							instance.odds[second_bst] = float(odds.get(row))
							instance.odds[row] = float(odds.get(row))
						else:
							h = odds.get(row)
							a = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)
							instance.odds[second_bst] = a
							instance.odds[row] = h


			else:
				for row in odds:
					instance.odds[row] = odds.get(row)
		print(">>>>>>>>{}".format(instance.odds.values()))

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

		request = self.context['request']
		audit = CassAuditLogs.esport_audit_logs(instance.id, 'Update', 'Odds', 'Odds', validated_data, request.user.username)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				CassAuditChanges.data_changes(audit.id, field_name, str(old_value), str(new_value))

		instance.save()
		
		if 0 in instance.odds.values() or sum(1 for row in instance.odds.values() if row < 0) == 2:
			instance.status = 'closed'
			instance.save()

		if json.loads(old_odds) != instance.odds:
			json_data = json.loads(old_odds)
			CassAuditChanges.data_changes(audit.id, 'odds', json.dumps(json_data), json.dumps(instance.odds))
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
			'max_bet_weightage' : obj.max_bet_weightage,
			'in_play_trigger' : obj.in_play_trigger
		}

		return odds_data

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


	def update(self, instance, data):
		data_event_id = data.get('event').id
		data_result = data.get('result')
		data_result_status = data.get('result_status')
		data_settlement_status = data.get('settlement_status')
		data["event_id"] = data_event_id

		rp = ResultProcessing.objects.get(event=data_event_id)
		print("UPDATELANG")
		game_profile = rp.event.competition.game_profile
		rp_event_id = rp.event.id
		rp_result = rp.result
		rp_result_status = rp.result_status
		rp_settlement_status = rp.settlement_status

		rp.event.odds_event.all().update(bet_selection_won=None)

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
					
					odd_res = self.get_result_dict(rp_result, key='odds_id')
					odd_res_data = odd_res.get(row.id)
					odd_idx = odd_res_data.pop('index')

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
						map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)}).exclude(bet_result_type='P')

						for markets in map_markets:
							home_score = home
							away_score = away

							market_search = next((item for item in rp_result if item["odds_id"] == markets.id), False)

							if market_search:

								market_res = self.get_result_dict(rp_result, key='odds_id')
								market_res_data = odd_res.get(markets.id)
								market_idx = market_res_data.pop('index')

								rp.result[market_idx].update({
									'result_type' : result_type,
									'value' : value
								})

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
									if map_handicap_value < 0:
										home_score = home_score + (map_handicap_value)
									elif map_handicap_value > 0:
										away_score = away_score + (map_handicap_value)

									if home_score > away_score:
										map_winnner = map_selection[0]
									elif home_score < away_score:
										map_winnner = map_selection[1]
									elif home_score == away_score:
										map_winnner = "draw"
									# print('(home: {}, away: {})[{}]'.format(home_score, away_score, map_handicap_value))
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
								home_score = home
								away_score = away
								
								if handicap_value < 0:
									home_score = home_score + (handicap_value)
								elif handicap_value > 0:
									away_score = away_score + (-handicap_value)
								
								#home = home + (handicap_value) if handicap_value < 0 else home + abs(handicap_value)
								#away = away + (abs(handicap_value)) if handicap_value < 0 else away + (-handicap_value)
								
								if home_score > away_score:
									winner = selection[0]
								elif home_score < away_score:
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

		return rp

	def update(self, instance, data):
		data_event_id = data.get('event').id
		data_result = data.get('result')
		data_result_status = data.get('result_status')
		data_settlement_status = data.get('settlement_status')
		data["event_id"] = data_event_id
		
		game_profile = instance.event.competition.game_profile
		event_id = instance.event.id
		rp_result = instance.result
		result_status = instance.result_status
		settlement_status = instance.settlement_status

		instance.event.odds_event.all().update(bet_selection_won=None)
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
						
					odd_res = self.get_result_dict(rp_result, key='odds_id')
					odd_res_data = odd_res.get(row.id)
					odd_idx = odd_res_data.pop('index')

				elif odds_search and odds_result_search:
					odd_res = self.get_result_dict(rp_result, key='odds_id')
					odd_res_data = odd_res.get(row.id)
					odd_idx = odd_res_data.pop('index')
						
					instance.result[odd_idx].update({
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

						if result_type.lower() == 'proposition':
							winner = value
							row.bet_selection_won = winner
							row.save()

						if row.market_option in ['match', 'round']:
							if result_type.lower() == 'scoreline' and (value != "" and value is not None):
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
										home_score = home
										away_score = away
										
										if handicap_value < 0:
											home_score = home_score + (handicap_value)
										elif handicap_value > 0:
											away_score = away_score + (-handicap_value)
																				
										if home_score > away_score:
											winner = selection[0]
										elif home_score < away_score:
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
						row.bet_selection_won = winner
						row.save()

						if row.market_option == 'map' and row.bet_type.name.lower() == 'winner' and  (value != "" and value is not None):
							if result_type.lower() == 'scoreline':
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
							map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)}).exclude(bet_result_type='P')

							for markets in map_markets:
								home_score = home
								away_score = away

								market_search = next((item for item in rp_result if item["odds_id"] == markets.id), False)

								if market_search:

									market_res = self.get_result_dict(rp_result, key='odds_id')
									market_res_data = odd_res.get(markets.id)
									market_idx = market_res_data.pop('index')

									instance.result[market_idx].update({
										'result_type' : result_type,
										'value' : value
									})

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
											if map_handicap_value < 0:
												home_score = home_score + (map_handicap_value)
											elif map_handicap_value > 0:
												away_score = away_score + (map_handicap_value)

											if home_score > away_score:
												map_winnner = map_selection[0]
											elif home_score < away_score:
												map_winnner = map_selection[1]
											elif home_score == away_score:
												map_winnner = "draw"
											# print('(home: {}, away: {})[{}]'.format(home_score, away_score, map_handicap_value))
											markets.bet_selection_won = map_winnner
											markets.save()

		# Check if all market has values. If all markets has result, then settlement_status can be changed to process
		for row in data.get('result'):
			if not row.get('value'):
				can_settle = False
				break

		if data_settlement_status == 'Processed' and can_settle == False:
			raise serializers.ValidationError({'error_message': 'Cannot process settlement_status. Some markets does not have result yet.'})

		instance.result_status = 'Resulted'
		instance.settlement_status = 'Opened'
		instance.save()

		return instance

	def create(self, data):
		event = data.get('event')

		try:
			result_processing = ResultProcessing.objects.get(event=event)
		except ObjectDoesNotExist:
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
					data.get('result').append({
							"odds_id": odds_id,
							"game_market_name": game_market_name,
							"market_option" : row.market_option,
							"result_type": result_type,
							"value": ""
						})
					
			can_settle = False
			data['result_status'] = 'Resulted'
			result_processing = ResultProcessing.objects.create(**data)

		return self.update(result_processing, data)

	def create1(self, data):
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

			rp.event.odds_event.all().update(bet_selection_won=None)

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
						
						odd_res = self.get_result_dict(rp_result, key='odds_id')
						odd_res_data = odd_res.get(row.id)
						odd_idx = odd_res_data.pop('index')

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
							map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)}).exclude(bet_result_type='P')

							for markets in map_markets:
								home_score = home
								away_score = away

								market_search = next((item for item in rp_result if item["odds_id"] == markets.id), False)

								if market_search:

									market_res = self.get_result_dict(rp_result, key='odds_id')
									market_res_data = odd_res.get(markets.id)
									market_idx = market_res_data.pop('index')

									rp.result[market_idx].update({
										'result_type' : result_type,
										'value' : value
									})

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
										if map_handicap_value < 0:
											home_score = home_score + (map_handicap_value)
										elif map_handicap_value > 0:
											away_score = away_score + (map_handicap_value)

										if home_score > away_score:
											map_winnner = map_selection[0]
										elif home_score < away_score:
											map_winnner = map_selection[1]
										elif home_score == away_score:
											map_winnner = "draw"
										# print('(home: {}, away: {})[{}]'.format(home_score, away_score, map_handicap_value))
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
									home_score = home
									away_score = away
									
									if handicap_value < 0:
										home_score = home_score + (handicap_value)
									elif handicap_value > 0:
										away_score = away_score + (-handicap_value)
									
									#home = home + (handicap_value) if handicap_value < 0 else home + abs(handicap_value)
									#away = away + (abs(handicap_value)) if handicap_value < 0 else away + (-handicap_value)
									
									if home_score > away_score:
										winner = selection[0]
									elif home_score < away_score:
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

						data.get('result').append({
							"odds_id": odds_id,
							"game_market_name": game_market_name,
							"market_option" : row.market_option,
							"result_type": result_type,
							"value": ""
						})
						can_settle = False

				data['result_status'] = 'Resulted'
				rp = ResultProcessing.objects.create(**data)

				game_profile = rp.event.competition.game_profile
				rp_event_id = rp.event.id
				rp_result = rp.result
				rp_result_status = rp.result_status
				rp_settlement_status = rp.settlement_status

				rp.event.odds_event.all().update(bet_selection_won=None)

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
							
							odd_res = self.get_result_dict(rp_result, key='odds_id')
							odd_res_data = odd_res.get(row.id)
							odd_idx = odd_res_data.pop('index')

						elif odds_search and odds_result_search:
							odd_res = self.get_result_dict(rp_result, key='odds_id')
							odd_res_data = odd_res.get(row.id)
							odd_idx = odd_res_data.pop('index')
							
							rp.result[odd_idx].update({
								"odds_id": row.id,
								"game_market_name": row.game_market_name,
								"market_option" : row.market_option,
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
								map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)}).exclude(bet_result_type='P')

								for markets in map_markets:
									home_score = home
									away_score = away

									market_search = next((item for item in rp_result if item["odds_id"] == markets.id), False)

									if market_search:

										market_res = self.get_result_dict(rp_result, key='odds_id')
										market_res_data = odd_res.get(markets.id)
										market_idx = market_res_data.pop('index')

										rp.result[market_idx].update({
											"odds_id": markets.id,
											"game_market_name": markets.game_market_name,
											"market_option" : markets.market_option,
											'result_type' : result_type,
											'value' : value
										})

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
											if map_handicap_value < 0:
												home_score = home_score + (map_handicap_value)
											elif map_handicap_value > 0:
												away_score = away_score + (map_handicap_value)

											if home_score > away_score:
												map_winnner = map_selection[0]
											elif home_score < away_score:
												map_winnner = map_selection[1]
											elif home_score == away_score:
												map_winnner = "draw"
											# print('(home: {}, away: {})[{}]'.format(home_score, away_score, map_handicap_value))
											markets.bet_selection_won = map_winnner
											markets.save()

							if result_type == 'Scoreline' and row.market_option.lower() == 'match':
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
										home_score = home
										away_score = away
										
										if handicap_value < 0:
											home_score = home_score + (handicap_value)
										elif handicap_value > 0:
											away_score = away_score + (-handicap_value)
										
										#home = home + (handicap_value) if handicap_value < 0 else home + abs(handicap_value)
										#away = away + (abs(handicap_value)) if handicap_value < 0 else away + (-handicap_value)
										
										if home_score > away_score:
											winner = selection[0]
										elif home_score < away_score:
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