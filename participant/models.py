from django.db import models

PARTICIPANT_TYPE_OPTIONS = (
    ('Team'),
    ('Player')
)


class Participant(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of participant. ex: Ground Zero")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the participant")
	participant_type = models.CharField(max_length=50, db_index=True, choices=PARTICIPANT_TYPE_OPTIONS, help_text="Team or Player")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "participant"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)
