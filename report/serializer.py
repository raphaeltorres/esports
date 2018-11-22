from rest_framework import serializers
from django.db.models.functions import Lower
from django.core.exceptions import ObjectDoesNotExist
from partner.models import Partner, Bets
from competition.models import Event, Odds, ResultProcessing
from datetime import datetime
from cass.models import *
from math import floor
from datetime import datetime,tzinfo,timedelta
from cassandra.util import datetime_from_uuid1, uuid_from_time
from django.db import connection

class WagerEnquirySerializer(serializers.BaseSerializer):
    id = serializers.CharField(source="bet_id")

    def to_representation(self, obj):
    	data = []

    	counter = 0
    	event_ids = []
    	odd_id = []
    	events = []
    	odds = []

    	for rw in obj:
    		if rw['event_id'] not in event_ids:
    			event_ids.append(rw['event_id'])

    		if rw['odds_id'] not in odd_id:
    			odd_id.append(rw['odds_id'])

    	ids = ','.join(map(str, event_ids))
    	odd_ids = ','.join(map(str, odd_id))

    	if odd_ids:
    		query = """SELECT id,bet_type_name FROM competition_odds WHERE id IN ({})""" .format(odd_ids)
    		cursor = connection.cursor()
    		cursor.execute(query)
    		desc = cursor.description

    		for od in cursor.fetchall():
    			od_raw = dict(zip([col[0] for col in desc], od))
    			odds.append({
    				'odds_id' : od_raw.get('id'),
    				'bet_type_name' : od_raw.get('bet_type_name')
    			})

    	if ids:
    		sql = """SELECT id,name,event_date FROM event WHERE id IN ({})""" .format(ids)
    		event = connection.cursor()
    		event.execute(sql)
    		event_desc = event.description

    		for ev in event.fetchall():
    			raw = dict(zip([col[0] for col in event_desc], ev))
    			events.append({
    				'event_id' : raw.get('id'),
    				'event_name' : raw.get('name'),
    				'event_date' : raw.get('event_date')
    			})

    	for row in obj:
    		event_search = next((item for item in events if item["event_id"] == row['event_id']), False)
    		odds_search = next((item for item in odds if item["odds_id"] == row['odds_id']), False)
    		original_amount = round((row['bet_amount'] / row['exchange_rate']),2)
    		exchange_amount = round((original_amount * row['exchange_rate']),2)
    		stakef = original_amount
    		stakel = exchange_amount
    		status = row['status'] 

    		if row['result']:
    			settlement = row['result']

    			if settlement == 'win':
    				winlossf = round((row['winnings'] / row['exchange_rate']),2)
    				winlossl = round(row['winnings'],2)

    			elif settlement == 'loss':
    				winlossf = original_amount
    				winlossl = exchange_amount

    			elif settlement == 'draw':
    				winlossf = 0
    				winlossl = 0
    		else:
    			settlement = 'pending settlement'
    			winlossf = None
    			winlossl = None
    		
    		counter = counter + 1

    		if status == 'cancelled':
    			settlement = status

    		settlement_date = str(row['settlement_date_created'].isoformat() + 'Z') if row['settlement_date_created'] else row['settlement_date_created']

    		combo_odds = None 
    		combo_amount = None

    		if row['combo_status']:
    			combo_odds = round(row['combo_odds'],2)
    			combo_amount = row['combo_amount']

    		data.append({
    			'id' : counter,
    			'bet_id' : row['id'],
				'partner' : row['partner_name'],
				'member_code' : row['member_code'],
				'ip_address' : row['ip_address'],
				'event_name' : event_search['event_name'],
				'competition_name' :row['competition_name'],
				'game_type_name' : row['game_type_name'],
				'stake-f' : stakef,
				'stake-l' : '{} {}'.format(stakel, row['currency']),
				'earnings-f' : winlossf,
				'earnings-l' : '{} {}'.format(winlossl, row['currency']) if  winlossl else winlossl,
				'datetime' : str(row['date_created'].isoformat() + 'Z') ,
				'settlement_date' : settlement_date,
				'result' : settlement,
				'game_market_name' : row['game_market_name'],
				'competition_short_name' : row['competition_short_name'],
				'bet_selection' : row['bet_selection_type'],
				'bet_type_name' : odds_search['bet_type_name'],
				'country' : row['country'],
				'handicap_value': row['handicap'],
				'event_id' : row['event_id'],
				'event_start_date' : str(event_search['event_date'].isoformat() + 'Z'),
				'cancel_datetime' : row['cancel_date'].isoformat() + 'Z' if row['cancel_date'] else None,
				'odds' :  round(row['odds'],2),
				'euro_odds' : round(row['other_odds'],2),
				'combo_id' : row['id'],
				'combo_odds' : combo_odds,
				'combo_amount' : combo_amount,
				'combo' : row['combo_status']
			})

    	return sorted(data, key=lambda k: k['datetime'], reverse=True) 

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
		confirmed_amount = 0
		cancelled_amount = 0
		cancel_wager = 0
		confirm_wager = 0
		company_win_loss = []

		request = self.context.get('request')
		from_date = request.query_params.get('from_date')
		to_date = request.query_params.get('to_date')
		status = request.query_params.get('status')
		eventid = request.query_params.get('event_id')

		if eventid:
			try:
				int(eventid)
			except ValueError:
				raise serializers.ValidationError({'errors': 'Event id is invalid.'})

		if from_date and to_date:
			start_date = datetime.strptime('{} 00:00:00'.format(from_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
			end_date = datetime.strptime('{} 23:59:59'.format(to_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
			bets = BetPlacement.objects.filter(settlement_date_created__gte=start_date, settlement_date_created__lte=end_date).allow_filtering()	
		else:
			bets = BetPlacement.objects.all()

		if eventid:
			bets = bets.filter(event_id=eventid).allow_filtering()
			
		if status:
			if status =='all':
				pass
			elif status == 'settled':
				account_bets = account_bets.filter(status__in=['settled']).allow_filtering()
			elif status == 'unsettle':
				account_bets = account_bets.filter(status__in=['confirmed']).allow_filtering()

		for row in obj.partner_accounts.all():
			account_bets = bets.filter(partner_account=row.id).allow_filtering()

			cancelled = account_bets.filter(status='cancelled')
			confirmed = account_bets.filter(status='confirmed')
			settled = account_bets.filter(status='settled')
			user_win = account_bets.filter(result='win').values_list('winnings', flat=True)
			user_loss = account_bets.filter(result='loss').values_list('bet_amount', flat=True)
			
			cancelled_bets = list(cancelled.values_list('bet_amount', flat=True))
			confirmed_bets = list(confirmed.values_list('bet_amount', flat=True))
			settled_bets = list(settled.values_list('bet_amount', flat=True))
			
			if cancelled_bets:
				cancelled_amount = cancelled_amount + sum(cancelled_bets)
				cancel_wager = cancel_wager + len(cancelled_bets)
		
			if confirmed_bets:
				confirmed_amount = confirmed_amount + sum(confirmed_bets)
				confirm_wager = confirm_wager + len(confirmed_bets)

			if settled_bets:
				confirmed_amount = confirmed_amount + sum(settled_bets)
				confirm_wager = confirm_wager + len(settled_bets)

			total_bet_amount = [*confirmed_bets, *settled_bets]
			company_win_loss.append(sum(list(user_win))-sum(total_bet_amount))
			
		return { 
			'id' : obj.id,
			'partner_code' : obj.partner_code,
			'cancel_amount' : cancelled_amount,
			'cancel_wager' : cancel_wager,
			'confirm_amount' : confirmed_amount,
			'confirm_wager' : confirm_wager,
			'company_win_loss' : sum(company_win_loss)
		}