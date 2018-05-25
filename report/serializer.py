from rest_framework import serializers
from django.db.models.functions import Lower
from django.core.exceptions import ObjectDoesNotExist
from partner.models import Partner
from competition.models import Odds

class InstantBetSerializer(serializers.ModelSerializer):

	class Meta:
		model = Partner
		fields = ('id','name', 'partner_code', 'url', 'currency', 'royalty_settings', 'status')

class WagerReportSerializer(serializers.ModelSerializer):

	class Meta:
		model = Partner
		fields = ('id','name', 'partner_code', 'url', 'currency', 'royalty_settings', 'status')

	def to_representation(self, obj):
		partner_accounts = []
		confirmed_amount = []
		cancelled_amount = []

		for row in obj.partner_accounts.all():

			confirm = []
			cancel = []

			for bets in row.account_bets.all():
				if bets.status == 'confirmed':
					confirm.append(bets.bet_amount)
					confirmed_amount.append(bets.bet_amount)
				elif bets.status == 'cancelled':
					cancel.append(bets.bet_amount)
					cancelled_amount.append(bets.bet_amount)

			confirm_wager = len(confirm)
			cancel_wager = len(cancel)
			confirm_amount = sum(confirm)
			cancel_amount = sum(cancel)

			account = {
				'id' : row.id,
				'user' :  row.member_code,
				'confirm_amount' : confirm_amount,
				'confirm_wager' : confirm_wager,
				'cancel_amount' : cancel_amount,
				'cancel_wager' : cancel_wager
			}

			partner_accounts.append(account)

		return { 
			'id' : obj.id,
			'partner_code' : obj.partner_code,
			'accounts' : partner_accounts,
			'confirm_amount' : sum(confirmed_amount),
			'cancel_amount' : sum(cancelled_amount),
			'confirm_wager' : len(confirmed_amount),
			'cancel_wager' : len(cancelled_amount)
		}