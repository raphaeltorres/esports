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
        odd_id = []
        odds = []
        odds_result = {}
        odds_data = {}

        if len(obj) > 0:
            odd_id = obj[-1]['odds_ids']

        odd_ids = ','.join(map(str, odd_id))
   
        if odd_ids:
            with connection.cursor() as cursor:
                query = """
                    SELECT
                        co.id,
                        co.event_id,
                        bet_type_name,
                        bet_selection_won,
                        rp.result as result,
                        rp.result->'$[*].odds_id' as result_odds,
                        rp.result->'$[*].value' as result_value
                    FROM competition_odds co
                    LEFT JOIN competition_resultprocessing rp ON
                        co.event_id = rp.event_id
                    WHERE co.id IN ({})
                """ .format(odd_ids)
                cursor.execute(query)
                desc = cursor.description

                for od in cursor.fetchall():
                    od_raw = dict(zip([col[0] for col in desc], od))
                    oid = od_raw.get('id')
                    result_detail = json.loads(od_raw.get('result')) if od_raw.get('result') else None
                    result_odds = json.loads(od_raw.get('result_odds')) if od_raw.get('result_odds') else None
                    result_value = json.loads(od_raw.get('result_value')) if od_raw.get('result_value') else None

                    if oid not in odds_data:
                        odds_data[oid] = {}
                    odds_data[oid].update({
                        'odds_id': od_raw.get('id'),
                        'result_detail': result_detail,
                        'result_value': result_value,
                        'result_odds' : result_odds,
                        'bet_type_name': od_raw.get('bet_type_name'),
                        'bet_selection_won': (
                            od_raw.get('bet_selection_won')
                            if od_raw.get('bet_selection_won') else ""
                        )
                    })

                    # odds.append({
                    #     'odds_id': od_raw.get('id'),
                    #     'result_detail': result_detail,
                    #     'bet_type_name': od_raw.get('bet_type_name'),
                    #     'bet_selection_won': (
                    #         od_raw.get('bet_selection_won')
                    #         if od_raw.get('bet_selection_won') else ""
                    #     )
                    # })

                    # if result_detail:
                    #     for js in result_detail:
                    #         odds_id = od_raw.get('id')
                    #         if odds_id not in odds_result:
                    #             odds_result[odds_id] = {}
                    #         odds_result[odds_id].update({
                    #             'value' : js['value']
                    #         })


                # print(odds_result)

   
        for row in obj:
            # odds_search = next((item for item in odds if item["odds_id"] == row['odds_id']), False)
            odds_search = odds_data[row['odds_id']]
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

            result_detail = ''

            if odds_search['result_value']:
                result_odd = odds_search['result_odds']
                result_value = odds_search['result_value']
                result_detail = result_value[result_odd.index(row['odds_id'])] if row['odds_id'] in result_odd else ''
                # result_detail = result_value[odds_idx] if result_value[odds_idx] else ''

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
                'result_details' : result_detail 
                # 'result_details' : odds_result[row['odds_id']]['value']
                # 'result_detail': self._get_result_detail(
                #     odds_search['result_detail'],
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

