from django.db import models
from django_mysql.models import JSONField
# Create your models here.

HANDICAP_OPTIONS = (
	('NA', 'NA'),
    ('Y', 'Yes')
)

INTERVAL_OPTION = (
    ('NA', 'NA'),
    ('0.25', 0.25),
    ('0.5', 0.5),
    ('0.75', 0.75),
    ('1', 1),
    ('1.25', 1.25)
)

ODDS_SCHEMA = {'home' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 }, 
			   'away' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 }, 
			   'draw' : {'type': 'number', 'required' : False, 'min': 0, 'max': 100 }
			   }

class MarketType(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of the bet.")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the game")
	game_type = models.ForeignKey('game.GameType', on_delete=models.CASCADE, related_name="market_game_type", help_text="Game type of the market.")
	bet_type = models.ForeignKey('bet.BetType', on_delete=models.CASCADE, related_name="market_bet_type", help_text="Bet type of the market")
	handicap_from = models.CharField(max_length=2, db_index=True, choices=HANDICAP_OPTIONS, help_text="Bet result type.")
	handicap_to = models.CharField(max_length=2, db_index=True, choices=HANDICAP_OPTIONS, help_text="Settlement rule for the bet.")
	interval = models.CharField(max_length=10, db_index=True, choices=INTERVAL_OPTION, help_text="Settlement rule for the bet.")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "market_type"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

class MarketProfileSetting(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of the market profile settings.")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the market profile settings")
	# market_type = models.ForeignKey(MarketType, on_delete=models.CASCADE, related_name="market_type_profile", help_text="Market type")
	mtsp = JSONField(default=dict)
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "market_type_setting_profile"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

class Odds(models.Model):
	id = models.AutoField(primary_key=True)
	odds = JSONField(default=dict, help_text="Set odds for Home/ Away/ Draw.")
	event = models.ForeignKey('competition.Event', on_delete=models.CASCADE, related_name="odds_event", help_text="Event of the odds")
	market_type = models.ForeignKey(MarketType, on_delete=models.CASCADE, related_name="odds_market", help_text="Market of the odds")
	#selection_type = models.CharField(max_length=50, help_text="Selection type of each odd. (ex: home/away, odd/even, etc)")
	event_play = models.BooleanField(default=False, help_text="Pause and Unpause event odds.")

