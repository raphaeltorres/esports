from django.db import models

from game.models import GameType, GameProfile


class Competition(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the competition")
	game_type = models.ForeignKey(GameType, on_delete=models.CASCADE, related_name="competition_game_type", help_text="Competition Game type")
	game_profile = models.ForeignKey(GameProfile, on_delete=models.CASCADE, related_name="competition_game_profile", help_text="Competition Game profile")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	start_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Start date of the competition")
	end_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="End date of the competition")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "participant"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)
