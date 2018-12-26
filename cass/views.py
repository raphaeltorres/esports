import datetime, requests, re
from django.shortcuts import render
from django.http import Http404
from rest_framework.response import Response
from rest_framework import viewsets, mixins, filters, status
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.decorators import detail_route, list_route
from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from django.core.exceptions import ObjectDoesNotExist
from django.contrib.auth.models import User
from game.models import GameSettings
from .serializer import *
from role.serializer import UserSerializer, AuditLogsSerializer
from esports.authentication import *
from cassandra.util import datetime_from_uuid1, uuid_from_time
from datetime import timedelta
from cass.models import *
from django.conf import settings
from cassandra.query import SimpleStatement
from cassandra.cluster import Cluster
from functools import reduce
import math
from .exceptions import InsufficientWalletBalance

# Create your views here.
class BetsViewSet(mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = BetPlacement.objects.all()
    serializer_class = UserSerializer

    def retrieve(self, request, pk):
        uuid_patern = re.compile(r'^[\da-f]{8}-([\da-f]{4}-){3}[\da-f]{12}$', re.IGNORECASE)

        if uuid_patern.match(pk):
            bet = BetPlacement.objects.filter(id=pk)
            if bet:
                return Response(BetPlacement.objects.get(id=pk), status=status.HTTP_200_OK)
        return Response('Bet id not found.', status=status.HTTP_404_NOT_FOUND)

    def list(self, request):
        queryset = [dict(row) for row in BetPlacement.objects.all()]
        serializer = BetsSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def update(self, request, pk, *args, **kwargs):
        uuid_patern = re.compile(r'^[\da-f]{8}-([\da-f]{4}-){3}[\da-f]{12}$', re.IGNORECASE)

        if uuid_patern.match(pk):
            bet = BetPlacement.objects.filter(id=pk)
            # combo_bets = ComboBets.objects.filter(id=pk)

            if bet:
                queryset = bet.first()
                serializer = BetsSerializer(queryset, data=request.data, context={'request': request})
                if serializer.is_valid():
                    serializer.save()
                    return Response(queryset, status=status.HTTP_200_OK)
                #return error if data didn't passed the serialization.
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            # if combo_bets:
            #     combo_bet = combo_bets.first()
            #     serializer = ComboBetsSerializer(combo_bet, data=request.data, context={'request': request})
            #     if serializer.is_valid():
            #         serializer.save()
            #         return Response(combo_bet, status=status.HTTP_200_OK)
            #     #return error if data didn't passed the serialization.
            #     return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        return Response('Bet id not found.', status=status.HTTP_404_NOT_FOUND)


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
        obj = []
        odds = []
        bet_amount = 0
        response = {}
        url = settings.SOCKET_URL
        headers = {'content-type': 'application/json'}

        bulk = isinstance(request.data, list)

        if bulk:
            max_combo_payout = GameSettings.objects.filter(setting_key='max_combo_payout').first()

            # Minimum ticket validation
            if not len(request.data) >= 3:
                response['errors'] = {'ticket_count' : ['至少3张门票']}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)

            odds_id = [row['odds_id'] for row in request.data]
            event = Event.objects.filter(odds_event__id__in=odds_id).distinct()

            # Different event validation
            if not len(request.data) == event.count():
                response['errors'] = {'event' : ['你不能赌相同的事件']}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)

            errors = []
            for data in request.data:
                data['partner_account'] = request.user.id
                serializer = PlaceBetSerializer(data=data, context={'request': request})
                if serializer.is_valid():
                    odds.append(data['odds'])
                    bet_amount = data['bet_amount']
                    pass
                else:
                    response['errors'] = serializer.errors
                    errors.append(serializer.errors)
                    #return error if data didn't passed the serialization.
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)

            validate_combo_odds = math.floor(reduce(lambda x, y: x*y, [row for row in self.euro_odds(odds)])*100)/100
            validate_max_payout = round(bet_amount * validate_combo_odds,2)

            #Max Combo Payour Validation
            if validate_max_payout > max_combo_payout.setting_value and validate_max_payout >= max_combo_payout.setting_value:
                response['errors'] = {'max_combo_payout' : ['最高组合奖金不应超过 {}.'.format(max_combo_payout.setting_value)]}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)

            combo_bets = ComboBets()
            combo_bets.status = 'confirmed'
            combo_odds = validate_combo_odds
            combo_amount = bet_amount
            combo_winnings = combo_amount * combo_odds

            combo_bets.combo_odds = combo_odds
            combo_bets.combo_amount = combo_amount
            combo_bets.winnings = round(combo_winnings,2)

            for data in request.data:
                data['partner_account'] = request.user.id
                data['combo_id'] = str(combo_bets.id)
                serializer = PlaceBetSerializer(data=data, context={'request': request})
                if serializer.is_valid():
                    serializer.save()
                    srl = serializer.data
                    srl.update({
                        'combo_id' : str(combo_bets.id),
                        'combo_odds' : combo_odds,
                        'combo_amount' :  combo_amount
                    })
                    obj.append(srl)

            combo_bets.save()
            combo_bets.deduct_wallet(request.user.id)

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
                print(row)

            return Response(obj, status=status.HTTP_201_CREATED)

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
            has_errors = False
            for data in request.data:
                data['partner_account'] = request.user.id
                serializer = PlaceBetSerializer(data=data, context={'request': request})
                if serializer.is_valid():
                    try:
                        serializer.save()
                    except InsufficientWalletBalance:
                        obj.append({
                            'odds_id': serializer.initial_data.get('odds_id'),
                            'errors': {
                                'partner_account': ['钱包余额不足']
                            },
                        })
                        has_errors = True
                        continue

                    obj.append(serializer.data)
                else:
                    has_errors = True
                    obj.append({
                        'odds_id': serializer.initial_data.get('odds_id'),
                        'errors': serializer.errors,
                    })

            for row in obj:
                if 'errors' in row:
                    continue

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

            return Response(
                obj,
                status=(
                    status.HTTP_201_CREATED
                    if not has_errors
                    else status.HTTP_400_BAD_REQUEST
                )
            )
        else:
            request.data['partner_account'] = request.user.id
            serializer = PlaceBetSerializer(data=request.data, context={'request': request})
            if serializer.is_valid():
                try:
                    serializer.save()
                except InsufficientWalletBalance:
                    response['errors'] = {
                        'partner_account': ['钱包余额不足']
                    }
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)

                bet_handicap = serializer.data['odds'].pop('bet_handicap_value')
                handicap_value = serializer.data['odds'].pop('handicap_value')

                serializer.data['odds'].update({'handicap_value' : bet_handicap})
                odds_data = {"room" : "odds", "event": "update", "data" : serializer.data['odds'] }
                odds_push = requests.post(url, json=odds_data)

                print(odds_push.json())

                serializer.data['odds'].update({'handicap_value' : handicap_value})
                bet_data = {"room": "bets", "event": "order", "data": serializer.data }
                bet_push = requests.post(url, json=bet_data)

                print(odds_push.json())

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
            uuid_patern = re.compile(r'^[\da-f]{8}-([\da-f]{4}-){3}[\da-f]{12}$', re.IGNORECASE)
            if uuid_patern.match(wager_no) is not None:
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

            start_date = datetime.datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(date_created__gte=start_date, date_created__lte=end_date).allow_filtering()

        # cancelled_bet = None
        # confirmed_bet = None

        if qstatus:
            if qstatus == 'all':
                bet_status.append('cancelled')

            if qstatus == 'cancelled':
                bet_status = ['cancelled']

            data = [dict(row) for row in queryset if row.status in bet_status]
        else:
            queryset = queryset.filter(status__in=bet_status).allow_filtering()
            data = [dict(row) for row in queryset]

        combo_data = []
        # combo_bets = [str(row.combo_bet_id) for row in queryset.filter(combo_status=True) if row.combo_bet_id not in combo_bets]
        # for cb in list(set(combo_bets)):
        #     combo = ComboBets.objects.get(id=cb)
        #     combo_bt = queryset.filter(combo_bet_id=cb).allow_filtering()

        #     combo_dict = dict(combo_bt.first())
        #     combo_bet = dict(combo)
        #     combo_data.append({**combo_dict, **combo_bet})

        # if qstatus == 'cancelled':
        #     combo_data = [item for item in combo_data if item['status'] == 'cancelled']

        serializer = CancelBetsSerializer([*data, *combo_data])
        return Response(serializer.data, status=status.HTTP_200_OK)

# class CancelledBetsViewSet(viewsets.GenericViewSet):
#     permission_classes = [IsAuthenticated, IsAdminUser,]
#     queryset = BetPlacement.objects.all()

#     def datevalidation(self, start_date, end_date):
#         if not start_date and not end_date:
#             raise ParseError('Date range is missing.')

#         if not start_date:
#             raise ParseError('Date from is missing.')

#         if not end_date:
#             raise ParseError('Date to is missing.')

#         if end_date < start_date:
#             raise ParseError('Invalid date range.')

#     def list(self, request):
#         partner_id = request.query_params.get('partner_id', False)
#         game_type_id = request.query_params.get('game_type_id', False)
#         member_code = request.query_params.get('member_code', False)
#         start_date = request.query_params.get('date_from', False)
#         end_date = request.query_params.get('date_to', False)
#         wager_no = request.query_params.get('wager_no', False)
#         event_id = request.query_params.get('event_id', False)
#         qstatus = request.query_params.get('status')

#         bet_status = ["confirmed"]

#         queryset = BetPlacement.objects.all()
#         combo_bets = ComboBets.objects.all()

#         if partner_id:
#             queryset = queryset.filter(partner_id=partner_id).allow_filtering()

#         if game_type_id:
#             queryset = queryset.filter(game_type_id=game_type_id).allow_filtering()

#         if member_code:
#             queryset = queryset.filter(member_code=member_code).allow_filtering()

#         if wager_no:
#             uuid_patern = re.compile(r'^[\da-f]{8}-([\da-f]{4}-){3}[\da-f]{12}$', re.IGNORECASE)
#             if uuid_patern.match(wager_no) is not None:
#                 queryset = queryset.filter(id=wager_no)

#         if event_id:
#             if event_id:
#                 try:
#                     int(event_id)
#                 except ValueError:
#                     raise ParseError('Event id is invalid.')

#             queryset = queryset.filter(event_id=event_id).allow_filtering()

#         if  start_date and end_date:
#             self.datevalidation(start_date, end_date)

#             start_date = datetime.datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
#             end_date = datetime.datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
#             queryset = queryset.filter(date_created__gte=start_date, date_created__lte=end_date).allow_filtering()

#         bet_list = list(queryset)

#         if qstatus:
#             data = [row for row in bet_list if row['combo_bet_status'] == 0 and row['status'] == 'confirmed']

#             if qstatus == 'all':
#                 data = [row for row in bet_list if row['combo_bet_status'] == 0]
#             if qstatus == 'cancelled':
#                 data = [row for row in bet_list if row['status'] == 'cancelled' and row['combo_bet_status'] == 0]
#         else:
#             # data = [row for row in bet_list if row['combo_bet_status'] == 0 and row['status'] == 'confirmed']
#             data = [row for row in bet_list if row['status'] == 'confirmed']

#         combo_data = []
#         #combo bets release - Dec 1
#         # combo_bet_list = list(combo_bets)
#         # combo_bet_id = [str(row.combo_bet_id) for row in bet_list if row.combo_bet_status == 1 and row.combo_bet_id not in combo_bets]

#         # for cb in list(set(combo_bet_id)):
#         #     combo_bets_data = []
#         #     cbstatus = ['confirmed','settled','cancelled']

#         #     if qstatus:
#         #         if qstatus == 'confirmed':
#         #             cbstatus = ['confirmed']
#         #         elif qstatus == 'cancelled':
#         #             cbstatus = ['cancelled']

#         #     combo = next((item for item in combo_bet_list if str(item['id']) == cb and item['status'] in cbstatus), False)
#         #     combo_bt = queryset.filter(combo_bet_id=cb).allow_filtering()

#         #     if combo:
#         #         combo_dict = dict(combo_bt.first())
#         #         combo_bet = dict(combo)
#         #         combo_data.append({**combo_dict, **combo_bet})

#         serializer = CancelBetsSerializer([*data, *combo_data])
#         return Response(serializer.data, status=status.HTTP_200_OK)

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

