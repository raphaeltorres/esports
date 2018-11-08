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
from .serializer import *
from role.serializer import UserSerializer, AuditLogsSerializer
from esports.authentication import *
from cassandra.util import datetime_from_uuid1, uuid_from_time
from datetime import timedelta
from cass.models import *
from django.conf import settings
from cassandra.query import SimpleStatement
from cassandra.cluster import Cluster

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
            if bet:
                queryset = BetPlacement.objects.get(id=pk)
                serializer = BetsSerializer(queryset, data=request.data, context={'request': request})
                if serializer.is_valid():
                    serializer.save()
                    return Response(queryset, status=status.HTTP_200_OK)
                #return error if data didn't passed the serialization.
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        return Response('Bet id not found.', status=status.HTTP_404_NOT_FOUND)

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
                    serializer.save()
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
                serializer.save()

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
            # queryset = queryset.filter(created_at__gte=uuid_from_time(start_date), created_at__lte=uuid_from_time(end_date)).allow_filtering()
            queryset = queryset.filter(date_created__gte=start_date, date_created__lte=end_date).allow_filtering()

        if qstatus:
            if qstatus == 'all':
                bet_status.append('cancelled')

            if qstatus == 'cancelled':
                bet_status = ['cancelled']

            data = [dict(row) for row in queryset if row.status in bet_status]
        else:
            queryset = queryset.filter(status__in=bet_status).allow_filtering()
            data = [dict(row) for row in queryset]
        
        serializer = CancelBetsSerializer(data)
        datetime_from_uuid1(uuid_from_time(time.time()+28800)).strftime('%Y%m%d%H%M%S')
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

