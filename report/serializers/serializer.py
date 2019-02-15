import json
from typing import Any, Dict, List
from datetime import datetime, tzinfo, timedelta
from math import floor

from cassandra.util import datetime_from_uuid1, uuid_from_time
from django.core.exceptions import ObjectDoesNotExist
from django.db import connection
from django.db.models.functions import Lower
from rest_framework import serializers

from cass.models import *
from competition.models import Event, Odds, ResultProcessing
from partner.models import Partner, Bets


class WagerEnquirySerializer(serializers.BaseSerializer):
    id = serializers.CharField(source="bet_id")

    def to_representation(self, obj):
        request = self.context['request']
        q_bet_type = request.query_params.get('bet_type')
        data = []

        counter = 0
        event_ids = []
        odd_id = []
        events = {}
        odds = {}

        if len(obj) > 0:
            event_ids = obj[-1]['event_ids']
            odd_id = obj[-1]['odds_ids']

        ids = ','.join(map(str, event_ids))
        odd_ids = ','.join(map(str, odd_id))

        if odd_ids:
            with connection.cursor() as cursor:
                query = """
                    SELECT
                        id,
                        bet_type_name,
                        bet_selection_won
                    FROM competition_odds
                    WHERE id IN ({})
                """ .format(odd_ids)
                cursor.execute(query)
                desc = cursor.description

                for od in cursor.fetchall():
                    od_raw = dict(zip([col[0] for col in desc], od))
                    odds_id = od_raw.get('id')

                    odds[odds_id] = {
                        'odds_id': od_raw.get('id'),
                        'bet_type_name': od_raw.get('bet_type_name'),
                        'bet_selection_won': (
                            od_raw.get('bet_selection_won')
                            if od_raw.get('bet_selection_won') else ""
                        )
                    }
        if ids:
            with connection.cursor() as cursor:
                sql = """
                    SELECT
                        e.id as id,
                        e.name as name,
                        e.event_date as event_date,
                        rp.result as result,
                        e.competition_id as competition_id,
                        c.game_type_id as game_type_id
                    FROM event e
                    LEFT JOIN competition_resultprocessing rp ON
                        e.id = rp.event_id
                    LEFT JOIN competition c ON
                        e.competition_id = c.id
                    WHERE e.id IN ({})
                """ .format(ids)
                cursor.execute(sql)
                event_desc = cursor.description

                for ev in cursor.fetchall():
                    raw = dict(zip([col[0] for col in event_desc], ev))
                    event_id = raw.get('id')
                    events[event_id] = {
                        'event_id': raw.get('id'),
                        'event_name': raw.get('name'),
                        'event_date': raw.get('event_date'),
                        'result': (
                            json.loads(raw.get('result'))
                            if raw.get('result') else None
                        ),
                        'competition_id': raw.get('competition_id'),
                        'game_type_id': raw.get('game_type_id')
                    }

        for row in obj:
            event_search = events.get(row['event_id'], {})
            odds_search = odds.get(row['odds_id'], {})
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

                if row['status'] == 'cancelled':
                    row['other_odds'] = 1
                    row['odds'] = 0

            if q_bet_type and odds_search.get('bet_type_name') != q_bet_type:
                continue

            data.append({
                'id': counter,
                'bet_id': row['id'],
                'partner': row['partner_name'],
                'partner_id': row.get('partner_id'),
                'member_code': row['member_code'],
                'ip_address': row['ip_address'],
                'event_name': event_search.get('event_name'),
                'competition_name': row['competition_name'],
                'game_type_name': row['game_type_name'],
                'stake_f': stakef,
                'stake_l': '{} {}'.format(stakel, row['currency']),
                'earnings_f': winlossf,
                'earnings_l': '{} {}'.format(winlossl, row['currency']) if  winlossl else winlossl,
                'datetime': str(row['date_created'].isoformat() + 'Z'),
                'datetime_timestamp': row['date_created'].timestamp(),
                'settlement_date': settlement_date,
                'result': settlement,
                'game_market_name': row['game_market_name'],
                'competition_short_name': row['competition_short_name'],
                'bet_selection': row['bet_selection_type'],
                'bet_type_name': odds_search.get('bet_type_name'),
                'country': row['country'],
                'handicap_value': row['handicap'],
                'event_id': row['event_id'],
                'event_start_date': (
                    str(event_search.get('event_date').isoformat() + 'Z')
                    if event_search.get('event_date') else None
                ),
                'cancel_datetime': row['cancel_date'].isoformat() + 'Z' if row['cancel_date'] else None,
                'odds':  round(row['odds'],2),
                'euro_odds': round(row['other_odds'],2),
                'combo_id': row['combo_bet_id'],
                'combo_odds': combo_odds,
                'combo_amount': combo_amount,
                'combo': row['combo_status'],
                'selection_won': odds_search.get('bet_selection_won'),
                'cancel_reason': row['cancel_reason'],
                'result_detail': '0:0',
                'competition_id': event_search.get('competition_id'),
                'game_type_id': event_search.get('game_type_id')
                # 'result_detail': self._get_result_detail(
                #     event_search['result'],
                #     row['odds_id']
                # )
            })

        return sorted(data, key=lambda k: k['datetime'], reverse=True)

    @staticmethod
    def _get_result_detail(results: List[Dict[Any, Any]], odds_id: int) -> str:
        if not results:
            return ''

        return next(
            (
                result['value']
                for result in results
                if result['odds_id'] == odds_id
            ),
            ''
        )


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
        eventid = request.query_params.get('event_id')

        if eventid:
            try:
                int(eventid)
            except ValueError:
                raise serializers.ValidationError({'errors': 'Event id is invalid.'})

        bets = BetPlacement.objects.all()

        for row in obj.partner_accounts.all():

            confirm = []
            cancel = []
            user_win = []
            user_loss = []
            bets_details = []
            total_bet_amount = []

            account_bets = bets.filter(partner_account=row.id).allow_filtering()

            if eventid:
                account_bets = account_bets.filter(event_id=eventid).allow_filtering()

            if from_date and to_date:
                start_date = datetime.strptime('{} 00:00:00'.format(from_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
                end_date = datetime.strptime('{} 23:59:59'.format(to_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
                account_bets = account_bets.filter(settlement_date_created__gte=start_date, settlement_date_created__lte=end_date).allow_filtering()

            if status:
                if status =='all':
                    pass
                elif status == 'settled':
                    account_bets = account_bets.filter(status__in=['settled']).allow_filtering()
                elif status == 'unsettle':
                    account_bets = account_bets.filter(status__in=['confirmed']).allow_filtering()

            # combo_bets = [str(row.combo_bet_id) for row in account_bets.filter(combo_status=True) if row.combo_bet_id not in combo_bets]

            # for cb in list(set(combo_bets)):
            #   combo = ComboBets.objects.get(id=cb)

            #   if combo.status == 'confirmed' or combo.status == 'settled':
            #       total_bet_amount.append(float(combo.combo_amount))
            #       confirm.append(float(combo.combo_amount))
            #       confirmed_amount.append(float(combo.combo_amount))
            #   elif combo.status == 'cancelled':
            #       cancel.append(combo.combo_amount)
            #       cancelled_amount.append(float(combo.combo_amount))

            #   if combo.result:
            #       settlement = combo.result

            #       if combo.result == 'win':
            #           stakef = combo.combo_amount
            #           stakel = combo.combo_amount
            #           winlossf = round(combo.winnings,2)
            #           winlossl = round(combo.winnings,2)
            #           user_win.append(float(winlossl))

            #       elif settlement == 'loss':
            #           stakef = combo.combo_amount
            #           stakel = combo.combo_amount
            #           winlossf = combo.combo_amount
            #           winlossl = combo.combo_amount
            #           user_loss.append(-float(winlossl))

            for bets in account_bets:

                if bets.status == 'confirmed' or bets.status == 'settled':
                    total_bet_amount.append(float(bets.bet_amount))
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
                        stakef = original_amount
                        stakel = exchange_amount
                        winlossf = round((bets.winnings / bets.exchange_rate),2)
                        winlossl = bets.winnings
                        user_win.append(float(winlossl))

                    elif settlement == 'loss':
                        stakef = original_amount
                        stakel = exchange_amount
                        winlossf = original_amount
                        winlossl = exchange_amount
                        user_loss.append(-float(winlossl))

                    elif settlement == 'draw':
                        stakef = original_amount
                        stakel = exchange_amount
                        winlossf = 0
                        winlossl = 0
                        user_win.append(original_amount)
                else:
                    settlement = 'pending settlement'
                    stakef = original_amount
                    stakel = exchange_amount
                    winlossf = None
                    winlossl = None

            confirm_wager = len(confirm)
            cancel_wager = len(cancel)
            confirm_amount = sum(confirm)
            cancel_amount = sum(cancel)
            user_win_loss = sum(user_win) + sum(user_loss)
            company_win_loss.append(sum(user_win)-sum(total_bet_amount))

            account = {
                'id' : row.id,
                'user' :  row.member_code,
                'confirm_amount' : confirm_amount,
                'confirm_wager' : confirm_wager,
                'cancel_amount' : cancel_amount,
                'cancel_wager' : cancel_wager,
                'company_win_loss' : floor(user_win_loss*100)/100,
                'bets_details': bets_details
            }

            # partner_accounts.append(account)

        return {
            'id' : obj.id,
            'partner_code' : obj.partner_code,
            # 'accounts' : partner_accounts,
            'confirm_amount' : sum(confirmed_amount),
            'cancel_amount' : sum(cancelled_amount),
            'confirm_wager' : len(confirmed_amount),
            'cancel_wager' : len(cancelled_amount),
            'company_win_loss' : sum(company_win_loss)
        }
