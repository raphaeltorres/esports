from rest_framework import serializers
from django.db.models.functions import Lower
from django.core.exceptions import ObjectDoesNotExist
from partner.models import Partner, Bets
from competition.models import Odds, ResultProcessing


class WagerEnquirySerializer(serializers.ModelSerializer):

	class Meta:
		model = Bets
		fields = ('bet_id',)

	def to_representation(self, obj):
		odds = Odds.objects.get(pk=obj.odds_id)

		try:
			settlement = obj.bet_settlement.result
		except ObjectDoesNotExist:
			settlement = 'pending settlement'

		return {
			'id' : obj.bet_id.id,
			'bet_id' : obj.bet_id.hashid,
			'partner' : obj.partner_account.partner_account.name,
			'member_code' : obj.partner_account.member_code,
			'ip_address' : obj.ip_address,
			'event_name' : odds.event.name,
			'competition_name' : odds.event.competition.name,
			'game_type_name' : odds.event.competition.game_type.name,
			'stake-f' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
			'stake-l' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
			'winloss-f' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
			'winloss-l' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
			'datetime' : obj.date_created.strftime("%m/%d/%Y %H:%M:%S"),
			'result' : settlement
		}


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
		company_win = []
		company_loss = []

		for row in obj.partner_accounts.all():

			confirm = []
			cancel = []
			user_win = []
			user_loss = []
			bets_details = []

			for bets in row.account_bets.all():
				rp = ResultProcessing.objects.filter(result__contains=[{'odds_id' : bets.odds_id, 'value' : bets.bet_selection_type }])
				
				if rp.count() >= 1:
					user_win.append(bets.bet_amount)
					company_win.append(bets.bet_amount)
				else:
					company_loss.append(bets.bet_amount)
					user_loss.append(bets.bet_amount)

				if bets.status == 'confirmed':
					confirm.append(bets.bet_amount)
					confirmed_amount.append(bets.bet_amount)
				elif bets.status == 'cancelled':
					cancel.append(bets.bet_amount)
					cancelled_amount.append(bets.bet_amount)

				odds = Odds.objects.get(pk=bets.odds_id)
				game_type_name = odds.event.competition.game_type.name
				event_id = odds.event.id
				event_name = odds.event.name

				try:
					settlement = bets.bet_settlement.result
				except ObjectDoesNotExist:
					settlement = 'pending settlement'
				
				bets_details.append({
					'bet_id': str(bets.bet_id),
					'bet_datetime': bets.date_created,
					'game_type_name': game_type_name,
					'event_id': event_id,
					'event_name': event_name,
					'result':   settlement,
					'stake-f' : '{} {}'.format(bets.bet_amount, bets.partner_account.partner_account.currency),
					'stake-l' : '{} {}'.format(bets.bet_amount, bets.partner_account.partner_account.currency),
					'winloss-f' : '{} {}'.format(bets.bet_amount, bets.partner_account.partner_account.currency),
					'winloss-l' : '{} {}'.format(bets.bet_amount, bets.partner_account.partner_account.currency),
					'datetime' : bets.date_created.strftime("%m/%d/%Y %H:%M:%S"),
				})

			confirm_wager = len(confirm)
			cancel_wager = len(cancel)
			confirm_amount = sum(confirm)
			cancel_amount = sum(cancel)
			win = sum(user_win)
			loss = sum(user_loss)
			


			account = {
				'id' : row.id,
				'user' :  row.member_code,
				'confirm_amount' : confirm_amount,
				'confirm_wager' : confirm_wager,
				'cancel_amount' : cancel_amount,
				'cancel_wager' : cancel_wager,
				'user_win' : win,
				'user_loss' : loss,
				'bets_details': bets_details
			}

			partner_accounts.append(account)

		return { 
			'id' : obj.id,
			'partner_code' : obj.partner_code,
			'accounts' : partner_accounts,
			'confirm_amount' : sum(confirmed_amount),
			'cancel_amount' : sum(cancelled_amount),
			'confirm_wager' : len(confirmed_amount),
			'cancel_wager' : len(cancelled_amount),
			'company_win' : sum(company_win)
		}