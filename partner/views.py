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
from partner.filters import PartnerAccountFilter
from .serializer import *
from report.serializer import WagerEnquirySerializer
from .models import *
from competition.models import ResultProcessing
import requests , json

class PartnerViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all partners, create and update partner.
    """
    model = Partner
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = PartnerSerializer
    queryset = Partner.objects.all()

class PartnerAccountViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all partners account, create and update accounts.
    """
    model = PartnerAccount
    permission_classes = [IsAuthenticated, IsAdminUser,]
    filter_class = PartnerAccountFilter
    serializer_class = PartnerAccountSerializer
    queryset = PartnerAccount.objects.all()

class AccountCategoryViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all partners account, create and update accounts.
    """
    model = AccountCategory
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = AccountCategorySerializer
    queryset = AccountCategory.objects.all()

class BetsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = Bets
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = BetSerializer
    queryset = Bets.objects.all()

    def create(self, request):
        response = {}
        serializer = BetSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()

            headers = {'content-type': 'application/json'}
            url = 'http://13.251.99.15:7001/joinPush'

            odds_data = {"room" : "odds", "event": "update", "data" : serializer.data.pop('odds') }
            bet_data = {"room": "bets", "event": "order", "data": serializer.data }
            bet_push = requests.post(url, json=bet_data)
            odds_push = requests.post(url, json=odds_data)

            print(bet_push.status_code, odds_push.status_code)

            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

class CancelledBetsViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Bets
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = WagerEnquirySerializer
    queryset = Bets.objects.filter(status="confirmed")

class BetSettlement(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = ResultProcessing
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = BetSettlementSerializer
    queryset = ResultProcessing.objects.filter(settlement_status="Opened")