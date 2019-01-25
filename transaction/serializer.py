from datetime import datetime,tzinfo,timedelta
from rest_framework import serializers
from django.db.models import Sum
from .models import *
from partner.models import Partner, PartnerAccount
from django.db import transaction

class Zone(tzinfo):
    def __init__(self,offset,isdst,name):
        self.offset = offset
        self.isdst = isdst
        self.name = name
    def utcoffset(self, dt):
        return timedelta(hours=self.offset) + self.dst(dt)
    def dst(self, dt):
            return timedelta(hours=1) if self.isdst else timedelta(0)
    def tzname(self,dt):
         return self.name

class TransferSearchSerializer(serializers.ModelSerializer):

	class Meta:
		model = Transaction
		fields = ('transaction_id',)

	def to_representation(self, obj):
		balance = sum([bal.balance for bal in Balance.objects.filter(member=obj.member, date_created__lte=obj.date_created).order_by('-date_created')])

		final_balance = float(balance)

		if balance > 0:
			final_balance = (balance + obj.amount) if obj.transaction_type == 'deposit' else (balance - obj.amount)
		elif balance == 0:
			final_balance = float(balance)

		return {
			'id' : obj.transaction_id,
			'reference_no' : obj.internal_ref_no,
			'partner_reference_no' : obj.reference_no,
			'operator' : obj.member.partner_account.name,
			'member_code' : obj.member.member_code,
			'currency' : obj.currency,
			'transaction_type' : 'IN' if obj.transaction_type == 'deposit' else 'OUT',
			'transaction_date' : obj.date_created,
			'amount' : obj.amount,
			'status' : obj.status,
			'balance' : final_balance
		}

class TransferStatusSerializer(serializers.ModelSerializer):
	description = serializers.CharField(required=False)
	currency = serializers.CharField(required=False)
	amount = serializers.FloatField(required=False)

	class Meta:
		model = Transaction
		fields = ('transaction_id', 'transaction_type', 'operator_id', 'member',
					'description', 'currency', 'amount', 'reference_no', 'status',
					'date_created', 'date_last_edited')

	def to_representation(self, obj):

		return {
			'transaction_id' : obj.transaction_id,
			'transaction_type' : obj.transaction_type,
			'reference_no' : obj.reference_no,
			'operator_id' : obj.operator_id,
			'member_code' : obj.member.member_code,
			'currency' : obj.currency,
			'transaction_date' : obj.date_created,
			'amount' : obj.amount,
			'status' : obj.status,
			'member_code' : obj.member.member_code
		}

class TransactionSerializer(serializers.ModelSerializer):
	description = serializers.CharField(required=False)
	currency = serializers.CharField(required=False, default='RMB')
	amount = serializers.FloatField(required=True, min_value=1)
	member = serializers.CharField(required=True, max_length=255)
	operator_id = serializers.PrimaryKeyRelatedField(required=True, queryset=Partner.objects.all())
	transaction_type = serializers.ChoiceField(required=True, choices=TRANSACTION_TYPE_OPTION)

	class Meta:
		model = Transaction
		fields = ('transaction_id', 'transaction_type', 'operator_id', 'member',
					'description', 'currency', 'amount', 'reference_no',
					'date_created', 'date_last_edited')

	def validate_member(self, value: str) -> str:
		if not PartnerAccount.objects.filter(member_code=value).exists():
			raise serializers.ValidationError(
				'Invalid member_code: {0}'.format(value)
			)
		return value

	def to_representation(self, obj):
		return {
			'transaction_type' : obj.transaction_type,
			'operator_id' : obj.operator_id,
			'amount' : obj.amount,
			'currency' : obj.currency,
			'reference_no' : obj.reference_no,
			'balance_amount' : obj.balance_transaction.member.wallet_balance
		}

	@transaction.atomic
	def validate(self, data):
		operator_id = data.get("operator_id")

		member = PartnerAccount.objects.select_for_update().get(member_code=data.get("member"), partner_account=operator_id)
		currency = data.get("currency")
		description = data.get("description")
		transaction_type = data.get("transaction_type")
		amount = data.get("amount")

		if member.partner_account.id != operator_id.id:
			raise serializers.ValidationError({'member': 'Member doesn\'t exist in partner.'})

		if transaction_type == 'withdraw':
			balance = member.wallet_balance
			if amount > balance:
				raise serializers.ValidationError({'withdraw': 'Insufficient Funds.'})

		return data

	@transaction.atomic
	def create(self, data):
		# TODO: Let's do this db transaction inside Transaction model's save
		account =  PartnerAccount.objects.select_for_update().get(member_code=data.get('member'), partner_account=data.get("operator_id"))
		data.update({'member' : account, 'operator_id' : account.partner_account.pk})
		sid = transaction.savepoint()

		trans = Transaction.objects.create(**data)

		member = data.get("member")
		operator_id = data.get("operator_id")
		currency = data.get("currency")
		description = data.get("description")
		transaction_type = data.get("transaction_type")
		amount = data.get("amount")

		balance_param = {
			"transaction_id": trans,
			"member": member,
			"operator_id": operator_id,
			"currency": currency,
			"balance": amount if transaction_type == 'deposit' else amount * -1
		}

		balance = Balance.objects.create(**balance_param)

		if transaction_type == 'withdraw':
			if balance.member.wallet_balance < 0:
				transaction.savepoint_rollback(sid)
				raise serializers.ValidationError({'withdraw': 'Insufficient Funds.'})

		return trans

class PartnerBalanceSerializer(serializers.ModelSerializer):

	class Meta:
		model = PartnerAccount
		fields = ('id',)

	def to_representation(self, obj):
		member_transaction = obj.transaction_partner_account.filter(transaction_type='bet').last()
		last_bet_amount = None
		last_bet_datetime = None

		if member_transaction:
			last_bet_amount = member_transaction.amount
			last_bet_datetime = member_transaction.date_created

		return {
			'operator_id' : obj.partner_account.id,
			'member_id' : obj.member_code,
			'currency' : obj.partner_account.currency,
			'balance'  : obj.wallet_balance,
			'last_bet_datetime' : last_bet_datetime,
			'last_bet_amount' : last_bet_amount
		}

class BalanceSerializer(serializers.Serializer):
	member_id = serializers.CharField(source="member")
	operator = serializers.IntegerField(source="operator_id")
	currency_id = serializers.CharField(source="currency")
	balance = serializers.FloatField(source="balances")
