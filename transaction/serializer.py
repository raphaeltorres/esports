from rest_framework import serializers
from django.db.models import Sum
from .models import *


class TransactionSerializer(serializers.ModelSerializer):
	description = serializers.CharField(required=False)
	currency = serializers.CharField(required=False)
	amount = serializers.FloatField(required=True)

	class Meta:
		model = Transaction
		fields = ('transaction_id', 'transaction_type', 'operator_id', 'member',
					'description', 'currency', 'amount', 'reference_no', 'reference_no', 
					'date_created', 'date_last_edited')

	def validate(self, data):
		member = data.get("member")
		operator_id = data.get("operator_id")
		currency = data.get("currency", "gameGold")
		description = data.get("description")
		transaction_type = data.get("transaction_type")
		amount = data.get("amount")

		if transaction_type == 'withdraw':

			balance_sum = Balance.objects.filter(member=member).annotate(balance_sum=Sum('balance')).values('balance_sum')
			for x in balance_sum:
				balance = x.get('balance_sum')

			if amount > balance:
				raise serializers.ValidationError({'Withdraw': 'Insufficient Funds.'})

		return data

	def create(self, data):
		transaction = Transaction.objects.create(**data)

		member = data.get("member")
		operator_id = data.get("operator_id")
		currency = data.get("currency", "gameGold")
		description = data.get("description")
		transaction_type = data.get("transaction_type")
		amount = data.get("amount")
		
		if transaction_type == 'deposit':
			bal_amount = amount
		
		if transaction_type == 'withdraw':
			bal_amount = amount * -1

		balance_param = {
			"transaction_id": transaction,
			"member": member,
			"operator_id": operator_id,
			"currency": currency,
			"balance": bal_amount
		}
		balance = Balance.objects.create(**balance_param)

		return data

class BalanceSerializer(serializers.Serializer):
	member_id = serializers.IntegerField(source="member")
	operator = serializers.CharField(source="operator_id")
	currency_id = serializers.CharField(source="currency")
	balance = serializers.FloatField(source="balances")


# class BalanceSerializer(serializers.ModelSerializer):
# 	description = serializers.CharField(required=False)
# 	currency = serializers.CharField(required=False)
# 	balance = serializers.FloatField(required=True)

# 	class Meta:
# 		model = Balance
# 		fields = ('id', 'member', 'operator_id', 'description', 'currency',
# 					'balance', 'date_created', 'date_last_edited')

	# def to_representation(self, obj):
	# 	print(obj.member)