from django.db import models

from competition.models import Competition
from participant.models import Participant

TEAM_PLAYER_OPTIONS = (
    ('Team'),
    ('Player')
)

GROUND_TYPE_OPTION = (
    ('Neutral'),
    ('Home'),
    ('Away')
)


class Event(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
	competition = models.ForeignKey(Competition, on_delete=models.CASCADE, related_name="event_competition", help_text="Event competition")
	participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name="event_participant", help_text="Event participant")
	home = models.CharField(max_length=50, db_index=True, choices=TEAM_PLAYER_OPTIONS, help_text="Team or Player")
	away = models.CharField(max_length=50, db_index=True, choices=TEAM_PLAYER_OPTIONS, help_text="Team or Player")
	description = models.CharField(max_length=50, null=True, blank=True, help_text="Description for the event")
	in_play = models.BooleanField(default=True)
	auto_pause = models.BooleanField(default=True)
	event_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date of the event")
	event_closed_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date closed of the event")
	ground_type = models.CharField(max_length=50, db_index=True, choices=GROUND_TYPE_OPTION, help_text="Team or Player")
	order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")

	class Meta:
		db_table = "event"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)
