import uuid, datetime, re, math, time
from cassandra.util import uuid_from_time, datetime_from_uuid1
from cassandra.cqlengine import columns
from cassandra.cqlengine.models import Model
from transaction.models import *
from partner.models import PartnerAccount
from competition.models import Odds
from cassandra.util import datetime_from_uuid1, uuid_from_time
from django_currentuser.db.models import CurrentUserField
import json

BET_OPTION_STATUS = (
    ('confirmed','confirmed'),
    ('cancelled','cancelled'),
    ('settled','settled')
)

class CassAuditLogs(Model):
	__table_name__ = 'audit_logs'

	id = columns.UUID(primary_key=True, default=uuid.uuid4)
	activity = columns.Text(required=True, max_length=200)
	activity_type = columns.Text(required=False, max_length=50)
	activity_data = columns.Text(required=False)
	user = columns.Text(required=False)
	date_created = columns.DateTime(default=datetime.datetime.now(), primary_key=True, index=True, clustering_order="DESC")

	def esport_audit_logs(name, action, activity, activity_type, activity_data, username):
		audit = CassAuditLogs()
		audit.activity = '{} {} {}'.format(action, activity, name)
		audit.activity_type = activity_type
		audit.activity_data = json.dumps(activity_data)
		audit.user = username
		audit.date_created = datetime.datetime.now()
		audit.save()

		return audit

class CassAuditChanges(Model):
	__table_name__ = 'audit_changes'

	id = columns.UUID(primary_key=True, default=uuid.uuid4)
	audit_id = columns.UUID(required=True, primary_key=True, index=True, clustering_order="ASC")
	field_name = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	old_value = columns.Text(required=True)
	new_value = columns.Text(required=False)
	date_created = columns.DateTime(default=datetime.datetime.now(), primary_key=True, index=True, clustering_order="DESC")

	def data_changes(audit_id, field_name, old_value, new_value):
		audit_changes = CassAuditChanges(
			audit_id=audit_id,
			field_name=field_name,
			old_value=str(old_value),
			new_value=str(new_value))
		
		audit_changes.save()

		return audit_changes

class BetBack(Model):
	__table_name__ = 'bets_back'
	
	id = columns.UUID(primary_key=True, default=uuid.uuid4)
	bet_selection_type = columns.Text(required=True)
	ip_address = columns.Text(required=True, primary_key=True, clustering_order="ASC")
	country = columns.Text(required=True, max_length=2, primary_key=True, clustering_order="ASC")
	bet_amount = columns.Float(required=True)
	odds = columns.Float(required=True)
	
	other_odds = columns.Float(required=False)
	exchange_rate = columns.Float(required=False, default=1)
	odds_style = columns.Text(required=False, default="euro")

	event_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	competition_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	game_type_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	partner_name = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	game_market_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	competition_short_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")

	partner_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	member_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	member_remarks = columns.Text(required=False)
	account_category_name = columns.Text(required=False) 
	account_category_color_code = columns.Text(required=False)

	result = columns.Text(required=False)
	currency = columns.Text(required=False, default="RMB")
	winnings = columns.Float(required=True)
	
	partner_account = columns.Integer(index=True)
	odds_id = columns.Integer(required=True, index=True)
	partner_id = columns.Integer(primary_key=True, index=True)
	game_type_id = columns.Integer(primary_key=True, index=True)
	event_id = columns.Integer(required=True, index=True)

	member_status = columns.Text(required=False)
	handicap = columns.Float(required=False)
	status = columns.Text(required=True, index=True)
	settlement_date_created = columns.DateTime()
	date_created  = columns.DateTime(default=datetime.datetime.now(), primary_key=True, index=True, clustering_order="DESC")
	created_at = columns.TimeUUID(default=uuid_from_time(time.time()+28800))


class BetsTotalNumber(Model):
	__table_name__ = 'bets_total_number'

	id = columns.UUID(primary_key=True, default=uuid.uuid4)
	odds_id = columns.Integer(required=True, index=True)
	bet_selection_type = columns.Text(required=True)
	total_bets = columns.Float(required=False, default=0)
	numbers_bets = columns.Float(required=False, default=0)

	def update_totals(self, bet_amount):
		self.total_bets = self.total_bets + bet_amount
		self.numbers_bets = self.numbers_bets + 1
		self.save()

	def deduct_totals(self, bet_amount):
		self.total_bets = self.total_bets - bet_amount
		self.numbers_bets = self.numbers_bets - 1
		self.save()

class BetPlacement(Model):
	__table_name__ = 'bets'
	
	id = columns.UUID(primary_key=True, default=uuid.uuid4)
	bet_selection_type = columns.Text(required=True)
	ip_address = columns.Text(required=True, primary_key=True, clustering_order="ASC")
	country = columns.Text(required=True, max_length=2, primary_key=True, clustering_order="ASC")
	bet_amount = columns.Float(required=True)
	odds = columns.Float(required=True)
	
	other_odds = columns.Float(required=False)
	exchange_rate = columns.Float(required=False, default=1)
	odds_style = columns.Text(required=False, default="euro")

	event_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	competition_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	game_type_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	partner_name = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	game_market_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	competition_short_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")

	partner_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	member_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	member_remarks = columns.Text(required=False)
	account_category_name = columns.Text(required=False) 
	account_category_color_code = columns.Text(required=False)

	result = columns.Text(required=False)
	currency = columns.Text(required=False, default="RMB")
	winnings = columns.Float(required=True)
	
	partner_account = columns.Integer(index=True)
	odds_id = columns.Integer(required=True, index=True)
	partner_id = columns.Integer(primary_key=True, index=True)
	game_type_id = columns.Integer(primary_key=True, index=True)
	event_id = columns.Integer(required=True, index=True)

	member_status = columns.Text(required=False)
	handicap = columns.Float(required=False)
	status = columns.Text(required=True, index=True)
	settlement_date_created = columns.DateTime()
	date_created  = columns.DateTime(default=datetime.datetime.now(), primary_key=True, index=True, clustering_order="DESC")
	created_at = columns.TimeUUID(default=uuid_from_time(time.time()+28800))

	__original_status = None
	
	@property
	def euro_odds(self):
		euro = (1+(1/abs(self.odds)))*100/100 if self.odds < 0 else ((1+self.odds)*100)/100
		return math.floor(euro*100)/100

	@property
	def potential_winning(self, other_odds):
		potential_winning = 0

		potential_winning = math.floor(float(self.bet_amount) * float(self.other_odds))*100/100

		return potential_winning

	@property
	def return_balance(self):
		partner_account = PartnerAccount.objects.get(pk=self.partner_account)

		transaction = Transaction.objects.create(**{
			'operator_id' : partner_account.partner_account.id,
			'member' : partner_account,
			'transaction_type' : 'cancel',
			'description' : 'Cancel Bet',
            'currency' : 'RMB',
            'amount' : self.bet_amount,
            'reference_no' : self.id,
            'odd' : Odds.objects.get(pk=self.odds_id)
        })

		balance = Balance.objects.create(**{
			"transaction_id": transaction,
			"member": partner_account,
        	"operator_id": partner_account.partner_account.id,
        	"currency": 'RMB',
        	"balance": self.bet_amount})

		print('return cancelled bets')

	def deduct_wallet(self, partner_account, odds):
		transaction = Transaction.objects.create(**{
			'operator_id' : partner_account.partner_account.id,
			'member' : partner_account,
			'transaction_type' : 'bet',
			'description' : 'Bet placement',
            'currency' : 'RMB',
            'amount' : self.bet_amount,
            'reference_no' : self.id,
            'odd' : odds
        })
		
		balance = Balance.objects.create(** {
			"transaction_id": transaction,
			"member": partner_account,
        	"operator_id": partner_account.partner_account.id,
        	"currency": 'RMB',
        	"balance": self.bet_amount * -1})

		print('deduct_post_save')

	def __init__(self, *args, **kwargs):
		super(BetPlacement, self).__init__(*args, **kwargs)
		self.__original_status = self.status

	def save(self, *args, **kwargs):
		super(BetPlacement, self).save(*args, **kwargs)
		self.__original_status = self.status


