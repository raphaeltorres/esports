from django.db import models
from django_model_changes import ChangesMixin

CATEGORY_OPTIONS = (
    ('WS', 'With Spread'),
    ('WO', 'Without Spread')
)

RESULT_TYPE_OPTIONS = (
    ('S', 'ScoreLine'),
    ('P', 'Proprosition')
)

HANDICAP_OPTIONS = (
    ('NA', 'NA'),
    ('Yes', 'Yes')
)

class BetType(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=50, help_text="Name of the bet.")
	short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the game")
	category = models.CharField(max_length=2, db_index=True, choices=CATEGORY_OPTIONS, help_text="W=with spread, WO= without spread")
	result_type = models.CharField(max_length=1, db_index=True, choices=RESULT_TYPE_OPTIONS, help_text="Bet result type.")
	settle_rule = models.CharField(max_length=1, db_index=True, choices=RESULT_TYPE_OPTIONS, help_text="Settlement rule for the bet.")
	status = models.BooleanField(default=True, help_text="Active / Inactive status.")
	allow_handicap = models.BooleanField(default=True, help_text="Allow handicap on the bet.")
	allow_swap = models.BooleanField(default=False, help_text="Allow swap.")
	auto_pause = models.BooleanField(default=False, help_text="Active / Inactive status.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "bet_type"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

	@property
	def bet_category(self):
		if self.category == 'WO':
			spread = 'without_spread'
		elif self.category == 'WS':
			spread = 'with_spread'

		return spread

class BetSelectionTypeDetail(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	short_name = models.CharField(max_length=50, help_text="Short name for the bet selection details")
	name = models.CharField(max_length=50, null=True, blank=True, help_text="Name of the game.")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "bet_selection_type_details"
		get_latest_by = 'date_created'
		ordering = ['id']

	def __str__(self):
		return '{}'.format(self.name)

class BetOutcomeDetail(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	short_name = models.CharField(max_length=50, help_text="Short name for the bet selection details")
	name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for outcome details.")
	multiplier = models.FloatField(default=0.0, null=True, blank=True, help_text="Multiplier value")
	scale = models.FloatField(default=0.0, null=True, blank=True, help_text="Scale value")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

	class Meta:
		db_table = "bet_selected_outcome_details"
		get_latest_by = 'date_created'
		ordering = ['date_created']

	def __str__(self):
		return '{}'.format(self.name)

class BetOutcome(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	bet_type = models.ForeignKey(BetType, related_name="bet_outcome", on_delete=models.DO_NOTHING, help_text="")
	bet_outcome_details = models.ForeignKey(BetOutcomeDetail, on_delete=models.DO_NOTHING, related_name="selected_outcome_details", help_text="")
	selected = models.BooleanField(default=False)
	
	class Meta:
		db_table = "bet_selected_outcome"

	def __str__(self):
		return '{}'.format(self.bet_outcome_details.short_name)

class BetSelectionType(ChangesMixin, models.Model):
	id = models.AutoField(primary_key=True)
	bet_type = models.ForeignKey(BetType, related_name="bet_selection_type", on_delete=models.DO_NOTHING, help_text="")
	bet_selection_type_details = models.ForeignKey(BetSelectionTypeDetail, on_delete=models.DO_NOTHING, related_name="selection_type_details", help_text="")
	handicap = models.CharField(max_length=3, db_index=True, null=True, blank=True, choices=HANDICAP_OPTIONS, help_text="Handicap")
	selected = models.BooleanField(default=False)

	class Meta:
		db_table = "bet_selection_type"

	def __str__(self):
		return '{}'.format(self.bet_selection_type_details.short_name)