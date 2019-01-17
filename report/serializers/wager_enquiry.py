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
        events = []
        odds = []

        if len(obj) > 0:
            odd_id = obj[-1]['odds_ids']

        odd_ids = ','.join(map(str, odd_id))
        print(odd_ids)

        if odd_ids:
            with connection.cursor() as cursor:
                query = """
                    SELECT
                        co.id,
                        bet_type_name,
                        bet_selection_won,
                        rp.result as result
                    FROM competition_odds co
                    LEFT JOIN competition_resultprocessing rp ON
                        co.id = rp.event_id
                    WHERE co.id IN ({})
                """ .format(odd_ids)
                cursor.execute(query)
                desc = cursor.description

                for od in cursor.fetchall():
                    od_raw = dict(zip([col[0] for col in desc], od))
                    odds.append({
                        'odds_id': od_raw.get('id'),
                        'bet_type_name': od_raw.get('bet_type_name'),
                        'bet_selection_won': (
                            od_raw.get('bet_selection_won')
                            if od_raw.get('bet_selection_won') else ""
                        ),
                        'result': (
                            json.loads(raw.get('result'))
                            if od_raw.get('result') else None
                        )
                    })

        # for rw in obj:
        #     if rw['event_id'] not in event_ids:
        #         event_ids.append(rw['event_id'])

        #     if rw['odds_id'] not in odd_id:
        #         odd_id.append(rw['odds_id'])

        # ids = ','.join(map(str, event_ids))
        # odd_ids = ','.join(map(str, odd_id))

        # if odd_ids:
        #     with connection.cursor() as cursor:
        #         query = """
        #             SELECT
        #                 id,
        #                 bet_type_name,
        #                 bet_selection_won
        #             FROM competition_odds
        #             WHERE id IN ({})
        #         """ .format(odd_ids)
        #         cursor.execute(query)
        #         desc = cursor.description

        #         for od in cursor.fetchall():
        #             od_raw = dict(zip([col[0] for col in desc], od))
        #             odds.append({
        #                 'odds_id': od_raw.get('id'),
        #                 'bet_type_name': od_raw.get('bet_type_name'),
        #                 'bet_selection_won': (
        #                     od_raw.get('bet_selection_won')
        #                     if od_raw.get('bet_selection_won') else ""
        #                 )
        #             })

        # if ids:
        #     with connection.cursor() as cursor:
        #         sql = """
        #             SELECT
        #                 e.id as id,
        #                 e.name as name,
        #                 e.event_date as event_date,
        #                 rp.result as result
        #             FROM event e
        #             LEFT JOIN competition_resultprocessing rp ON
        #                 e.id = rp.event_id
        #             WHERE e.id IN ({})
        #         """ .format(ids)
        #         cursor.execute(sql)
        #         event_desc = cursor.description

        #         for ev in cursor.fetchall():
        #             raw = dict(zip([col[0] for col in event_desc], ev))
        #             events.append({
        #                 'event_id': raw.get('id'),
        #                 'event_name': raw.get('name'),
        #                 'event_date': raw.get('event_date'),
        #                 'result': (
        #                     json.loads(raw.get('result'))
        #                     if raw.get('result') else None
        #                 )
        #             })

        for row in obj:
            # event_search = next((item for item in events if item["event_id"] == row['event_id']), False)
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

            if q_bet_type and odds_search['bet_type_name'] != q_bet_type:
                continue

            data.append({
                'id': counter,
                'bet_id': row['id'],
                'partner': row['partner_name'],
                'member_code': row['member_code'],
                'ip_address': row['ip_address'],
                'event_name': row['event_name'],
                'competition_name':row['competition_name'],
                'game_type_name': row['game_type_name'],
                'stake-f': stakef,
                'stake-l': '{} {}'.format(stakel, row['currency']),
                'earnings-f': winlossf,
                'earnings-l': '{} {}'.format(winlossl, row['currency']) if  winlossl else winlossl,
                'datetime': str(row['date_created'].isoformat() + 'Z') ,
                'settlement_date': settlement_date,
                'result': settlement,
                'game_market_name': row['game_market_name'],
                'competition_short_name': row['competition_short_name'],
                'bet_selection': row['bet_selection_type'],
                'bet_type_name': odds_search['bet_type_name'],
                'country': row['country'],
                'handicap_value': row['handicap'],
                'event_id': row['event_id'],
                'event_start_date': str(row['event_datetime'].isoformat() + 'Z'),
                'cancel_datetime': row['cancel_date'].isoformat() + 'Z' if row['cancel_date'] else None,
                'odds':  round(row['odds'],2),
                'euro_odds': round(row['other_odds'],2),
                'combo_id': row['combo_bet_id'],
                'combo_odds': combo_odds,
                'combo_amount': combo_amount,
                'combo': row['combo_status'],
                'selection_won': odds_search['bet_selection_won'],
                'cancel_reason' : row['cancel_reason'],
                # 'result_detail': self._get_result_detail(
                #     odds_search['result'],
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

