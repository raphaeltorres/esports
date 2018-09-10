from django.shortcuts import render
from esports.authentication import *
from django.contrib.auth import authenticate
from rest_framework import filters
from rest_framework import viewsets, mixins, filters, status
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.decorators import detail_route, list_route
from rest_framework.exceptions import ParseError
from rest_framework.response import Response
from rest_framework.views import APIView
from django.http import Http404
from game.models import GameType
from competition.models import Event, Odds
from partner.models import *
from transaction.models import *
from .serializer import *
import datetime, requests,json
from math import floor
from django.db import connection

class TestViewSet(viewsets.GenericViewSet):

    def list(self, request):
        return Response({'token' : 'abc'}, status=status.HTTP_200_OK)

class FeaturedEventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = FeautedEventSerializer

    def get_queryset(self):
        return Event.objects.prefetch_related('home_participant').filter(
        status=True,
        odds_event__bet_type=1,
        odds_event__status__in=["open"],
        odds_event__market_option="match").order_by('event_date').distinct()

    # def list(self, request):
    #     featured_event = []
    #     ids = self.get_queryset()
    #     event = connection.cursor()
    #     sql = """SELECT *,
    #             (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
    #             (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
    #             (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
    #             (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away
    #             FROM event AS ev WHERE ev.id IN ({})""" .format(', '.join(map(str, ids)))
    #     event.execute(sql)
    #     event_desc = event.description

    #     for row in event.fetchall():
    #         raw = dict(zip([col[0] for col in event_desc], row))

    #         featured_event.append({
    #             'participant_home' : raw.get('participant_home'),
    #             # 'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
    #             'participant_away' : raw.get('participant_away')
    #             # 'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
    #         })



    #     # 

    #     # for row in event:
    #     #     cursor = connection.cursor()
    #     #     cursor.execute("SELECT * FROM competition_odds where bet_type_id=1 and event_id={} and status='open' and market_option='match'".format(row.id))
    #     #     desc = cursor.description

    #     #     print(cursor.fetchall())

    #         # featured_event.append({
    #         #     'id' : 'dasdas'
    #         # })

    #     return Response(featured_event, status=status.HTTP_200_OK)

class UpcomingEventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = UpcomingEventSerializer
    queryset = Event.objects.filter(
        status=True,
        odds_event__bet_type=1,
        odds_event__status__in=["open","pause"],
        odds_event__market_option="match").order_by('event_date').distinct()

class LiveEventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = LiveEventSerializer
    queryset = Event.objects.filter(
    	status=True,
        live_stream__isnull=False,
        event_date__lte=datetime.datetime.now(),
        event_closed_date__gte=datetime.datetime.now(),
    	odds_event__status="open",
    	odds_event__market_option="match").exclude(live_stream='').order_by('event_date').distinct()

class EventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = EventSerializer
    queryset = Event.objects.filter(status=True).order_by('event_date')

class ResultEventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = ResultEventSerializer
    queryset = Event.objects.filter(
        status=True, 
        odds_event__status__in=["resulting"],
        odds_event__market_option="match").order_by('-event_closed_date').distinct()

    def list(self, request):
        week_ago = datetime.datetime.now() - datetime.timedelta(days=7)
        events = self.queryset.filter(event_closed_date__range=[week_ago, datetime.datetime.now()])
        serializer = ResEventSerializer(events, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class GameViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = GameType
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = GameSerializer
    queryset = GameType.objects.all().order_by('id')

class GameAdsViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = GameType
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = GameAdsSerializer
    queryset = GameAds.objects.all().order_by('id')

class MemberCurrentViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = PartnerAccount
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MemberSerializer
    queryset = PartnerAccount.objects.all().order_by('id')

class GCTransactionViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all of transactions
    """
    model = Transaction
    authentication_classes = (PartnerAuthentication, )
    serializer_class = GCTransactionSerializer
    queryset = Transaction.objects.all().order_by('-date_created')

    def list(self, request):
        transactions = Transaction.objects.filter(member=request.user.id).exclude(transaction_type='unsettle').order_by('-date_created')
        serializer = GCTransactionSerializer(transactions, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class GameLaunchV2ViewSet(viewsets.GenericViewSet):
    model = Transaction
    serializer_class = GCTransactionSerializer
    queryset = Transaction.objects.all().order_by('-date_created')

    def list(self, request):
        request_params = request.query_params
        token = request_params.get('token', False)
        partner_member_token = request_params.get('partner_member_token', False)

        if token and partner_member_token:
            try:
                partner = Partner.objects.get(auth_token=token)
                response = {
                    'operator_id' : partner.id,
                    'callback' : str(partner.callback)
                }

                headers = {'Authorization': '9a49ee4977441b035b4f135804d610c62c05b359d9b388fd6ee15afcb81f5e9a'}
                
                r = requests.post(str(partner.callback), headers=headers, json={'token': partner_member_token})

                if r.status_code == 200:

                    json_data = r.json()

                    if not json_data:
                        return Response({'errors' : 'Token is invalid.'}, status=status.HTTP_401_UNAUTHORIZED)

                    obj, created = PartnerAccount.objects.get_or_create(
                        partner_account=partner,
                        member_code=json_data['loginName'])

                    token = obj.token

                    if created:
                        obj.category = AccountCategory.objects.get(pk=1)
                        obj.save()
                        partner_token = PartnerToken.objects.create(**{'partner_account' : obj})
                        token = partner_token.token

                    if not created:
                        partner_token = PartnerToken.objects.create(**{'partner_account' : obj})
                        token = partner_token.token

                    return Response({'token' : token}, status=status.HTTP_200_OK)
                elif r.status_code == 500:
                    return Response({'errors' : 'Problem with the operators callback.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                return Response({'errors' : 'Token is invalid.'}, status=status.HTTP_401_UNAUTHORIZED)
            except ObjectDoesNotExist:
                response = {'errors' : 'Token is invalid.'}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)
        else:
            response = {'errors' : 'token and partner_member_token parameter is required.'}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

class GameLaunchViewSet(viewsets.GenericViewSet):
    model = Transaction
    serializer_class = GCTransactionSerializer
    queryset = Transaction.objects.all().order_by('-date_created')

    def list(self, request):
        request_params = request.query_params
        auth = request_params.get('auth', False)
        token = request_params.get('token', False)

        if token:
            try:
                partner = Partner.objects.get(auth_token=token)
                response = {
                    'operator_id' : partner.id,
                    'callback' : str(partner.callback)
                }
                return Response(response, status=status.HTTP_200_OK)
            except ObjectDoesNotExist:
                response = {'errors' : 'Token is invalid.'}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)
        else:
            response = {'errors' : 'Token parameters is required.'}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)


class BetAmountViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    model = Odds
    # serializer_class = BetAmountSerializer
    authentication_classes = (PartnerAuthentication, )
    queryset = Odds.objects.all()

    def retrieve(self, request, pk):
        multiplier = request.user.category.multiplier
        selection = request.query_params.get('selection')

        res = {}

        if not selection:
            response = {'errors' : {'message': 'Please provide a selection.'}}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)
        else:

            odds = Odds.objects.get(pk=pk)

            if isinstance(odds.odds, dict):
                selection_list = [*odds.odds]
                
                if selection not in selection_list:
                    response = {'errors' : {'message': 'Invalid selection. Selections available: {}'.format(selection_list)}}
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)

            res = {'allowed_bet_amount' : floor(odds.allowed_bet_amount(pk, selection, multiplier))}

        return Response(res, status=status.HTTP_200_OK)

