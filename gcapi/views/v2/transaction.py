from typing import Any, Dict, Iterator, List, Optional
import datetime
import logging

from django.conf import settings
from django.db.models import QuerySet
from django.utils import timezone
from rest_framework import mixins, serializers, viewsets
from rest_framework.response import Response
from rest_framework.exceptions import ParseError

from esports.authentication import PartnerAuthentication
from cass.models import BetPlacement, ComboBets
from competition.models import Event, Odds
from gcapi.serializers import GCTransactionSerializer
from gcapi.utils import get_sgt_time_today_at_0hrs_in_utc
from transaction.models import Transaction

LOGGER = logging.getLogger(__name__)

C_REFERENCE_NO = 'reference_no'
C_TRANSACTION_TYPE = 'transaction_type'
C_CURRENCY = 'currency'
C_AMOUNT = 'amount'
C_TRANSACTION_DATE = 'date_created'
C_EVENT_DATE = 'odd__event__event_date'
C_GAME_LOGO = 'odd__event__competition__game_type__game_logo'
C_COMPETITION_SHORT_NAME = 'odd__event__competition__short_name'
C_COMPETITION_NAME = 'odd__event__competition__name'
C_HOME_SHORT_NAME = 'odd__event__home_participant__short_name'
C_HOME_NAME = 'odd__event__home_participant__name'
C_AWAY_SHORT_NAME = 'odd__event__away_participant__short_name'
C_AWAY_NAME = 'odd__event__away_participant__name'

C_ODD_EVENT_DATE = 'event__event_date'
C_ODD_GAME_LOGO = 'event__competition__game_type__game_logo'
C_ODD_COMPETITION_SHORT_NAME = 'event__competition__short_name'
C_ODD_COMPETITION_NAME = 'event__competition__name'
C_ODD_HOME_SHORT_NAME = 'event__home_participant__short_name'
C_ODD_HOME_NAME = 'event__home_participant__name'
C_ODD_AWAY_SHORT_NAME = 'event__away_participant__short_name'
C_ODD_AWAY_NAME = 'event__away_participant__name'

C_EVENT_EVENT_DATE = 'event_date'
C_EVENT_GAME_LOGO = 'competition__game_type__game_logo'
C_EVENT_COMPETITION_SHORT_NAME = 'competition__short_name'
C_EVENT_COMPETITION_NAME = 'competition__name'
C_EVENT_HOME_SHORT_NAME = 'home_participant__short_name'
C_EVENT_HOME_NAME = 'home_participant__name'
C_EVENT_AWAY_SHORT_NAME = 'away_participant__short_name'
C_EVENT_AWAY_NAME = 'away_participant__name'

class TransactionViewSet(
        mixins.CreateModelMixin,
        mixins.RetrieveModelMixin,
        mixins.ListModelMixin,
        mixins.UpdateModelMixin,
        viewsets.GenericViewSet
):
    model = Transaction
    authentication_classes = (PartnerAuthentication,)
    serializer_class = GCTransactionSerializer

    TRANSACTION_STATUS_QUERY_CURRENT = 'current'
    TRANSACTION_STATUS_QUERY_HISTORY = 'history'
    TRANSACTION_STATUS_QUERY_CHOICES = (
        TRANSACTION_STATUS_QUERY_CURRENT,
        TRANSACTION_STATUS_QUERY_HISTORY
    )
    TRANSACTION_TIMING_QUERY_TODAY = 'today'
    TRANSACTION_TIMING_QUERY_YESTERDAY = 'yesterday'
    TRANSACTION_TIMING_QUERY_REST = 'rest'
    TRANSACTION_TIMING_QUERY_ALL = 'all'
    TRANSACTION_TIMING_QUERY_INPLAY = 'inplay'
    TRANSACTION_TIMING_QUERY_CHOICES = (
        TRANSACTION_TIMING_QUERY_TODAY,
        TRANSACTION_TIMING_QUERY_YESTERDAY,
        TRANSACTION_TIMING_QUERY_REST,
        TRANSACTION_TIMING_QUERY_ALL,
        TRANSACTION_TIMING_QUERY_INPLAY
    )

    TRANSACTION_STATUS_TIMING_QUERY_CONSTRAINT = {
        TRANSACTION_STATUS_QUERY_CURRENT: [
            i for i in TRANSACTION_TIMING_QUERY_CHOICES
        ],
        TRANSACTION_STATUS_QUERY_HISTORY: [
            TRANSACTION_TIMING_QUERY_TODAY,
            TRANSACTION_TIMING_QUERY_YESTERDAY,
            TRANSACTION_TIMING_QUERY_REST
        ]
    }

    def get_queryset(self) -> QuerySet:
        request = self.request

        queryset = Transaction.objects.filter(member__id=request.user.id)
        queryset = queryset.order_by('-date_created')
        queryset = queryset.filter(transaction_type='bet')

        q_timing = request.query_params.get('timing')
        q_transaction_type = request.query_params.get('transaction_type')
        if not q_transaction_type and \
                q_transaction_type == self.TRANSACTION_STATUS_QUERY_HISTORY:
            queryset = queryset.filter(
                odd__settlement_status='settled'
            )

        timing_constraint = self.TRANSACTION_STATUS_TIMING_QUERY_CONSTRAINT[
            q_transaction_type
        ] if q_transaction_type is not None else []

        if q_transaction_type and q_timing \
                and q_timing not in timing_constraint:
            raise ParseError(
                'allowed timing for {0}: {1}'.format(
                    q_transaction_type,
                    timing_constraint
                )
            )
        queryset = self._get_timing_queryset(queryset, q_timing)

        return queryset

    def list(self, request):
        queryset = self.get_queryset()
        return Response(map(
            self._to_isodates, self._get_data_from_queryset(queryset)
        ))

    def _to_isodates(self, obj: Dict[str, Any]) -> Dict[str, Any]:
        new_values = {}
        for key, value in obj.items():
            if isinstance(value, datetime.datetime):
                new_values[key] = value.strftime('%Y-%m-%dT%H:%M:%SZ')
        obj.update(new_values)
        return obj

    def _get_data_from_queryset(
            self,
            queryset: QuerySet
    ) -> Iterator[Dict[Any, Any]]:
        queryset = queryset.values(
            C_REFERENCE_NO,
            C_TRANSACTION_TYPE,
            C_CURRENCY,
            C_AMOUNT,
            C_TRANSACTION_DATE,
            C_EVENT_DATE,
            C_GAME_LOGO,
            C_COMPETITION_SHORT_NAME,
            C_COMPETITION_NAME,
            C_HOME_SHORT_NAME,
            C_HOME_NAME,
            C_AWAY_SHORT_NAME,
            C_AWAY_NAME,
        )
        for transaction in queryset:
            transaction[C_COMPETITION_NAME] = (
                transaction.get(C_COMPETITION_SHORT_NAME)
                if transaction.get(C_COMPETITION_SHORT_NAME)
                else transaction.get(C_COMPETITION_NAME)
            )
            transaction[C_HOME_NAME] = (
                transaction.get(C_HOME_SHORT_NAME)
                if transaction.get(C_HOME_SHORT_NAME)
                else transaction.get(C_HOME_NAME)
            )
            transaction[C_AWAY_NAME] = (
                transaction.get(C_AWAY_SHORT_NAME)
                if transaction.get(C_AWAY_SHORT_NAME)
                else transaction.get(C_AWAY_NAME)
            )

            try:
                bet = BetPlacement.objects.get(id=transaction[C_REFERENCE_NO])
                if not self._is_status_good_for_transaction_type(bet.status):
                    continue

                if not transaction.get(C_COMPETITION_NAME):
                    odds = self._get_odds_data(bet.odds_id)
                    transaction.update({
                        'odd__{}'.format(k): v
                        for (k, v) in odds.items() if v
                    })

                yield {
                    'transaction_type': transaction.get(C_TRANSACTION_TYPE),
                    'date_created': transaction.get(C_TRANSACTION_DATE),
                    'event_date': transaction.get(C_EVENT_DATE),
                    'game_logo': (
                        (settings.S3_URL + transaction.get(C_GAME_LOGO))
                        if transaction.get(C_GAME_LOGO) else None
                    ),
                    'bet_id': bet.id,
                    'reference_no': transaction.get(C_REFERENCE_NO),
                    'bet_selection': bet.bet_selection_type,
                    'odds': round(bet.odds, 2),
                    'handicap': bet.handicap,
                    'status': bet.status,
                    'result_status': bet.result_status,
                    'earnings': '-' if not bet.earnings else bet.earnings,
                    'game_type_name': bet.game_type_name,
                    'game_market_name': bet.game_market_name,
                    'competition_name': transaction.get(C_COMPETITION_NAME),
                    'participant_home_name': transaction.get(C_HOME_NAME),
                    'participant_away_name': transaction.get(C_AWAY_NAME),
                    'event_name': bet.event_name,
                    'currency': bet.currency,
                    'amount': bet.bet_amount,
                    'settlement_date': bet.settlement_date_created
                }

            except BetPlacement.DoesNotExist:
                yield from self._get_combo_bets(
                    transaction.get(C_REFERENCE_NO)
                )

    def _get_combo_bets(
            self,
            reference_number: str,
    ) -> Iterator[Dict[Any, Any]]:
        combo = ComboBets.objects.filter(
            id=reference_number
        ).first()

        if not combo:
            LOGGER.warning(
                'Unable to get combo bet object using: %s', reference_number
            )
            return

        combo_tickets = [
            {
                'bet_id': bet.id,
                'reference_no': reference_number,
                'bet_selection': bet.bet_selection_type,
                'odds': round(bet.odds, 2),
                'handicap': bet.handicap,
                'status': bet.status,
                'earnings': '-' if not bet.earnings else bet.earnings,
                'result_status': bet.result_status,
                'game_type_name': bet.game_type_name,
                'game_market_name': bet.game_market_name,
                'event_name': bet.event_name,
                'currency': bet.currency,
                'amount': bet.bet_amount,
                'settlement_date': bet.settlement_date_created,
                'event_id': bet.event_id
            }
            for bet in BetPlacement.objects.filter(
                combo_bet_id=reference_number
            )
        ]

        if not combo_tickets:
            # don't include in the response a combo bet without combo_tickets
            return

        result_status = self._get_combo_bet_result_status(
            [c['result_status'] for c in combo_tickets]
        )
        if not self._is_combo_status_good_for_transaction_type(result_status):
            return

        event_ids = [c['event_id'] for c in combo_tickets]
        events_queryset = Event.objects.filter(id__in=event_ids).\
            values(
                'id',
                C_EVENT_GAME_LOGO,
                C_EVENT_COMPETITION_SHORT_NAME,
                C_EVENT_COMPETITION_NAME,
                C_EVENT_HOME_SHORT_NAME,
                C_EVENT_HOME_NAME,
                C_EVENT_AWAY_SHORT_NAME,
                C_EVENT_AWAY_NAME,
            )
        event_map = {}
        for event in events_queryset:
            event_map[event['id']] = {
                'game_logo': (
                    (settings.S3_URL + event.get(C_EVENT_GAME_LOGO))
                    if event.get(C_EVENT_GAME_LOGO) else None
                ),
                'competition_name': (
                    event.get(C_EVENT_COMPETITION_SHORT_NAME)
                    if event.get(C_EVENT_COMPETITION_SHORT_NAME)
                    else event.get(C_EVENT_COMPETITION_NAME)
                ),
                'participant_home_name': (
                    event.get(C_EVENT_HOME_SHORT_NAME)
                    if event.get(C_EVENT_HOME_SHORT_NAME)
                    else event.get(C_EVENT_HOME_NAME)
                ),
                'participant_away_name': (
                    event.get(C_EVENT_AWAY_SHORT_NAME)
                    if event.get(C_EVENT_AWAY_SHORT_NAME)
                    else event.get(C_EVENT_AWAY_NAME)
                ),
            }
        for ticket in combo_tickets:
            ticket.update(
                event_map[ticket['event_id']]
            )
            ticket.pop('event_id')

        data = {
            'bet_id': reference_number,
            'amount': combo.combo_amount,
            'odds': round(combo.combo_odds, 2),
            'date_created': combo.date_created,
            'combo_tickets': map(self._to_isodates, combo_tickets),
            'result_status': result_status
        }
        if data['result_status'] == 'LOSS':
            data['earnings'] = -data['amount']
        elif data['result_status'] == 'WIN':
            data['earnings'] = round(data['amount'] * data['odds'], 2)
        elif data['result_status'] == 'DRAW':
            data['earnings'] = 0
        else:
            data['earnings'] = '-'

        yield data

    def _get_timing_queryset(
            self,
            queryset: QuerySet,
            timing: str
    ) -> QuerySet:
        if timing not in self.TRANSACTION_TIMING_QUERY_CHOICES:
            return queryset

        q_transaction_type = self.request.query_params.get('transaction_type')
        if not q_transaction_type and \
                q_transaction_type == self.TRANSACTION_STATUS_QUERY_HISTORY:
            if timing == self.TRANSACTION_TIMING_QUERY_TODAY:
                sod_dt = get_sgt_time_today_at_0hrs_in_utc()
                eod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    + datetime.timedelta(hours=24) \
                    - datetime.timedelta(seconds=1)
                return queryset.filter(
                    date_created__range=(sod_dt, eod_dt)
                )
            if timing == self.TRANSACTION_TIMING_QUERY_YESTERDAY:
                yesterday_sod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    - datetime.timedelta(hours=24)
                yesterday_eod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    - datetime.timedelta(seconds=1)

                return queryset.filter(
                    date_created__range=(
                        yesterday_sod_dt, yesterday_eod_dt
                    )
                )
            if timing == self.TRANSACTION_TIMING_QUERY_REST:
                two_days_before_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    - datetime.timedelta(hours=24)
                return queryset.filter(
                    date_created__lte=two_days_before_dt
                )
        else:
            if timing == self.TRANSACTION_TIMING_QUERY_TODAY:
                sod_dt = get_sgt_time_today_at_0hrs_in_utc()
                eod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    + datetime.timedelta(hours=24) \
                    - datetime.timedelta(seconds=1)
                return queryset.filter(
                    date_created__range=(sod_dt, eod_dt)
                )
            if timing == self.TRANSACTION_TIMING_QUERY_YESTERDAY:
                yesterday_sod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    - datetime.timedelta(hours=24)
                yesterday_eod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    - datetime.timedelta(seconds=1)

                return queryset.filter(
                    date_created__range=(
                        yesterday_sod_dt, yesterday_eod_dt
                    )
                )

            if timing == self.TRANSACTION_TIMING_QUERY_REST:
                two_days_before_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    - datetime.timedelta(hours=24)
                return queryset.filter(
                    date_created__lte=two_days_before_dt
                )
            if timing == self.TRANSACTION_TIMING_QUERY_INPLAY:
                return queryset.filter(
                    odd__event__event_date__lte=timezone.now()
                )

        return queryset

    def _get_odds_data(self, odds_id: int) -> Dict[str, Any]:
        try:
            odds = Odds.objects.values(
                C_ODD_EVENT_DATE,
                C_ODD_GAME_LOGO,
                C_ODD_COMPETITION_SHORT_NAME,
                C_ODD_COMPETITION_NAME,
                C_ODD_HOME_SHORT_NAME,
                C_ODD_HOME_NAME,
                C_ODD_AWAY_SHORT_NAME,
                C_ODD_AWAY_NAME,
            ).get(id=odds_id)

            odds[C_ODD_COMPETITION_NAME] = (
                odds.get(C_ODD_COMPETITION_SHORT_NAME)
                if odds.get(C_ODD_COMPETITION_SHORT_NAME)
                else odds.get(C_ODD_COMPETITION_NAME)
            )
            odds[C_ODD_HOME_NAME] = (
                odds.get(C_ODD_HOME_SHORT_NAME)
                if odds.get(C_ODD_HOME_SHORT_NAME)
                else odds.get(C_ODD_HOME_NAME)
            )
            odds[C_ODD_AWAY_NAME] = (
                odds.get(C_ODD_AWAY_SHORT_NAME)
                if odds.get(C_ODD_AWAY_SHORT_NAME)
                else odds.get(C_ODD_AWAY_NAME)
            )
            return odds
        except Odds.DoesNotExist:
            return {}

    def _is_status_good_for_transaction_type(self, status: str) -> bool:
        q_transaction_type = self.request.query_params.get('transaction_type')
        if not q_transaction_type:
            return True

        if q_transaction_type not in self.TRANSACTION_STATUS_QUERY_CHOICES:
            return False

        status_list = ['settled', 'cancelled']
        if q_transaction_type == self.TRANSACTION_STATUS_QUERY_CURRENT:
            return status not in status_list
        if q_transaction_type == self.TRANSACTION_STATUS_QUERY_HISTORY:
            return status in status_list

        return False

    def _is_combo_status_good_for_transaction_type(
            self,
            status: Optional[str]
    ) -> bool:
        q_transaction_type = self.request.query_params.get('transaction_type')
        if not q_transaction_type:
            return True

        if q_transaction_type not in self.TRANSACTION_STATUS_QUERY_CHOICES:
            return False

        if q_transaction_type == self.TRANSACTION_STATUS_QUERY_CURRENT:
            return status is None
        if q_transaction_type == self.TRANSACTION_STATUS_QUERY_HISTORY:
            return status is not None

        return False

    @staticmethod
    def _get_combo_bet_result_status(
        status_list: List[Optional[str]]
    ) -> Optional[str]:
        if None in status_list:
            return None
        if 'LOSS' in status_list:
            return 'LOSS'

        win_statuses = ['WIN', 'DRAW']

        for status in status_list:
            if status not in win_statuses:
                return status

        return 'WIN'
