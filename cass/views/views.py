from typing import Dict, List, Tuple
from functools import reduce
import datetime
import math
import re
import requests
import logging

from cassandra.cluster import Cluster
from cassandra.query import SimpleStatement
from cassandra.util import datetime_from_uuid1, uuid_from_time
from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.http import Http404
from django.shortcuts import render
from django.utils import timezone
from rest_framework import viewsets, mixins, filters, status
from rest_framework.decorators import detail_route, list_route
from rest_framework.exceptions import ParseError
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.response import Response
from rest_framework.views import APIView

from cass.exceptions import InsufficientWalletBalance
from cass.models import *
from cass.serializers import *
from esports.authentication import *
from game.models import GameSettings
from role.serializer import UserSerializer, AuditLogsSerializer
from slacker_log_handler import SlackerLogHandler, NoStacktraceFormatter


LOGGER = logging.getLogger(__name__)


class BetsViewSet(
    mixins.UpdateModelMixin, mixins.ListModelMixin,
    mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    permission_classes = [IsAuthenticated]
    serializer_class = BetsSerializer

    def get_queryset(self):
        if self.request.user.is_staff or self.request.user.is_superuser:
            return BetPlacement.objects.all()
        return BetPlacement.objects.filter(partner_account=self.request.user.id)

    def retrieve(self, request: Request, pk: str) -> Response:
        try:
            serializer = BetsSerializer(self.get_queryset().get(id=pk))
            return Response(serializer.data)
        except BetPlacement.DoesNotExist:
            raise Http404

    def list(self, request):
        data = [dict(row) for row in self.get_queryset()]
        serializer = BetsSerializer(data, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def update(self, request, pk, *args, **kwargs):
        try:
            bet = BetPlacement.objects.get(id=pk)
            serializer = BetsSerializer(bet, data=request.data, context={'request': request})
            if serializer.is_valid():
                serializer.save()
                return Response(bet, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except BetPlacement.DoesNotExist:
            return Response('Bet id not found.', status=status.HTTP_404_NOT_FOUND)

class ComboBetsCheckerViewSet(viewsets.ViewSet):
    def list(self, request):
        SLACK_ENV_CHANNEL = {
            'dev': 'esports-dev-logs',
            'live': 'esports-live-logs'
        }

        response = []
        combo_bets = {}
        end = timezone.now()
        start = end - timedelta(minutes=5)
        combo_bet_error = False

        bet = BetPlacement.objects.filter(
                        date_created__gte=start,
                        date_created__lte=end,
                        combo_status=True
                        ).allow_filtering()

        for bt in bet:
            combo_bet_id = bt.combo_bet_id
            if combo_bet_id not in combo_bets:
                combo_bets[combo_bet_id] = []
            combo_bets[combo_bet_id].append(bt)

        error_message = ''

        for cb in combo_bets:
            ticket_count = len(combo_bets[cb])

            if ticket_count < 3:
                combo_bet_error = True
                error_message += "Combo Bet id: {}, Ticket count: {} \n".format(cb, ticket_count)
                response.append({
                    'combo_bet_id' : cb,
                    'ticket_count' : ticket_count
                })

        if combo_bet_error:
            slack_handler = SlackerLogHandler(
                                settings.SLACK_LOGGER_API_KEY,
                                SLACK_ENV_CHANNEL[settings.ENVIRONMENT]
                                    if settings.ENVIRONMENT else 'esports-local-logs',
                                stack_trace=True
                            )
            logger = logging.getLogger('debug_application')
            logger.addHandler(slack_handler)
            logger.error(error_message)

        return Response(response)

class ComboBetsViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    model = User
    authentication_classes = (PartnerAuthentication, )
    serializer_class = UserSerializer
    queryset = User.objects.filter(groups__name="Customer").order_by('id')

    def euro_odds(self, odds):
        euro_data = []
        for row in odds:
            euro = (1+(math.floor(1/abs(row)*100)/100)) if row < 0 else (1+row)
            euro_data.append(euro)
        return euro_data

    def create(self, request):
        try:
            obj = []
            bet_amount = 0
            response = {}

            bulk = isinstance(request.data, list)
            if not bulk:
                response = {'errors': 'expected a list in request body'}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)

            # Minimum ticket validation
            if not len(request.data) >= 3:
                response['errors'] = {'ticket_count' : ['Need to be at least 3 different matches']}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)

            odds_id = [row['odds_id'] for row in request.data]
            event = Event.objects.filter(odds_event__id__in=odds_id).distinct()

            # Different event validation
            if not len(request.data) == event.count():
                response['errors'] = {'event' : ['Unable to place bet on same matches']}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)

            return self._create_combo_bet(request)
        except Exception as e:
            LOGGER.exception('An error occured on creating bets')
            raise e

    @transaction.atomic
    def _create_combo_bet(self, request):
        # lock market odds
        market_id_list = [row['odds_id'] for row in request.data]
        market_list = [
            market for market in
            Odds.objects.select_for_update().filter(id__in=market_id_list)
        ]

        combo_bets = ComboBets()
        combo_bets.date_created = timezone.now()
        combo_bets.partner_account = request.user.id
        combo_bets.generate_id()

        errors = []
        odds = []
        serializers = []
        for data in request.data:
            data['partner_account'] = request.user.id
            data['combo_id'] = str(combo_bets.id)
            serializer = PlaceBetSerializer(
                data=data, context={'request': request}
            )
            if serializer.is_valid():
                serializers.append(serializer)
                odds.append(data['odds'])
                bet_amount = data['bet_amount']
            else:
                errors.append(serializer.errors)

        if errors:
            response = {'errors': errors}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

        combo_odds = math.floor(reduce(lambda x, y: x*y, [row for row in self.euro_odds(odds)])*100)/100
        is_max_payout_valid, errors = self._is_within_max_payout(
            bet_amount, combo_odds
        )
        if not is_max_payout_valid:
            response = {'errors': errors}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

        combo_bets.status = 'confirmed'
        combo_amount = bet_amount
        combo_winnings = combo_amount * combo_odds

        combo_bets.combo_odds = combo_odds
        combo_bets.combo_amount = combo_amount
        combo_bets.winnings = round(combo_winnings, 2)

        try:
            combo_bets.deduct_wallet(request.user.id)
        except InsufficientWalletBalance:
            response = {}
            response['errors'] = {'partner_account' : ['Insufficient funds']}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

        combo_bets.save()

        bet_list = []
        for serializer in serializers:
            serializer.save()
            srl = serializer.data
            srl.update({
                'combo_id': str(combo_bets.id),
                'combo_odds': combo_odds,
                'combo_amount':  combo_amount
            })
            bet_list.append(srl)

        try:
            url = settings.SOCKET_URL
            if not request.user.partner_account.virtual:
                for row in bet_list:
                    bet_handicap = row['odds'].pop('bet_handicap_value')
                    handicap_value = row['odds'].pop('handicap_value')

                    row['odds'].update({'handicap_value' : bet_handicap})
                    odds_data = {"room" : "odds", "event": "update", "data" : [row['odds']] }
                    odds_push = requests.post(url, json=odds_data)
                    print('====================ODDS ROOM========================')
                    print(odds_push.json())

                    row['odds'].update({'handicap_value' : handicap_value})
                    bet_data = {"room": "bets", "event": "order", "data": row }
                    bet_push = requests.post(url, json=bet_data)

                    print('====================BET ROOM========================')
                    print(row)
        except:
            LOGGER.exception('An error occured while posting data')

        return Response(bet_list, status=status.HTTP_201_CREATED)

    def _is_within_max_payout(
            self,
            bet_amount: float,
            combo_odds: float
    ) -> Tuple[float, List[Dict[str, List[str]]]]:
        max_combo_payout = GameSettings.objects.filter(setting_key='max_combo_payout').first()
        validate_max_payout = round(bet_amount * combo_odds,2)

        #Max Combo Payour Validation
        if validate_max_payout >= max_combo_payout.setting_value:
            return False, [{'max_combo_payout' : ['Max payout limit is {}'.format(max_combo_payout.setting_value)]}]
        return True, []


class BetPlacementViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    model = User
    authentication_classes = (PartnerAuthentication, )
    serializer_class = UserSerializer
    queryset = User.objects.filter(groups__name="Customer").order_by('id')

    def create(self, request):
        obj = []
        response = {}
        url = settings.SOCKET_URL
        headers = {'content-type': 'application/json'}

        bulk = isinstance(request.data, list)

        if bulk:
            errors = []
            for data in request.data:
                data['partner_account'] = request.user.id
                serializer = PlaceBetSerializer(data=data, context={'request': request})
                if serializer.is_valid():
                    try:
                        serializer.save()
                    except InsufficientWalletBalance:
                        response['errors'] = {
                            'partner_account': ['Insufficient funds']
                        }
                        return Response(response, status=status.HTTP_400_BAD_REQUEST)
                    obj.append(serializer.data)
                else:
                    response['errors'] = serializer.errors
                    errors.append(serializer.errors)
                    #return error if data didn't passed the serialization.
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)

            for row in obj:
                bet_handicap = row['odds'].pop('bet_handicap_value')
                handicap_value = row['odds'].pop('handicap_value')

                row['odds'].update({'handicap_value' : bet_handicap})
                odds_data = {"room" : "odds", "event": "update", "data" : [row['odds']] }
                odds_push = requests.post(url, json=odds_data)
                print('====================ODDS ROOM========================')
                print(odds_push.json())

                row['odds'].update({'handicap_value' : handicap_value})
                bet_data = {"room": "bets", "event": "order", "data": row }
                bet_push = requests.post(url, json=bet_data)

                print('====================BET ROOM========================')
                print(bet_push.json())

            return Response(obj, status=status.HTTP_201_CREATED)
        else:
            request.data['partner_account'] = request.user.id
            serializer = PlaceBetSerializer(data=request.data, context={'request': request})
            if serializer.is_valid():
                try:
                    serializer.save()
                except InsufficientWalletBalance:
                    response['errors'] = {
                        'partner_account': ['Insufficient funds']
                    }
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)

                bet_handicap = serializer.data['odds'].pop('bet_handicap_value')
                handicap_value = serializer.data['odds'].pop('handicap_value')

                serializer.data['odds'].update({'handicap_value' : bet_handicap})
                odds_data = {"room" : "odds", "event": "update", "data" : serializer.data['odds'] }
                odds_push = requests.post(url, json=odds_data)

                serializer.data['odds'].update({'handicap_value' : handicap_value})
                bet_data = {"room": "bets", "event": "order", "data": serializer.data }
                bet_push = requests.post(url, json=bet_data)

                return Response(serializer.data, status=status.HTTP_201_CREATED)
            #return error if data didn't passed the serialization.
            response['errors'] = serializer.errors
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

class CancelledBetsViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = BetPlacement.objects.all()

    def datevalidation(self, start_date, end_date):
        if not start_date and not end_date:
            raise ParseError('Date range is missing.')

        if not start_date:
            raise ParseError('Date from is missing.')

        if not end_date:
            raise ParseError('Date to is missing.')

        if end_date < start_date:
            raise ParseError('Invalid date range.')

    def list(self, request):
        partner_id = request.query_params.get('partner_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        member_code = request.query_params.get('member_code', False)
        start_date = request.query_params.get('date_from', False)
        end_date = request.query_params.get('date_to', False)
        wager_no = request.query_params.get('wager_no', False)
        event_id = request.query_params.get('event_id', False)
        qstatus = request.query_params.get('status')

        bet_status = ["confirmed"]

        queryset = BetPlacement.objects.all()
        combo_bets = ComboBets.objects.all()

        if partner_id:
            queryset = queryset.filter(partner_id=partner_id).allow_filtering()

        if game_type_id:
            queryset = queryset.filter(game_type_id=game_type_id).allow_filtering()

        if member_code:
            queryset = queryset.filter(member_code=member_code).allow_filtering()

        if wager_no:
            queryset = queryset.filter(id=wager_no)

        if event_id:
            if event_id:
                try:
                    int(event_id)
                except ValueError:
                    raise ParseError('Event id is invalid.')

            queryset = queryset.filter(event_id=event_id).allow_filtering()

        if  start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - datetime.timedelta(hours=8)
            end_date = datetime.datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - datetime.timedelta(hours=8)
            queryset = queryset.filter(date_created__gte=start_date, date_created__lte=end_date).allow_filtering()


        if qstatus:
            if qstatus == 'cancelled':
                bet_status = ['cancelled']
                queryset = queryset.filter(status__in=bet_status).allow_filtering()
        else:
            queryset = queryset.filter(status__in=bet_status).allow_filtering()

        bet_data = []
        combo_data = []
        combo_bets = {}
        cb_data = {}
        combo_bets_ids = []

        for row in queryset.limit(None):
            if not row.combo_status:
                bet_data.append(dict(row))
            elif row.combo_status:
                combo_bet_id = str(row.combo_bet_id)
                if combo_bet_id not in combo_bets:
                    combo_bets[combo_bet_id] = []
                combo_bets[combo_bet_id].append(row)

        for cb in combo_bets:
            combo = ComboBets.objects.get(id=cb)
            combo_dict = dict(combo)
            combo_dict.pop('id')
            combo_dict.pop('status')
            combo_dict.pop('cancel_date')
            combo_dict.pop('result')
            combo_dict.pop('settlement_date_created')
            combo_dict.pop('date_created')
            combo_dict.pop('winnings')
            combo_dict.pop('partner_account', None)

            for bt in combo_bets[cb]:
                combo_bet = dict(bt)
                combo_data.append({**combo_bet, **combo_dict})

        serializer = CancelBetsSerializer([*bet_data, *combo_data])
        return Response(serializer.data, status=status.HTTP_200_OK)

class MarketOddsLogsViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = CassAuditLogs.objects.all()

    def datevalidation(self, start_date, end_date):
        if not start_date and not end_date:
            raise ParseError('Date range is missing.')

        if not start_date:
            raise ParseError('Date from is missing.')

        if not end_date:
            raise ParseError('Date to is missing.')

        if end_date < start_date:
            raise ParseError('Invalid date range.')

    def list(self, request):
        odds_id = request.query_params.get('odds_id')

        cass_host = settings.DATABASES['cassandra']['HOST']
        cluster = Cluster([cass_host])
        session = cluster.connect('esports')

        odds = 'odds '

        if odds_id:
           odds = 'odds {}'.format(odds_id)

        query = "SELECT * FROM audit_logs WHERE activity LIKE '%{}'".format(odds)
        statement = SimpleStatement(query)
        data = [{
            'id' : row.id,
            'activity' : row.activity,
            'activity_type' : row.activity_type,
            'activity_data' : row.activity_data,
            'user' : row.user,
            'date_created' : row.date_created
        } for row in session.execute(statement)]

        serializer = AuditLogsSerializer(data)

        return Response(sorted(serializer.data, key=lambda k: k['date_created']), status=status.HTTP_200_OK)

