from django.db import models
from django_mysql.models import JSONField
from django_model_changes import ChangesMixin
from competition.models import Odds
from django.dispatch import receiver
# Create your models here.

HANDICAP_OPTIONS = (
	('NA', 'NA'),
    ('1', 1),
    ('1.5', 1.5),
    ('2', 2),
    ('2.5', 2.5)
)

INTERVAL_OPTION = (
    ('NA', 'NA'),
    ('0.25', 0.25),
    ('0.50', 0.50),
    ('0.75', 0.75),
    ('1.00', 1.00)
)

WS_SCHEMA = {
	'min_bet_multiplier' : {'type': 'number', 'required' : True},
	'max_bet_amount' : {'type': 'number', 'required' : True},
	'max_payout' : {'type': 'number', 'required' : True},
	'auto_odds_trigger_lock' : {'type': 'number', 'required' : True},
	'single_bet_trigger_amount_home' : {'type': 'number', 'required' : True},
	'single_bet_trigger_amount_away' : {'type': 'number', 'required' : True},
	'single_bet_trigger_point_home' : {'type': 'number', 'required' : True},
	'single_bet_trigger_point_away' : {'type': 'number', 'required' : True},
	'accumulative_trigger_amount_home' : {'type': 'number', 'required' : True},
	'accumulative_trigger_amount_away' : {'type': 'number', 'required' : True},
	'accumulative_trigger_amount_point_home' : {'type': 'number', 'required' : True},
	'accumulative_trigger_amount_point_away' : {'type': 'number', 'required' : True},
	'base_spread' : {'type': 'number', 'required' : True}
}

MTSP_WS_SCHEMA = {
	'market_type': {'type': 'string', 'required': True, 'empty': False},
	'mtsp': {'type': 'dict', 'schema': WS_SCHEMA}
}

WO_SCHEMA = {
	'min_bet_multiplier' : {'type': 'number', 'required' : True},
	'max_payout' : {'type': 'number', 'required' : True},
	'selection_trigger_payout_tier1' : {'type': 'number', 'required' : True},
	'selection_auto_odds_change_percent_tier1' : {'type': 'number', 'required' : True},
	'selection_trigger_payout_tier2' : {'type': 'number', 'required' : True},
	'selection_auto_odds_change_percent_tier2' : {'type': 'number', 'required' : True},
	'selection_trigger_payout_tier3' : {'type': 'number', 'required' : True},
	'selection_auto_odds_change_percent_tier3' : {'type': 'number', 'required' : True},
}

MTSP_WO_SCHEMA = {
	'market_type': {'type': 'string', 'required': True, 'empty': False},
	'mtsp': {'type': 'dict', 'schema': WO_SCHEMA}
}

class MarketProfileSetting(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=255, help_text="Name of the market profile settings.")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the market profile settings")
	game_type = models.ForeignKey('game.GameType', null=True, blank=True, on_delete=models.CASCADE, related_name="market_profile_game_type", help_text="Game type of the market profile settings")
	game_bet_type = models.ForeignKey('bet.GameBetType', null=True, blank=True, on_delete=models.CASCADE, related_name="mp_game_bet_type", help_text="")
	mtsp = JSONField(default=dict)
	status = models.BooleanField(default=False, help_text="Active / Inactive status.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "market_type_setting_profile"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

	def get_market_profile_setting(self, spread, bet_short_name, mtsp):
		mtsp_spread = mtsp.get(spread)
		mtsp_settings = {}

		for i in mtsp_spread:
			mtsp_settings.update({k:v for (k,v) in i.items() if bet_short_name in i['market_type']})

		return mtsp_settings

class MarketType(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=255, help_text="Name of the bet.")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the game")
	game_type = models.ForeignKey('game.GameType', on_delete=models.CASCADE, related_name="market_game_type", help_text="Game type of the market.")
	bet_type = models.ForeignKey('bet.BetType', db_index=True, on_delete=models.CASCADE, related_name="market_bet_type", help_text="Bet type of the market")
	handicap_from = models.CharField(max_length=5, db_index=True, help_text="Range handicap from.")
	handicap_to = models.CharField(max_length=5, db_index=True, help_text="Range handicap to")
	interval = models.CharField(max_length=10, db_index=True, choices=INTERVAL_OPTION, help_text="Settlement rule for the bet.")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "market_type"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '[{}] {} - {} ({})'.format(self.game_type.name, self.name, self.bet_type.name, self.short_name)

	@property
	def get_spread_type(self):
		if self.bet_type.category == 'WO':
			spread = 'without_spread'
		elif self.bet_type.category == 'WS':
			spread = 'with_spread'

		return spread

	def get_market_profile_setting(self, market_profile_id):
		markettype_shortname = self.short_name
		market_profile = MarketProfileSetting.objects.get(pk=market_profile_id)

		spread = self.get_spread_type

		mtsp = market_profile.mtsp
		mtsp_spread = mtsp.get(spread)

		mtsp_settings = {}

		for i in mtsp_spread:
			mtsp_settings.update({k:v for (k,v) in i.items() if i['market_type'] == markettype_shortname})

		return mtsp_settings

# @receiver(models.signals.post_save, sender=MarketType)
# def market_odds_update(sender, instance, created, *args, **kwargs):
# 	if not created:
# 		odds = Odds.objects.filter(bet_type=instance.bet_type)

# 		odds.update(
# 			market_type_name=instance.name,
# 			market_type_short_name=instance.short_name,
# 			handicap_from=instance.handicap_from,
# 			handicap_to=instance.handicap_to,
# 			interval=instance.interval
# 		)


