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
from django.core.exceptions import ObjectDoesNotExist
from django.http import Http404
from competition.models import *
from ..serializer import *
from ..filters import *
from django.db.models import Q
from datetime import timedelta

class CompetitionViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a competition.
    """
    model = Competition
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = CompetitionSerializer
    filter_class = CompetitionFilter
    filter_fields = ('id','game_type_id','name')
    queryset = Competition.objects.all().order_by('name')

    def create(self, request):
        response = {}
        serializer = CompetitionSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

class CompetitionUnsettledViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a competition.
    """
    model = Competition
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = CompetitionSerializer
    filter_class = CompetitionFilter
    filter_fields = ('id','game_type_id','name')
    queryset = Competition.objects.filter(
        event__odds_event__bet_selection_won__isnull=True).exclude(event__odds_event__isnull=True).order_by('name').distinct()

class EventViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a event.
    """
    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = EventSerializer
    queryset = Event.objects.all().order_by('order_number')
    filter_class = EventFilter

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
        competition_name = request.query_params.get('competition_name')
        game_name = request.query_params.get('game_name')
        start_date = request.query_params.get('from_date')
        end_date = request.query_params.get('to_date')
        
        queryset = Event.objects.extra(select={'event_ph_date': "convert_tz(event_date,'+00:00','+08:00')"}).all().order_by('order_number')

        if game_name:
            queryset = queryset.filter(competition__game_type__name__contains=game_name)

        if competition_name:
            queryset = queryset.filter(competition__name__contains=competition_name)

        if start_date and end_date:
            self.datevalidation(start_date, end_date)
            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            # events = [row.id for row in queryset if start_date.strftime('%Y%m%d%H%M%S') <= row.event_ph_date.strftime('%Y%m%d%H%M%S') <= end_date.strftime('%Y%m%d%H%M%S')]
            # queryset = queryset.filter(id__in=events)
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        serializer = EventSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def create(self, request):
        response = {}
        serializer = EventSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

class ParticipantViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a event.
    """
    model = Participant
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = ParticipantSerializer
    filter_class = ParticipantFilter
    filter_fields = ('id','status','game_type_id','name')
    queryset = Participant.objects.all().order_by('name')

class OddsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = Odds
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET',]
    serializer_class = OddsSerializer
    queryset = Odds.objects.all().order_by('id')

    def create(self, request):
        response = {}
        serializer = OddsSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

class EventResultingViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a event.
    """
    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = EventSerializer
    queryset = Event.objects.all().order_by('order_number')

    def retrieve(self, request, pk):
        response = {}

        try:
            event = Event.objects.get(pk=pk)
            for row in event.odds_event.exclude(market_option='match'):
                if (sum(row.total_bets_home) > 0 or sum(row.total_bets_away) > 0 or sum(row.total_bets_draw) > 0) or row.bet_type.id == 1:
                   row.status = 'resulting'
                else:
                    row.status = 'closed'
                row.save()

            for match in event.odds_event.filter(market_option='match'):
                match.status = 'resulting'
                match.save()

            serializer = EventSerializer(event)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            return Response({'event' : 'Event not found.'}, status=status.HTTP_404_NOT_FOUND)

class ResultProcessingViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = ListResultProcessingSerializer

    def get_queryset(self):
        return Event.objects.prefetch_related('odds_event','resultprocessing_event').order_by('id')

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
        game_type_id = request.query_params.get('game_type_id')
        competition_id = request.query_params.get('competition_id')
        event_id = request.query_params.get('event_id')
        start_date = request.query_params.get('from_date', False)
        end_date = request.query_params.get('to_date', False)
        settlement_status = request.query_params.get('status', False)

        queryset = self.get_queryset()

        if event_id:
            queryset = queryset.filter(id=event_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type__id=game_type_id)

        if competition_id:
            queryset = queryset.filter(competition__id=competition_id)

        if start_date and end_date:
            self.datevalidation(start_date, end_date)
            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if settlement_status:
            if settlement_status.lower() == 'settled':
                queryset = queryset.filter(resultprocessing_event__settlement_status='Processed')
            elif settlement_status.lower() == 'unsettled':
                queryset = queryset.filter(Q(resultprocessing_event__settlement_status='Opened') | Q(resultprocessing_event__isnull=True))

        serializer = ListResultProcessingSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def create(self, request):
        response = {}
        serializer = ResultProcessingV2Serializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            event = serializer.data['event_id']
            queryset = Event.objects.filter(pk=event)
            result = ListResultProcessingSerializer(queryset, many=True)
            return Response(result.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)