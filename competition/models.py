from django.db import models
from django_mysql.models import JSONField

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
    ('Open','Open'),
    ('Pause','Pause'),
    ('Close','Close'),
    ('Keep','Keep')
)

ODDS_SCHEMA = {'home' : {'type': 'number', 'required' : False,  'min': 0, 'max': 100 }, 
			   'away' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 }, 
			   'draw' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 },
			   'odd' :  {'type': 'number', 'required' : False, 'min': 0, 'max': 100 },
			   'even' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 },
			   'over' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 },
			   'under' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 },
			   'yes' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 },
			   'no' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 }}

class Competition(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the competition")
	game_type = models.ForeignKey('game.GameType', on_delete=models.CASCADE, related_name="competition_game_type", help_text="Competition Game type")
	game_profile = models.ForeignKey('game.GameProfile', on_delete=models.CASCADE, related_name="competition_game_profile", help_text="Competition Game profile")
	market_profile = models.ForeignKey('market.MarketProfileSetting', on_delete=models.CASCADE, related_name="competition_market_profile", help_text="Competition Game profile")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	combo_bet = models.BooleanField(default=False, help_text="Active / Inactive status.")
	order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
	start_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Start date of the competition")
	end_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="End date of the competition")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "competition"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

class Participant(models.Model):
	id = models.AutoField(primary_key=True)
	game_type = models.ForeignKey('game.GameType', on_delete=models.CASCADE, related_name="participant_game_type", help_text="Game that the participant will be competing.")
	name = models.CharField(max_length=50, help_text="Name of participant. ex: Ground Zero")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the participant")
	participant_type = models.CharField(max_length=10, db_index=True, choices=TEAM_PLAYER_OPTIONS, help_text="Team or Player")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "participant"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

class Event(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
	competition = models.ForeignKey(Competition, on_delete=models.CASCADE, help_text="Event competition")
	home_participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="event_participant_home", help_text="Participant who will be playing as home.")
	away_participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="event_participant_away", help_text="Participant who will be playing as away.")
	description = models.CharField(max_length=50, null=True, blank=True, help_text="Description for the event")
	in_play = models.BooleanField(default=True)
	auto_pause = models.BooleanField(default=True)
	event_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date of the event")
	event_closed_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date closed of the event")
	ground_type = models.CharField(max_length=10, db_index=True, choices=GROUND_TYPE_OPTION, help_text="Team or Player")
	order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "event"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{} vs {}'.format(self.home_participant.name, self.away_participant.name)

class Odds(models.Model):
	id = models.AutoField(primary_key=True)
	event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="odds_event", help_text="Event of the odds")
	game_market_profile = models.ForeignKey('game.GameProfileMarket', on_delete=models.CASCADE, related_name="game_market_profile_odds", help_text="Market of the odds")
	#market_type = models.ForeignKey('market.MarketType', on_delete=models.CASCADE, related_name="odds_market", help_text="Market of the odds")
	total_bets_home = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
	total_bets_away = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
	total_bets_draw = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
	lock_bets = models.BooleanField(default=True, help_text="Pause and Play event odds.")
	accumulative_home_amount = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, default=0.00)
	accumulative_away_amount = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, default=0.00)
	odds = JSONField(default=dict, help_text="Set odds for Home/ Away/ Draw.")
	status = models.CharField(default='Pause', max_length=20, db_index=True, choices=ODDS_STATUS_OPTION, help_text="Status for odds (open, pause, close, keep)")

	def __str__(self):
		return 'ODDS:{} {} vs {}'.format(self.id, self.event.home_participant.name, self.event.away_participant.name)


class ResultProcessing(models.Model):
	id = models.AutoField(primary_key=True)
	event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="resultprocessing_event", help_text="Event for the result processing")
	result = JSONField(default=list, help_text="Set result processing", null=True, blank=True)
	result_status = models.CharField(default='NR', max_length=10, db_index=True, choices=RESULT_STATUS_OPTION, help_text="Result Status: Resulted/Not Resulted")
	settlement_status = models.CharField(default='Opened', max_length=10, db_index=True, choices=SETTLEMENT_STATUS_OPTION, help_text="Settlement Status: Opened/Processed")

	def __str__(self):
		return '{} vs {}'.format(self.event.home_participant.name, self.event.away_participant.name)

	
