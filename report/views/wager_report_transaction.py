from datetime import datetime, timedelta
from typing import Any, Dict, Iterator, List, Optional, Union

from django.db.models import QuerySet
from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from cass.models import BetPlacement, ComboBets
from competition.models import Event, Odds, ResultProcessing
from report.serializers import WagerEnquirySerializer
from report.serializers.wager_report_transaction import \
        WagerReportTransactionSerializer
from report.serializers.wager_report_transaction_query_param import \
        WagerReportTransactionQueryParamSerializer


class WagerReportTransactionViewSet(
        mixins.RetrieveModelMixin,
        mixins.ListModelMixin,
        viewsets.GenericViewSet
):
    permission_classes = [IsAuthenticated, IsAdminUser]
    serializer_class = WagerEnquirySerializer
    FETCH_SIZE = 100

    def get_queryset(self) -> Union[QuerySet, Iterator]:
        queryset = self._get_filtered_queryset()
        return queryset

    def list(self, request: Request, *args, **kwargs) -> Response:
        queryset = self._get_iterator_for_list(self.get_queryset())
        serializer = WagerReportTransactionSerializer(queryset, many=True)
        return Response(serializer.data)

    def _get_filtered_queryset(self) -> QuerySet:
        queryset = BetPlacement.objects.all()

        query_params_serializer = WagerReportTransactionQueryParamSerializer(
            data=self.request.query_params
        )

        query_params_serializer.is_valid(raise_exception=True)
        query_params = query_params_serializer.validated_data
        if 'wager_no' in query_params:
            queryset = queryset.filter(id=query_params['wager_no'])
        if 'bet_id' in query_params:
            queryset = queryset.filter(id=query_params['bet_id'])
        if 'ticket_type' in query_params:
            queryset = queryset.filter(ticket_type=query_params['ticket_type'])
        if 'from_date' in query_params and 'to_date' in query_params:
            from_date_utc = datetime.combine(
                query_params['from_date'],
                datetime.min.time()
            ) - timedelta(hours=8)
            to_date_utc = datetime.combine(
                query_params['to_date'],
                datetime.max.time()
            ) - timedelta(hours=8)

            if self._is_wager_report_transaction():
                queryset = queryset.filter(
                    settlement_date_created__gte=from_date_utc,
                    settlement_date_created__lte=to_date_utc
                )
            else:
                queryset = queryset.filter(
                    date_created__gte=from_date_utc,
                    date_created__lte=to_date_utc
                )
        if 'partner_id' in query_params:
            queryset = queryset.filter(partner_id=query_params['partner_id'])
        if 'game_type_id' in query_params:
            queryset = queryset.filter(
                game_type_id=query_params['game_type_id']
            )
        if 'member_code' in query_params:
            queryset = queryset.filter(member_code=query_params['member_code'])
        if 'event_id' in query_params:
            queryset = queryset.filter(event_id=query_params['event_id'])
        if 'enquiry_status' in query_params:
            status_dict = {'unsettled': 'confirmed', 'settled': 'settled'}
            queryset = queryset.filter(
                status=status_dict[query_params['enquiry_status']]
            )

        return queryset.\
            allow_filtering().\
            fetch_size(self.FETCH_SIZE).\
            limit(None)

    def _get_iterator_for_list(self, queryset: QuerySet) -> Iterator:
        counter = 1
        bet_buffer = []
        bet_buffer_length = self.FETCH_SIZE

        for raw_bet in self._get_bets(queryset):
            bet_buffer.append(raw_bet)
            if len(bet_buffer) < bet_buffer_length:
                continue

            odds_map = {}
            odds_queryset = Odds.objects.values(
                'id',
                'bet_type_name',
                'bet_selection_won',
                'event__name',
                'event__event_date',
                'event__resultprocessing_event__result'
            ).filter(id__in=[bet['odds_id'] for bet in bet_buffer])
            for odds in odds_queryset:
                odds_map[odds['id']] = odds

            for bet in bet_buffer:
                odds = odds_map[bet['odds_id']]
                original_amount = bet['bet_amount'] / bet['exchange_rate']
                exchange_amount = original_amount *  bet['exchange_rate']
                stakef = original_amount
                stakel = exchange_amount

                if bet['result']:
                    settlement = bet['result']
                    if settlement == 'win':
                        winlossf = bet['winnings'] / bet['exchange_rate']
                        winlossl = bet['winnings']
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

                settlement = (
                    settlement if bet['status'] != 'cancelled' else 'cancelled'
                )
                combo_odds = None
                combo_amount = None
                if bet['combo_status']:  # TODO not sure if check needed..?
                    combo_odds = bet['combo_odds']
                    combo_amount = bet['combo_amount']

                data = {
                    'id': counter,
                    'bet_id': bet['id'],
                    'partner': bet['partner_name'],
                    'member_code': bet['member_code'],
                    'ip_address': bet['ip_address'],
                    'event_name': odds['event__name'],
                    'competition_name': bet['competition_name'],
                    'game_type_name': bet['game_type_name'],
                    'stake-f': stakef,
                    'stake-l': '{0:.2f} {1}'.format(stakel, bet['currency']),
                    'earnings-f': winlossf,
                    'earnings-l': (
                        '{0:.2f} {1}'.format(winlossl, bet['currency'])
                        if winlossl else winlossl
                    ),
                    'datetime': bet['date_created'],
                    'settlement_date': bet['settlement_date_created'],
                    'result': settlement,
                    'game_market_name': bet['game_market_name'],
                    'competition_short_name': bet['competition_short_name'],
                    'bet_selection': bet['bet_selection_type'],
                    'bet_type_name': odds['bet_type_name'],
                    'country': bet['country'],
                    'handicap_value': bet['handicap'],
                    'event_id': bet['event_id'],
                    'event_start_date': odds['event__event_date'],
                    'cancel_datetime': bet['cancel_date'],
                    'odds': bet['odds'],
                    'euro_odds': bet['other_odds'],
                    'combo_id': bet['id'],
                    'combo_odds': combo_odds,
                    'combo_amount': combo_amount,
                    'combo': bet['combo_status'],
                    'selection_won': (
                        odds['bet_selection_won']
                        if odds['bet_selection_won'] else ""
                    ),
                    'result_detail': self._get_result_detail(
                        bet['odds_id'],
                        odds['event__resultprocessing_event__result']
                    )
                }
                counter += 1
                yield data

            bet_buffer = []

    def _get_result_detail(
            self,
            odds_id: int,
            results: Optional[List[Dict[Any, Any]]]
    ) -> str:
        if not results:
            return ""

        for result in results:
            if result['odds_id'] == odds_id:
                return result['value']

        return ""

    def _get_bets(self, queryset: QuerySet) -> Iterator:
        yielded_combo_bet_ids = []
        for row in queryset:
            if not row.combo_status:
                yield dict(row)
            elif (
                    row.combo_status
                    and row.combo_bet_id not in yielded_combo_bet_ids
            ):
                yielded_combo_bet_ids.append(row.combo_bet_id)
                yield from self._get_combo_bet_dict(row)

    def _get_combo_bet_dict(self, row: BetPlacement) -> Iterator:
        combo = ComboBets.objects.get(id=row.combo_bet_id)
        queryset = self._get_filtered_queryset()
        queryset = queryset.filter(combo_bet_id=row.combo_bet_id)

        if self._is_wager_report_transaction():
            combo_dict = dict(combo)
            combo_dict.pop('id')
            combo_dict.pop('status')
            combo_dict.pop('cancel_date')
            combo_dict.pop('result')
            combo_dict.pop('settlement_date_created')
            for sub_row in queryset:
                yield {**dict(sub_row), **combo_dict}
        else:
            combo_dict = dict(combo)
            first_combo_dict = {}

            if combo_dict['status'] == 'cancelled':
                queryset = queryset.filter(status='cancelled')
            if combo_dict['result'] == 'result':
                queryset = queryset.filter(result=combo_dict['result'])

            combo_list = queryset[:1]
            if combo_list:
                first_combo_dict = dict(combo_list[0])
                yield {**first_combo_dict, **combo_dict}

    def _is_wager_report_transaction(self) -> bool:
        return 'wager-report-transaction' in self.request.build_absolute_uri()
