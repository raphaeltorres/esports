from rest_framework import serializers
from django.db.models.functions import Lower
from django.core.exceptions import ObjectDoesNotExist
from partner.models import Partner, Bets
from competition.models import Odds, ResultProcessing
from datetime import datetime

class WagerEnquirySerializer(serializers.ModelSerializer):

	class Meta:
		model = Bets
		fields = ('bet_id',)

	def to_representation(self, obj):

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
			'event_name' : obj.odds_id.event.name,
			'competition_name' : obj.odds_id.event.competition.name,
			'game_type_name' : obj.odds_id.event.competition.game_type.name,
			'stake-f' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
			'stake-l' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
			'winloss-f' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
			'winloss-l' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
			'datetime' : obj.date_created.strftime("%m/%d/%Y %H:%M:%S"),
			'result' : settlement,
			'game_market_name' : obj.odds_id.game_market_name,
			'competition_short_name' : obj.odds_id.event.competition.short_name,
			'bet_selection': obj.bet_selection_type,
			'country' : obj.country,
			'odds' : obj.odds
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
		company_win_loss = []

		request = self.context.get('request')
		from_date = request.query_params.get('from_date')
		to_date = request.query_params.get('to_date')
		status = request.query_params.get('status')

		for row in obj.partner_accounts.all():

			confirm = []
			cancel = []
			user_win = []
			user_loss = []
			bets_details = []

			account_bets = row.account_bets.all()

			if from_date and to_date:
				start_date = datetime.strptime('{} 00:00:00'.format(from_date), '%Y-%m-%d %H:%M:%S')
				end_date = datetime.strptime('{} 23:59:59'.format(to_date), '%Y-%m-%d %H:%M:%S') 
				# account_bets_query = row.account_bets.filter(date_created__gte=start_date, date_created__lte=end_date)
				account_bets = account_bets.filter(date_created__range=[start_date, end_date])

			if status:
				if status =='all':
					account_bets = account_bets.filter(status__in=['confirmed','settled','cancelled'])
				elif status == 'settled':
					account_bets = account_bets.filter(status='settled')
				elif status == 'unsettle': 
					account_bets = account_bets.filter(status='confirmed')

			for bets in account_bets:

				if bets.status == 'confirmed' or bets.status == 'settled':
					confirm.append(float(bets.bet_amount))
					confirmed_amount.append(float(bets.bet_amount))
				elif bets.status == 'cancelled':
					cancel.append(bets.bet_amount)
					cancelled_amount.append(float(bets.bet_amount))

				# odds = Odds.objects.get(pk=bets.odds_id)
				game_type_name = bets.odds_id.event.competition.game_type.name
				event_id = bets.odds_id.event.id
				event_name = bets.odds_id.event.name

				try:
					settlement = bets.bet_settlement.result
					if settlement == 'win':
						user_win.append(float(bets.bet_amount))
					elif settlement == 'loss':
						user_loss.append(-float(bets.bet_amount))
				except ObjectDoesNotExist:
					settlement = 'pending settlement'

				if bets.status == 'settled':
					settlement = 'settled'
				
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
					'game_market_name' : bets.odds_id.game_market_name,
					'competition_short_name' : bets.odds_id.event.competition.short_name,
					'bet_selection': bets.bet_selection_type,
					'ip_address' : bets.ip_address,
					'country' : bets.country, 
					'odds' : bets.odds
				})

			confirm_wager = len(confirm)
			cancel_wager = len(cancel)
			confirm_amount = sum(confirm)
			cancel_amount = sum(cancel)
			user_win_loss = sum(user_win) + sum(user_loss)
			company_win_loss.append(user_win_loss)

			account = {
				'id' : row.id,
				'user' :  row.member_code,
				'confirm_amount' : confirm_amount,
				'confirm_wager' : confirm_wager,
				'cancel_amount' : cancel_amount,
				'cancel_wager' : cancel_wager,
				'company_win_loss' : user_win_loss,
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
			'company_win_loss' : -sum(company_win_loss)
		}