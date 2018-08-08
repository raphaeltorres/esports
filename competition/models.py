import math, json, requests, datetime, pytz
from django.db import models
from django_mysql.models import JSONField
from django.core.exceptions import ValidationError
from game.models import GameSettings
from django_model_changes import ChangesMixin
from role.models import *
from django.dispatch import receiver
from django.utils import timezone
from datetime import datetime,tzinfo,timedelta
# from .tasks import *

TEAM_PLAYER_OPTIONS = (
    ('Team','Team'),
    ('Player','Player')
)

GROUND_TYPE_OPTION = (
    ('Neutral','Neutral'),
    ('Home','Home'),
    ('Away','Away')
)

SETTLEMENT_STATUS_OPTION = (
    ('Opened','Opened'),
    ('Processed','Processed')
)

RESULT_STATUS_OPTION = (
    ('R','Resulted'),
    ('NR','Not Resulted')
)

ODDS_STATUS_OPTION = (
	('new','new'),
    ('open','open'),
    ('pause','pause'),
    ('closed','closed'),
    ('keep','keep'),
    ('resulting','resulting')
)

MARKET_OPTIONS = (
    ('match', 'match'),
    ('map', 'map'),
    ('round', 'round ')
)

INTERVAL_OPTION = (
    ('NA', 'NA'),
    ('0.25', 0.25),
    ('0.50', 0.50),
    ('0.75', 0.75),
    ('1.00', 1.00)
)

CATEGORY_OPTIONS = (
    ('WS', 'With Spread'),
    ('WO', 'Without Spread')
)

RESULT_TYPE_OPTIONS = (
    ('S', 'ScoreLine'),
    ('P', 'Proprosition')
)

ODDS_SCHEMA = {'home' : {'type': 'number', 'required' : False, 'max': 100 }, 
			   'away' : {'type': 'number', 'required' : False, 'max': 100 }, 
			   'draw' : {'type': 'number', 'required' : False, 'max': 100 },
			   'odd' :  {'type': 'number', 'required' : False, 'max': 100 },
			   'even' : {'type': 'number', 'required' : False, 'max': 100 },
			   'over' : {'type': 'number', 'required' : False, 'max': 100 },
			   'under' : {'type': 'number', 'required' : False, 'max': 100 },
			   'yes' : {'type': 'number', 'required' : False, 'max': 100 },
			   'no' : {'type': 'number', 'required' : False, 'max': 100 }}

class Competition(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=255, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the competition")
	game_type = models.ForeignKey('game.GameType', on_delete=models.CASCADE, related_name="competition_game_type", help_text="Competition Game type")
	game_profile = models.ForeignKey('game.GameProfile', on_delete=models.CASCADE, related_name="competition_game_profile", help_text="Competition Game profile")
	market_profile = models.ForeignKey('market.MarketProfileSetting', on_delete=models.CASCADE, related_name="competition_market_profile", help_text="Competition Game profile")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	combo_bet = models.BooleanField(default=False, help_text="Active / Inactive status.")
	order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
	start_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Start date of the competition")
	end_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="End date of the competition")
	live_stream = models.TextField(null=True, blank=True, help_text="Live streaming of the event.")
	competition_logo = models.ImageField(upload_to="images/competition/" ,null=True, blank=True, help_text="Logo of the competition.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "competition"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

class Participant(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	game_type = models.ForeignKey('game.GameType', on_delete=models.CASCADE, related_name="participant_game_type", help_text="Game that the participant will be competing.")
	name = models.CharField(max_length=255, help_text="Name of participant. ex: Ground Zero")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the participant")
	participant_type = models.CharField(max_length=10, db_index=True, choices=TEAM_PLAYER_OPTIONS, help_text="Team or Player")
	participant_logo = models.ImageField(upload_to="images/logo/" ,null=True, blank=True, help_text="Logo of the participants.")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "participant"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

class Zone(tzinfo):
    def __init__(self,offset,isdst,name):
        self.offset = offset
        self.isdst = isdst
        self.name = name
    def utcoffset(self, dt):
        return timedelta(hours=self.offset) + self.dst(dt)
    def dst(self, dt):
            return timedelta(hours=1) if self.isdst else timedelta(0)
    def tzname(self,dt):
         return self.name

# class EventQuerySet(models.query.QuerySet):
# 	def filter(self, **kwargs):
# 		event = super().filter(**kwargs)
# 		GMT = Zone(8,False,'GMT')
# 		now = datetime.now(GMT).strftime("%Y%m%d%H%M%S")

# 		for row in event:
# 			if not row.in_play_trigger:
# 				event_date = row.event_date.strftime("%Y%m%d%H%M%S")

# 				if (event_date < now):
# 					in_play_status = 'pause' if row.in_play else 'closed'
# 					row.odds_event.all().update(status=in_play_status)
# 					row.in_play_trigger = True
# 					row.save()
					
# 					# for od in row.odds_event.all():
# 					# 	od.status = in_play_status
# 					# 	od.save()
# 			elif row.in_play_trigger:
# 				event_closed_date = row.event_closed_date.strftime("%Y%m%d%H%M%S")
# 				if (event_closed_date < now):
# 					row.odds_event.all().update(status='resulting')
					
# 					# for res in row.odds_event.filter(status__in=['closed']):
# 					# 	res.status = 'resulting'
# 						# res.save()
# 						# res.odds_socket

# 		return super().filter(**kwargs)
	
# 	# def get(self, **kwargs):
# 	# 	GMT = Zone(8,False,'GMT')
# 	# 	event = super().get(**kwargs)
# 	# 	event_date = event.event_date.strftime("%Y%m%d%H%M%S")
# 	# 	event_closed_date = event.event_closed_date.strftime("%Y%m%d%H%M%S")
# 	# 	now = datetime.now(GMT).strftime("%Y%m%d%H%M%S")

# 	# 	if not event.in_play_trigger:
# 	# 		if (event_date < now):
# 	# 			in_play_status = 'pause' if event.in_play else 'closed'
# 	# 			event.odds_event.all().update(status=in_play_status)
# 	# 			event.in_play_trigger = True
# 	# 			event.save()

# 	# 			# for rw in event.odds_event.all():
# 	# 			# 	rw.status=in_play_status
# 	# 			# 	rw.save()
# 	# 			# 	rw.odds_socket

# 	# 	elif event.in_play_trigger:
# 	# 		if (event_closed_date < now):
# 	# 			event.odds_event.filter(status__in=['closed']).update(status='resulting')
# 	# 			# for res in event.odds_event.filter(status__in=['closed']):
# 	# 			# 	res.status = 'resulting'
# 	# 			# 	res.save()
# 	# 			# 	res.odds_socket

# 	# 	return super().get(**kwargs)

# 	def get(self, **kwargs): 
# 		event = super().get(**kwargs)
# 		EventTask.delay([event.id])
# 		return super().get(**kwargs)

# 	def all(self, **kwargs):
# 		event = super().all(**kwargs)
# 		ids = list(event.values_list('id', flat=True))
# 		EventTask.delay(ids)

# 		return super().all(**kwargs)

# class EventManager(models.Manager.from_queryset(EventQuerySet)):
#     pass

class Event(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=255, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
	competition = models.ForeignKey(Competition, on_delete=models.CASCADE, help_text="Event competition")
	home_participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="event_participant_home", help_text="Participant who will be playing as home.")
	away_participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="event_participant_away", help_text="Participant who will be playing as away.")
	description = models.CharField(max_length=50, null=True, blank=True, help_text="Description for the event")
	in_play = models.BooleanField(default=True)
	in_play_trigger = models.BooleanField(default=False, help_text="Trigger for in_play.")
	auto_pause = models.BooleanField(default=True)
	event_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date of the event")
	event_closed_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date closed of the event")
	live_stream = models.TextField(null=True, blank=True, help_text="Live streaming of the event.")
	ground_type = models.CharField(max_length=10, db_index=True, choices=GROUND_TYPE_OPTION, help_text="Team or Player")
	scoreline = models.CharField(max_length=10, null=True, blank=True, help_text="Event Scoreline", default="0:0")
	order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	max_bet = models.FloatField(default=10000, null=True, blank=True, help_text="Event max bet.")
	max_payout = models.FloatField(default=10000, null=True, blank=True, help_text="Event max payout.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")
	# objects = EventManager()

	class Meta:
		db_table = "event"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{} {} vs {}'.format(self.id, self.home_participant.name, self.away_participant.name)

class Odds(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="odds_event", help_text="Event of the odds")
	game_market_profile = models.ForeignKey('game.GameProfileMarket', null=True, blank=True, on_delete=models.CASCADE, related_name="game_market_profile_odds", help_text="Market of the odds")
	market_type_name = models.CharField(max_length=255, null=True, blank=True, help_text="Market type name.")
	market_type_short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the market type")
	bet_type = models.ForeignKey('bet.BetType', null=True, blank=True, on_delete=models.CASCADE, related_name="odds_bet_type", help_text="Bet type of the market")
	handicap_from = models.CharField(max_length=5, default=0, db_index=True, help_text="Range handicap from.")
	handicap_to = models.CharField(max_length=5, default=0, db_index=True, help_text="Range handicap to")
	interval = models.CharField(max_length=10, db_index=True, default='NA', choices=INTERVAL_OPTION, help_text="Settlement rule for the bet.")
	game_market_name = models.CharField(max_length=50, null=True, blank=True, help_text="Description of the game profile or profile code.")
	market_option = models.CharField(max_length=10, db_index=True, null=True, blank=True, choices=MARKET_OPTIONS, help_text="Type of market for game profile")
	order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
	total_bets_home = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
	total_bets_away = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
	total_bets_draw = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
	lock_bets = models.BooleanField(default=True, help_text="Pause and Play event odds.")
	accumulative_home_amount = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, default=0.00)
	accumulative_away_amount = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, default=0.00)
	odds = JSONField(default=dict, help_text="Set odds for Home/ Away/ Draw.")
	handicap = models.CharField(max_length=5, db_index=True, null=True, blank=True, help_text="Range handicap from.")
	bet_selection_won = models.CharField(max_length=10, null=True, blank=True, help_text="Bet selection won.")
	status = models.CharField(default='new', max_length=20, db_index=True, choices=ODDS_STATUS_OPTION, help_text="Status for odds (open, pause, close, keep)")

	#Optimization
	bet_type_name = models.CharField(max_length=255, db_index=True, null=True, blank=True, help_text="Bet type name for the game")
	bet_category = models.CharField(max_length=2, db_index=True, null=True, blank=True, choices=CATEGORY_OPTIONS, help_text="W=with spread, WO= without spread")
	bet_result_type = models.CharField(default='S',max_length=1, db_index=True, choices=RESULT_TYPE_OPTIONS, help_text="Bet result type.")
	bet_type_selection = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True) 
	base_spread = models.FloatField(default=18.0, null=True, blank=True, help_text="Base Spread")
	max_bet_weightage = models.FloatField(default=1.0, null=True, blank=True, help_text="Max Bet Weightage")

	game_type_id = models.IntegerField(null=True, blank=True)
	game_type_name = models.CharField(max_length=255, null=True, blank=True, help_text="Name of participant. ex: Ground Zero")
	market_profile_name = models.CharField(max_length=255, null=True, blank=True, help_text="Market Profile Name")
	market_profile_id = models.IntegerField(null=True, blank=True, help_text="Market Profile Id")
	participant_home_name = models.CharField(max_length=255, null=True, blank=True, help_text="Name of participant. ex: Ground Zero")
	participant_away_name = models.CharField(max_length=255, null=True, blank=True, help_text="Name of participant. ex: Ground Zero")
	competition_stream_url = models.CharField(max_length=255, null=True, blank=True, help_text="Competition stream url")

	def __str__(self):
		return 'ODDS:{} {} vs {}'.format(self.id, self.event.home_participant.name, self.event.away_participant.name)


	@property
	def odds_update(self):
		self.bet_type_name = self.bet_type.short_name
		self.bet_category = self.bet_type.category
		self.bet_result_type = self.bet_type.result_type
		self.bet_type_selection = [row.bet_selection_type_details.name.lower() for row in self.bet_type.bet_selection_type.filter(selected=True)]
		self.base_spread = self.bet_type.base_spread
		self.max_bet_weightage = self.bet_type.max_bet_weightage
		return self.save()

	@property
	def odds_handicap(self):
		if self.bet_type.allow_handicap and self.handicap is not None:
			odds_handicap = {}
			
			h = ['home', 'odd', 'over', 'yes']
			a = ['away', 'even', 'under', 'no']
			d = ['draw']
			
			for j, i in enumerate(self.odds):
				if i in h:
					odds_handicap.update({i : str(float(self.handicap)) if float(self.handicap) > 0 else str(float(self.handicap)) })
				elif i in a:
					odds_handicap.update({i : str(-float(self.handicap)) if float(self.handicap) > 0 else abs(float(self.handicap)) })

			return odds_handicap
		return False

	@property
	def odds_socket(self):
		url = 'http://13.251.99.15:7001/joinPush'
		odds_data = {
			'room' : 'gameclient', 
			'event': 'gameclient-socket', 
			'data' : {
				'handicap' : self.handicap,
				'market_option' : self.market_option,
				'odds_id' : self.id,
				'status' : self.status
			} 
		}

		fe_data = {
			'handicap' : self.bet_type.allow_handicap,
			'status' : self.status,
			'market_option' : self.market_option,
			'handicap_value' : self.handicap,
			'odds_id' : self.id
		}

		h = ['home', 'odd', 'over', 'yes']
		a = ['away', 'even', 'under', 'no']
		d = ['draw']
		
		for rw in self.odds:
			if rw in h:
				total_bets = self.total_bets_home
			if rw in a:
				total_bets = self.total_bets_away
			if rw in d: 
				total_bets = self.total_bets_draw

			fe_data.update({
				rw : self.odds[rw],
				'number_bets_{}'.format(rw): len(total_bets),
				'total_bets_{}'.format(rw): sum(total_bets)
			})

		frontend = {
			'room' : 'odds', 
			'event': 'update', 
			'data' : fe_data
		}

		for i,j in enumerate(self.odds):
			if self.bet_type.category == 'WS':
				handicap_odds = self.odds[j]

				if handicap_odds < 0:
					odds_data['data'].update({j : round(1+(1/abs(self.odds[j])),2)})
				else:
					odds_data['data'].update({j : 1+self.odds[j]})
			else:
				odds_data['data'].update({j : self.odds[j] })
		
		odds = requests.post(url, json=odds_data)
		odds_push = requests.post(url, json=frontend)
	
		return odds.json()

	def convert_to_float_2f(self, value):
		return float(math.floor(value* 10 ** 2) / 10 ** 2)

	def convert_to_float_3f(self, value):
		return float(math.floor(value* 10 ** 3) / 10 ** 3)

	def trigger_auto_pause(self, auto_pause_percent_trigger, max_bet_amount, bet_amount):
		res = (auto_pause_percent_trigger / 100) * max_bet_amount
		if bet_amount >= res:
			return True
		return False

	def is_min_bet_amount(self, min_bet_amount, min_bet_multiplier, bet_amount):
		res = min_bet_amount * min_bet_multiplier
		if bet_amount < res:
			return True
		return False


	def apply_market_rules(self, odds_data):
		odds_id = odds_data.odds_id
		odds = self.convert_to_float_3f(odds_data.odds)
		bet_amount = self.convert_to_float_2f(odds_data.bet_amount)
		bet_selection_type = odds_data.bet_selection_type

		general_settings = {}
		gs = GameSettings.objects.all()
		for x in gs:
			general_settings.update({x.setting_key: self.convert_to_float_2f(x.setting_value)})

		if not odds_id:
			return {'errors': 'The odds_id field is required.'}

		if not odds:
			return {'errors': 'The odds field is required.'}

		if not bet_selection_type:
			return {'errors': 'The bet_selection_type field is required.'}

		try:
			odds_id = Odds.objects.get(pk=odds_id.id)
		except ObjectDoesNotExist:
			return {"errors": "Odds id is invalid."}

		if not bet_selection_type in [k for k in odds_id.odds]:
			return {"errors": "Invalid bet_selection_type."}

		market_profile = odds_id.event.competition.market_profile
		spread = odds_id.bet_type.bet_category
		mtsp_g = odds_id.event.competition.market_profile.mtsp
	
		market_profile_setting = market_profile.get_market_profile_setting(spread, odds_id.bet_type.short_name, mtsp_g)

		if not bool(market_profile_setting):
			return {"errors": "Market Setting Profile not found. Please check your Market Profile settings."}

		min_bet_multiplier = market_profile_setting.get('mtsp')['min_bet_multiplier']

		# Check minimum bet amount
		min_bet_amount = general_settings.get('min_bet_amount')
		is_min_bet = self.is_min_bet_amount(min_bet_amount, min_bet_multiplier, bet_amount)
		if is_min_bet:
			return {"errors": "Bet amount is less than the Minimum bet amount allowed."}

		if market_profile_setting:

			home = ['home', 'over', 'odd', 'yes']
			away = ['away', 'under', 'even', 'no']
			draw = ['draw']

			if bet_selection_type in home:
				participant_type = 'home'
				odds_id.total_bets_home.append(bet_amount)

			elif bet_selection_type in away:
				participant_type = 'away'
				odds_id.total_bets_away.append(bet_amount)

			elif bet_selection_type in draw:
				participant_type = 'draw'
				odds_id.total_bets_draw.append(bet_amount)

			# if odds_id.market_type.get_spread_type == 'with_spread':
			if odds_id.bet_type.category == 'WS':
				market_rules = self.with_spread_calculations(odds_id, market_profile_setting, odds_data, participant_type, bet_selection_type)

			if odds_id.bet_type.category == 'WO':
				market_rules = self.without_spread_calculations(odds_id, market_profile_setting, odds_data, participant_type, bet_selection_type)

			return market_rules
		else:
			return {'errors': 'No Market Profile Settings Found for {}. '.format(odds_id.event.competition.market_profile.name)}

	def with_spread_calculations(self, odds_id, market_profile_setting, odds_data, participant_type, bet_selection_type):
		odds = self.convert_to_float_3f(odds_id.odds.get(bet_selection_type))
		bet_amount = self.convert_to_float_2f(odds_data.bet_amount)
		participant_type = participant_type

		base_spread = market_profile_setting.get('mtsp')['base_spread']
		max_payout = market_profile_setting.get('mtsp')['max_payout']
		max_bet_amount = market_profile_setting.get('mtsp')['max_bet_amount']
		auto_odds_trigger_lock = market_profile_setting.get('mtsp')['auto_odds_trigger_lock']

		general_settings = {}
		gs = GameSettings.objects.all()
		for x in gs:
			general_settings.update({x.setting_key: self.convert_to_float_2f(x.setting_value)})

		# Returns boolean
		trigger_auto_pause = self.trigger_auto_pause(general_settings.get('auto_pause_percent_trigger'), max_bet_amount, bet_amount)
		if trigger_auto_pause:
			odds_id.status = 'pause'

		if participant_type == 'home':
			single_bet_trigger_point = market_profile_setting.get('mtsp')['single_bet_trigger_point_home']
			single_bet_trigger_amount = market_profile_setting.get('mtsp')['single_bet_trigger_amount_home']
			accumulative_trigger_amount_point = market_profile_setting.get('mtsp')['accumulative_trigger_amount_point_home']
			accumulative_trigger_amount = market_profile_setting.get('mtsp')['accumulative_trigger_amount_home']

		elif participant_type == 'away':
			single_bet_trigger_point = market_profile_setting.get('mtsp')['single_bet_trigger_point_away']
			single_bet_trigger_amount = market_profile_setting.get('mtsp')['single_bet_trigger_amount_away']
			accumulative_trigger_amount_point = market_profile_setting.get('mtsp')['accumulative_trigger_amount_point_away']
			accumulative_trigger_amount = market_profile_setting.get('mtsp')['accumulative_trigger_amount_away']

		# 1. if max_bet_amount is grater than max_payout, set max_bet_amount = max_payout
		# E.g maximum bet amount set as $500, maximum payout set as $300, odds now is 0.9. 
		# The maximum bet amount allowed to be placed is only set as $300 as it has hit the maximum payout 
		# (0.9 x $500 = $400 therefore whichever is lower and $300 will be the maximum bet amount)
		if max_bet_amount > max_payout:
			max_bet_amount = max_payout

		if bet_amount > max_bet_amount:
			return {'errors': 'Bet amount is more than the maximum allowed bet amount.'}
		else:
			payout = bet_amount * odds
			if payout > max_payout:
				return {'errors': 'Bet amount is more than the maximum allowed payout.'}

			else:
				# if single bet is triggered, adjust odds
				if bet_amount >= single_bet_trigger_amount:
					single_bet_is_triggered = True

					# check bet amount how many times it triggers single bet mechanism
					trigger_times = int(bet_amount / single_bet_trigger_amount)

					point = round(single_bet_trigger_point / 100 * trigger_times,2)
					new_odds = round(odds_id.odds[bet_selection_type] - point,2)

					if odds_id.odds[bet_selection_type] < 0:
						if new_odds <= -1.00:
						# if new_odds < odds_id.odds[bet_selection_type]:
							new_odds = new_odds * new_odds


					home = ['home', 'over', 'odd', 'yes']
					away = ['away', 'under', 'even', 'no']
					b = float(base_spread) / 100

					# check auto odds trigger lock if grater than the new odds, then use this as the new odds
					aotl = odds - (auto_odds_trigger_lock/100)
					if aotl > new_odds:
						new_odds = aotl


					if bet_selection_type in home:
						second_bst = away[home.index(bet_selection_type)]
						h = new_odds
						second_odds = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)

					if bet_selection_type in away:
						second_bst = home[away.index(bet_selection_type)]
						h = new_odds
						second_odds = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)

					# print(">>>>>>>>>>>===================================")
					# print("point: {}".format(point))
					# print("second_bst: {}".format(second_bst))
					print("base_spread: {}".format(b))
					# print("new_odds: {}".format(new_odds))
					# print("second_odds: {}".format(second_odds))
					# print("===================================")


					# b = float(base_spread) / 100
					# h = float(odds['home'])
					# a = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)

					# Update opposite odds 
					self.update_odds(odds_id, second_odds, second_bst)
					odds_id = self.update_odds(odds_id, new_odds, bet_selection_type)

					# check if accumulative is triggered
					odds_id, acc_trigger = self.check_accumulative(odds_id, bet_amount, accumulative_trigger_amount, single_bet_is_triggered, participant_type)
					acc_trigger = False

				else:
					single_bet_is_triggered = False
					# if bet_amount < single_bet_amount_trigger, check accumulative amount
					odds_id, acc_trigger = self.check_accumulative(odds_id, bet_amount, accumulative_trigger_amount, single_bet_is_triggered, participant_type)

				if acc_trigger:
					try:
						# print("trace1")
						# print(accumulative_trigger_amount_point)
						odds_id = self.check_triggers(bet_amount, accumulative_trigger_amount, accumulative_trigger_amount_point, bet_selection_type, base_spread, auto_odds_trigger_lock, odds, odds_id)
					except Exception as e:
						return {'errors': e}


				odds_id.save()



	def without_spread_calculations(self, odds_id, market_profile_setting, odds_data, participant_type, bet_selection_type):
		odds = self.convert_to_float_3f(odds_id.odds.get(bet_selection_type))
		bet_amount = self.convert_to_float_2f(odds_data.bet_amount)
		participant_type = participant_type

		# Market Profile Settings
		max_payout = market_profile_setting.get('mtsp')['max_payout']
		min_bet_multiplier = market_profile_setting.get('mtsp')['min_bet_multiplier']
		selection_trigger_payout_tier1 = market_profile_setting.get('mtsp')['selection_trigger_payout_tier1']
		selection_trigger_payout_tier2 = market_profile_setting.get('mtsp')['selection_trigger_payout_tier2']
		selection_trigger_payout_tier3 = market_profile_setting.get('mtsp')['selection_trigger_payout_tier3']
		selection_auto_odds_change_percent_tier1 = market_profile_setting.get('mtsp')['selection_auto_odds_change_percent_tier1']
		selection_auto_odds_change_percent_tier2 = market_profile_setting.get('mtsp')['selection_auto_odds_change_percent_tier2']
		selection_auto_odds_change_percent_tier3 = market_profile_setting.get('mtsp')['selection_auto_odds_change_percent_tier3']

		# Raise error if bet_amount is more than the max_payout set
		# if bet_amount > max_payout:
		# 	return {'errors': 'Bet amount is more than the maximum allowed bet amount.'}

		payout = bet_amount * odds

		if payout > max_payout:
			return {'errors': 'Bet amount is more than the maximum payout.'}

		# If payout is triggered, get the percentage drop depending on tier
		if bet_amount >= selection_trigger_payout_tier1:
			odds_drop_percentage = selection_auto_odds_change_percent_tier1
		elif bet_amount >= selection_trigger_payout_tier2:
			odds_drop_percentage = selection_auto_odds_change_percent_tier2
		elif bet_amount >= selection_trigger_payout_tier3:
			odds_drop_percentage = selection_auto_odds_change_percent_tier3
		else:
			odds_drop_percentage = 0

		new_odds = odds - ((odds_drop_percentage * odds) / 100)

		# limit decimal places without rounding
		new_odds = int(new_odds*10**3)/10**3
		odds_id = self.update_odds(odds_id, new_odds, bet_selection_type)
		odds_id.save()


	def update_odds(self, obj, new_odds, home_or_away):
		obj.odds[home_or_away] = new_odds
		# obj.save()
		return obj

	def check_triggers(self, bet_amount, trigger_amount, trigger_point, bet_selection_type, base_spread, auto_odds_trigger_lock, odds, odds_id):

		# check bet amount how many times it triggers single bet mechanism
		# trigger_times = int(bet_amount / trigger_amount)

		# point = round(trigger_point / 100 * trigger_times,2)
		point = round(trigger_point / 100,2)
		new_odds = round(odds_id.odds[bet_selection_type] - point,2)

		if odds_id.odds[bet_selection_type] < 0:
			if new_odds <= -1.00:
			# if new_odds < odds_id.odds[bet_selection_type]:
				new_odds = new_odds * new_odds


		home = ['home', 'over', 'odd', 'yes']
		away = ['away', 'under', 'even', 'no']
		b = float(base_spread) / 100

		if bet_selection_type in home:
			second_bst = away[home.index(bet_selection_type)]
			h = new_odds
			second_odds = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)

		if bet_selection_type in away:
			second_bst = home[away.index(bet_selection_type)]
			h = new_odds
			second_odds = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)


		# print("===================================")
		# print("point: {}".format(point))
		# # print("trigger_times: {}".format(trigger_times))
		# print("trigger_amount: {}".format(trigger_amount))
		# print("second_bst: {}".format(second_bst))
		# print("base_spread: {}".format(b))
		# print("new_odds: {}".format(new_odds))
		# print("second_odds: {}".format(second_odds))
		# print("===================================")


		# b = float(base_spread) / 100
		# h = float(odds['home'])
		# a = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)

		# check auto odds trigger lock if grater than the new odds, then use this as the new odds
		aotl = odds - (auto_odds_trigger_lock/100)
		print("ERM===============")
		print("aotl: {}".format(aotl))
		print("odds: {}".format(odds))
		print("new_odds: {}".format(new_odds))
		if aotl > new_odds:
			new_odds = aotl

		# print(odds_id, second_odds, second_bst)

		# Update opposite odds 
		odds_id = self.update_odds(odds_id, second_odds, second_bst)
		odds_id = self.update_odds(odds_id, new_odds, bet_selection_type)
		return odds_id


	def check_accumulative(self, obj, bet_amount, accumulative_trigger_amount, single_bet_is_triggered, home_or_away):
		# print("accumulative_home_amount: {} {}".format(obj.accumulative_home_amount, type(obj.accumulative_home_amount)))
		# print("bet_amount: {} {}".format(bet_amount, type(bet_amount)))
		# print("accumulative_trigger_amount: {} {}".format(accumulative_trigger_amount, type(accumulative_trigger_amount)))
		acc_trigger = False

		if home_or_away == 'home':
			accumulative_amount = self.convert_to_float_2f(obj.accumulative_home_amount)

		if home_or_away == 'away':
			accumulative_amount = self.convert_to_float_2f(obj.accumulative_away_amount)

		if bet_amount >= accumulative_trigger_amount or single_bet_is_triggered:
			accumulative_amount = 0
			acc_trigger = True

		else:
			# reset accumulative if the bet goes up that it will equal to the accumulative_trigger_amount
			if (accumulative_amount + bet_amount) >= accumulative_trigger_amount:
				accumulative_amount = 0
				acc_trigger = True
			else:
				accumulative_amount = float(accumulative_amount) + float(bet_amount)

		if home_or_away == 'home':
			obj.accumulative_home_amount = accumulative_amount

		if home_or_away == 'away':
			obj.accumulative_away_amount = accumulative_amount

		return obj, acc_trigger

@receiver(models.signals.post_save, sender=Odds)
def odds_post_save(sender, instance, created, *args, **kwargs):
	if not created:

		if 'status' in instance.changes():
			odds_socket = instance.odds_socket
			print(odds_socket)
		
class ResultProcessing(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	# odds = models.ForeignKey(Odds, null=True, blank=True, on_delete=models.CASCADE, related_name="resultprocessing_odds", help_text="Odds for the result processing")
	event = models.ForeignKey(Event, null=True, blank=True, on_delete=models.CASCADE, related_name="resultprocessing_event", help_text="Event for the result processing")
	result = JSONField(default=list, help_text="Set result processing", null=True, blank=True)
	result_status = models.CharField(default='NR', max_length=10, db_index=True, choices=RESULT_STATUS_OPTION, help_text="Result Status: Resulted/Not Resulted")
	settlement_status = models.CharField(default='Opened', max_length=10, db_index=True, choices=SETTLEMENT_STATUS_OPTION, help_text="Settlement Status: Opened/Processed")

	def __str__(self):
		return '{} vs {}'.format(self.event.home_participant.name, self.event.away_participant.name)

	
