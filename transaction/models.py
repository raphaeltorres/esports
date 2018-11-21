from django.db import models
from competition.models import Odds
import uuid

STATUS_OPTIONS = (
    ('success', 'success'),
    ('failed', 'failed'),
    ('ongoing', 'ongoing'),
    ('cancelled', 'cancelled')
)

TRANSACTION_TYPE_OPTION = (
    ('withdraw', 'withdraw'),
    ('deposit', 'deposit'),
    ('bet', 'bet'),
    ('cancel','cancel'),
    ('win', 'win'),
    ('unsettle','unsettle')
)

class Transaction(models.Model):
	transaction_id = models.AutoField(primary_key=True)
	odd = models.ForeignKey(Odds, db_index=True, on_delete=models.CASCADE, related_name="odd_transaction", null=True, blank=True, help_text="Odds Transaction")
	bet = models.ForeignKey('partner.Bets', db_index=True, on_delete=models.CASCADE, related_name="bet_transaction", null=True, blank=True, help_text="Bet Transaction")
	internal_ref_no = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
	transaction_type = models.CharField(max_length=50, choices=TRANSACTION_TYPE_OPTION, help_text="Transaction type")
	operator_id = models.CharField(max_length=50, help_text="Operator ID")
	member = models.ForeignKey('partner.PartnerAccount', on_delete=models.CASCADE, related_name="transaction_partner_account", help_text="")
	description = models.CharField(max_length=255, help_text="")
	currency = models.CharField(max_length=10, help_text="")
	amount = models.FloatField(default=0.0, help_text="")
	reference_no = models.CharField(max_length=50, help_text="")
	status = models.CharField(max_length=50, choices=STATUS_OPTIONS, help_text="Transaction status", default="success")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, help_text="Date the record was last edited.")

	class Meta:
		db_table = "transaction"
		get_latest_by = 'date_created'
		ordering = ['transaction_id']

	def __str__(self):
		return '{}: {}'.format(self.transaction_id, self.member)


class TransactionDeleted(models.Model):
	id = models.AutoField(primary_key=True)
	odd = models.ForeignKey(Odds, db_index=True, on_delete=models.CASCADE, related_name="odd_transaction_deleted", null=True, blank=True, help_text="Odds Transaction")
	bet = models.ForeignKey('partner.Bets', db_index=True, on_delete=models.CASCADE, related_name="bet_transaction_deleted", null=True, blank=True, help_text="Bet Transaction")
	internal_ref_no = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
	transaction_type = models.CharField(max_length=50, choices=TRANSACTION_TYPE_OPTION, help_text="Transaction type")
	operator_id = models.CharField(max_length=50, help_text="Operator ID")
	member = models.ForeignKey('partner.PartnerAccount', on_delete=models.CASCADE, related_name="member_deleted", help_text="")
	description = models.CharField(max_length=255, help_text="")
	currency = models.CharField(max_length=10, help_text="")
	amount = models.FloatField(default=0.0, help_text="")
	reference_no = models.CharField(max_length=50, help_text="")
	status = models.CharField(max_length=50, choices=STATUS_OPTIONS, help_text="Transaction status", default="success")
	date_created = models.DateTimeField(help_text="Date the record was created")
	date_last_edited = models.DateTimeField(help_text="Date the record was last edited.")
	unsettle_datetime = models.DateTimeField(null=True, blank=True, help_text="Unsettlement date time.")

	class Meta:
		db_table = "transaction_deleted"
		get_latest_by = 'date_created'
		ordering = ['id']

	def __str__(self):
		return '{}: {}'.format(self.id, self.member)

class Balance(models.Model):
	id = models.AutoField(primary_key=True)
	member = models.ForeignKey('partner.PartnerAccount', db_index=True, on_delete=models.CASCADE, related_name="balance_partner_account", help_text="")
	transaction_id = models.OneToOneField(Transaction, db_index=True, on_delete=models.CASCADE, related_name="balance_transaction", help_text="")
	operator_id = models.CharField(max_length=50, help_text="Operator ID")
	description = models.CharField(max_length=255, help_text="")
	currency = models.CharField(max_length=10, help_text="")
	balance = models.FloatField(default=0.0, help_text="")
	date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
	date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, help_text="Date the record was last edited.")

	class Meta:
		db_table = "transaction_balance"
		get_latest_by = 'date_created'
		ordering = ['id']

	def __str__(self):
		return '{}: {}'.format(self.id, self.member)
