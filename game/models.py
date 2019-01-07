from django.db import models
from django_model_changes import ChangesMixin

MARKET_OPTIONS = (
    ('match', 'match'),
    ('map', 'map'),
    ('round', 'round ')
)

class GameSettings(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	setting_key = models.CharField(max_length=50, unique=True, help_text="Key name of the setting")
	setting_value = models.DecimalField(decimal_places=2, default=0.0, max_digits=9, blank=True, null=True, help_text="Value for the settings.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, null=True, blank=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "game_setting"

	def __str__(self):
		return '{}'.format(self.setting_key)

class GameType(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=255, help_text="Name of the game.")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the game")
	game_logo = models.ImageField(upload_to="images/game/" ,null=True, blank=True, help_text="Logo of the participants.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, null=True, blank=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "game_type"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

class GameProfile(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	game_type = models.ForeignKey(GameType, db_index=True, on_delete=models.CASCADE, related_name="game_type_profile", help_text="Game profiles")
	game_profile_name = models.CharField(max_length=50, help_text="Game profile name")
	description = models.CharField(max_length=50, null=True, blank=True, help_text="Description of the game profile or profile code.")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	num_maps = models.IntegerField(default=0 , null=True, blank=True, help_text="Number of maps")
	num_rounds = models.IntegerField(default=0 , null=True, blank=True, help_text="Number of rounds")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, null=True, blank=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "game_profile"
		get_latest_by = 'date_created'
		ordering = ['-date_created']

	def __str__(self):
		return '{}'.format(self.game_profile_name)

class GameProfileMarket(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	game_profile = models.ForeignKey(GameProfile, db_index=True, related_name="profilemarket", on_delete=models.CASCADE, help_text="Game profiles")
	game_market_name = models.CharField(max_length=50, null=True, blank=True, help_text="Description of the game profile or profile code.")
	market_type = models.ForeignKey('market.MarketType', on_delete=models.CASCADE, related_name="market_type_game_profile", help_text="Game profiles")
	market_option = models.CharField(max_length=10, db_index=True, choices=MARKET_OPTIONS, help_text="Type of market for game profile")
	order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
	selected = models.BooleanField(default=False)

	class Meta:
		db_table = "game_market_profile"
		get_latest_by = 'id'
		ordering = ['id']

	def __str__(self):
		return '{}:{}'.format(self.game_profile.game_profile_name,self.market_type.short_name)


class GameAds(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	ads_image = models.ImageField(upload_to="images/ads/" ,null=True, blank=True, help_text="")
	ads_url = models.TextField(null=True, blank=True, help_text="link url of the ads.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, null=True, blank=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "game_ads"
		get_latest_by = 'id'
		ordering = ['id']
