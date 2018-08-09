import uuid, datetime
from cassandra.util import uuid_from_time, datetime_from_uuid1
from cassandra.cqlengine import columns
from cassandra.cqlengine.models import Model
from transaction.models import *

BET_OPTION_STATUS = (
    ('confirmed','confirmed'),
    ('cancelled','cancelled'),
    ('settled','settled')
)

class BetPlacement(Model):
	__table_name__ = 'bets'
	id = columns.UUID(primary_key=True, default=uuid.uuid4)
	# bet_id = columns.TimeUUID(primary_key=True,clustering_order='DESC', default=uuid_from_time(datetime.datetime.now()))
	bet_selection_type = columns.Text(required=True)
	partner_account = columns.Integer()
	event_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	competition_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	game_type_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
	partner_name = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	partner_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	member_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
	member_remarks = columns.Text(required=False)
	member_status = columns.Text(required=False)
	account_category_name = columns.Text(required=False) 
	account_category_color_code = columns.Text(required=False)
	ip_address = columns.Text(required=True, primary_key=True, clustering_order="ASC")
	country = columns.Text(required=True, max_length=2, primary_key=True, clustering_order="ASC")
	odds_id = columns.Integer(required=True)
	odds = columns.Float(required=True)
	bet_amount = columns.Float(required=True)
	status = columns.Text(required=True, index=True)
	result = columns.Text(required=False)
	currency = columns.Text(required=False, default="RMB")
	winnings = columns.Float(required=True)
	settlement_date_created = columns.DateTime()
	date_created  = columns.DateTime(default=datetime.datetime.now(), primary_key=True, index=True, clustering_order="DESC")
	
	__original_status = None
	
	@property
	def potential_winning(self):
		potential_winning = 0

		if self.odds > 0:
			potential_winning = (float(self.bet_amount) * float(self.odds))

		if self.odds < 0:
			potential_winning = round(abs(float(self.bet_amount) / float(self.odds)),2)
		return potential_winning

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


