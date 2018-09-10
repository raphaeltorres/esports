import django_filters
from django.shortcuts import render
from django.contrib.auth import authenticate
from rest_framework.parsers import JSONParser
from rest_framework import filters
from rest_framework import viewsets, mixins, filters, status
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.decorators import detail_route, list_route
from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from django.http import Http404
from market.filters import MarketTypeFilter, MarketProfileSettingFilter, MarketStraightFilter
from market.models import *
from competition.models import *
from ..serializer import *
from ..serializer_live import *
from ..serializer_keep import *
from datetime import datetime, timedelta

class MarketOddsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all event odds market
    """
    model = Odds
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketOddsSerializer
    queryset = Odds.objects.all().order_by('id')

class EventOddsViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = EventOddsSerializer
    queryset = Event.objects.all().order_by('id')
    filter_class = MarketStraightFilter

class MarketTypeViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a new bet type.
    """
    model = MarketType
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketTypeSerializer
    filter_class = MarketTypeFilter
    filter_fields = ('game_type_id')
    queryset = MarketType.objects.all().order_by('id')

    def retrieve(self, request, pk=None):
        response = {}
        
        try:
            market = MarketType.objects.get(pk=pk)
            serializer = MarketTypeSerializer(market)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except MarketType.DoesNotExist:
            raise Http404

class MarketProfileSettingViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a new bet type.
    """
    model = MarketProfileSetting
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketProfileSerializer
    filter_class = MarketProfileSettingFilter
    filter_fields = ('game_type_id')
    queryset = MarketProfileSetting.objects.all().order_by('id')

class MarketStraightViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    queryset = Event.objects.filter(status=True).order_by('id')
    filter_class = MarketStraightFilter

    def retrieve(self, request, pk=None):
        try:
            event = Event.objects.get(pk=pk)
            result_process = event.resultprocessing_event.all().first()
            if result_process and result_process.settlement_status == 'Processed':
                raise Http404
            serializer = MarketStraightDetailSerializer(event)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            raise Http404
    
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
        competition_id = request.query_params.get('competition_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        start_date = request.query_params.get('event_date_from', False)
        end_date = request.query_params.get('event_date_to', False)

        queryset = Event.objects.extra(
                        select={'event_ph_date': "convert_tz(event_date,'+00:00','+08:00')"}
                    ).filter(status=True).exclude(resultprocessing_event__settlement_status='Processed').order_by('competition__name','event_date').distinct()

        if start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            # events = [row.id for row in queryset if start_date.strftime('%Y%m%d%H%M%S') <= row.event_ph_date.strftime('%Y%m%d%H%M%S') <= end_date.strftime('%Y%m%d%H%M%S')]
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if competition_id:
            queryset = queryset.filter(competition=competition_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type=game_type_id)

        serializer = MarketStraightSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class MarketLiveViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    queryset = Event.objects.filter(status=True,event_date__gte=datetime.now()).order_by('id')
    filter_class = MarketStraightFilter

    def retrieve(self, request, pk=None):
        try:
            event = Event.objects.filter(status=True,event_date__gte=datetime.now()).get(pk=pk)
            serializer = MarketStraightDetailSerializer(event)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            raise Http404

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
        competition_id = request.query_params.get('competition_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        start_date = request.query_params.get('event_date_from', False)
        end_date = request.query_params.get('event_date_to', False)

        queryset = Event.objects.extra(
                        select={'event_ph_date': "convert_tz(event_date,'+00:00','+08:00')"}
                    ).filter(event_date__gte=datetime.now()).order_by('competition__name','event_date')

        if start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            # events = [row.id for row in queryset if start_date.strftime('%Y%m%d%H%M%S') <= row.event_ph_date.strftime('%Y%m%d%H%M%S') <= end_date.strftime('%Y%m%d%H%M%S')]
            # queryset = queryset.filter(id__in=events)
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if competition_id:
            queryset = queryset.filter(competition=competition_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type=game_type_id)

        serializer = MarketStraightSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class MarketKeepViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    queryset = Event.objects.filter(event_date__lte=datetime.now()).order_by('id')
    filter_class = MarketStraightFilter

    def retrieve(self, request, pk=None):
        try:
            event = Event.objects.filter(status=True,event_date__lte=datetime.now()).get(pk=pk)
            serializer = MarketStraightDetailSerializer(event)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            raise Http404 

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
        competition_id = request.query_params.get('competition_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        start_date = request.query_params.get('event_date_from', False)
        end_date = request.query_params.get('event_date_to', False)

        queryset = Event.objects.extra(
                        select={'event_ph_date': "convert_tz(event_date,'+00:00','+08:00')"}
                    ).filter(status=True,event_date__lte=datetime.now()).order_by('competition__name','event_date')

        if start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            # events = [row.id for row in queryset if start_date.strftime('%Y%m%d%H%M%S') <= row.event_ph_date.strftime('%Y%m%d%H%M%S') <= end_date.strftime('%Y%m%d%H%M%S')]
            # queryset = queryset.filter(id__in=events)
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if competition_id:
            queryset = queryset.filter(competition=competition_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type=game_type_id)

        serializer = MarketStraightSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)



