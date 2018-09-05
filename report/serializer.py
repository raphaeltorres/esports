from rest_framework import serializers
from django.db.models.functions import Lower
from django.core.exceptions import ObjectDoesNotExist
from partner.models import Partner, Bets
from competition.models import Odds, ResultProcessing
from datetime import datetime
from cass.models import *
from math import floor
from datetime import datetime,tzinfo,timedelta

class WagerEnquirySerializer(serializers.BaseSerializer):
    id = serializers.CharField(source="bet_id")

    def to_representation(self, obj):
    	data = []

    	counter = 1

    	for row in obj:
    		original_amount = round((row['bet_amount'] / row['exchange_rate']),2)
    		exchange_amount = round((original_amount * row['exchange_rate']),2)

    		if row['result']:
    			settlement = row['result']
    			stakef = original_amount
    			stakel = exchange_amount
    			
    			if settlement == 'win':
    				winlossf = round((row['winnings'] / row['exchange_rate']),2)
    				winlossl = row['winnings']

    			elif settlement == 'loss':
    				winlossf = original_amount
    				winlossl = exchange_amount
    			else:
    				settlement = 'pending settlement'
    				winlossf = None
    				winlossl = None

    		data.append({
    			'id' : counter,
    			'bet_id' : row['id'],
				'partner' : row['partner_name'],
				'member_code' : row['member_code'],
				'ip_address' : row['ip_address'],
				'event_name' : row['event_name'],
				'competition_name' :row['competition_name'],
				'game_type_name' : row['game_type_name'],
				'stake-f' : stakef,
				'stake-l' : '{} {}'.format(stakel, row['currency']),
				'earnings-f' : winlossf,
				'earnings-l' : '{} {}'.format(winlossl, row['currency']),
				'datetime' : row['date_created'],
				'result' : row['result'] if row['result'] else 'pending settlement',
				'game_market_name' : row['game_market_name'],
				'competition_short_name' : row['competition_short_name'],
				'bet_selection' : row['bet_selection_type'],
				'country' : row['country'],
				'handicap_value': row['handicap'],
				'odds' :  round(row['odds'],2)
			})
    	counter = counter + 1
    	return data

class WagerEnquirySerializer2(serializers.ModelSerializer):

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
			'datetime' : obj.date_created,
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

			account_bets = BetPlacement.filter(partner_account=row.id)

			if from_date and to_date:
				start_date = datetime.datetime.strptime('{} 00:00:00'.format(from_date), '%Y-%m-%d %H:%M:%S')
				end_date = datetime.datetime.strptime('{} 23:59:59'.format(to_date), '%Y-%m-%d %H:%M:%S') 
				account_bets = account_bets.filter(date_created__gte=start_date, date_created__lte=end_date).allow_filtering()

			if status:
				if status =='all':
					pass
				elif status == 'settled':
					account_bets = account_bets.filter(status__in=['settled']).allow_filtering()
				elif status == 'unsettle': 
					account_bets = account_bets.filter(status__in=['confirmed']).allow_filtering()

			for bets in account_bets:

				if bets.status == 'confirmed' or bets.status == 'settled':
					confirm.append(float(bets.bet_amount))
					confirmed_amount.append(float(bets.bet_amount))
				elif bets.status == 'cancelled':
					cancel.append(bets.bet_amount)
					cancelled_amount.append(float(bets.bet_amount))

				game_type_name = bets.game_type_name
				event_id = bets.event_id
				event_name = bets.event_name
				original_amount = round((bets.bet_amount / bets.exchange_rate),2)
				exchange_amount = round((original_amount * bets.exchange_rate),2)
				odds = bets.odds

				if bets.result:
					settlement = bets.result
			
					if bets.result == 'win':
						user_win.append(float(bets.bet_amount))
						stakef = original_amount
						stakel = exchange_amount
						winlossf = round((bets.winnings / bets.exchange_rate),2)
						winlossl = bets.winnings
						
					elif settlement == 'loss':
						user_loss.append(-float(bets.bet_amount))
						stakef = original_amount
						stakel = exchange_amount
						winlossf = original_amount
						winlossl = exchange_amount
				else:
					settlement = 'pending settlement'
					stakef = original_amount
					stakel = exchange_amount
					winlossf = None
					winlossl = None
				
				bets_details.append({
					'bet_id': str(bets.id),
					'bet_datetime': str(bets.date_created.isoformat() + 'Z'),
					'game_type_name': game_type_name,
					'event_id': event_id,
					'event_name': event_name,
					'result': settlement,
					'stake-f' : stakef,
					'stake-l' : '{} {}'.format(stakel, bets.currency),
					'winloss-f' : winlossf,
					'winloss-l' : '{} {}'.format(winlossl, bets.currency) ,
					'datetime' : str(bets.date_created.isoformat() + 'Z'),
					'game_market_name' : bets.game_market_name,
					'competition_short_name' : bets.competition_short_name,
					'bet_selection': bets.bet_selection_type,
					'ip_address' : bets.ip_address,
					'country' : bets.country, 
					'odds' : round(bets.odds,2),
					'exchange_rate' : round(bets.exchange_rate,2)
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