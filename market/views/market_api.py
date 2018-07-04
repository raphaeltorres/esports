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
import datetime

class MarketOddsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all event odds market
    """
    model = Odds
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketOddsSerializer
    queryset = Odds.objects.all().order_by('id')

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
    queryset = Event.objects.all().order_by('id')
    filter_class = MarketStraightFilter

    def retrieve(self, request, pk=None):
        try:
            event = Event.objects.get(pk=pk)
            serializer = MarketStraightDetailSerializer(event)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            raise Http404 

class MarketLiveViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    queryset = Event.objects.filter(event_date__gte=datetime.datetime.now()).order_by('id')
    filter_class = MarketStraightFilter

    def retrieve(self, request, pk=None):
        try:
            event = Event.objects.filter(event_date__gte=datetime.datetime.now()).get(pk=pk)
            serializer = MarketStraightDetailSerializer(event)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            raise Http404 

class MarketKeepViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    queryset = Event.objects.filter(event_date__lte=datetime.datetime.now()).order_by('id')
    filter_class = MarketStraightFilter

    def retrieve(self, request, pk=None):
        try:
            event = Event.objects.filter(event_date__lte=datetime.datetime.now()).get(pk=pk)
            serializer = MarketStraightDetailSerializer(event)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            raise Http404 


