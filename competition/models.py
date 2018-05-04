from django.db import models
from game.models import GameType, GameProfile
from market.models import MarketProfileSetting

TEAM_PLAYER_OPTIONS = (
    ('Team','Team'),
    ('Player','Player')
)

GROUND_TYPE_OPTION = (
    ('Neutral','Neutral'),
    ('Home','Home'),
    ('Away','Away')
)

class Competition(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the competition")
	game_type = models.ForeignKey(GameType, on_delete=models.CASCADE, related_name="competition_game_type", help_text="Competition Game type")
	game_profile = models.ForeignKey(GameProfile, on_delete=models.CASCADE, related_name="competition_game_profile", help_text="Competition Game profile")
	market_profile = models.ForeignKey(MarketProfileSetting, on_delete=models.CASCADE, related_name="competition_market_profile", help_text="Competition Game profile")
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
	game_type = models.ForeignKey(GameType, on_delete=models.CASCADE, related_name="participant_game_type", help_text="Game that the participant will be competing.")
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
	competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="event_competition", help_text="Event competition")
	participant_type = models.CharField(max_length=10, db_index=True, choices=TEAM_PLAYER_OPTIONS, help_text="Team or Player")
	home = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="event_participant_home", help_text="Participant who will be playing as home.")
	away = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="event_participant_away", help_text="Participant who will be playing as away.")
	#home = models.CharField(max_length=10, db_index=True, choices=TEAM_PLAYER_OPTIONS, help_text="Team or Player")
	#away = models.CharField(max_length=10, db_index=True, choices=TEAM_PLAYER_OPTIONS, help_text="Team or Player")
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
		return '{}'.format(self.name)

