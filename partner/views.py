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
from .serializer import *
from .models import *

class PartnerViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """
    List all partners, create and update partner.
    """
    model = Partner
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = PartnerSerializer
    queryset = Partner.objects.all()

class PartnerAccountViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """
    List all partners account, create and update accounts.
    """
    model = PartnerAccount
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = PartnerAccountSerializer
    queryset = PartnerAccount.objects.all()

class BetsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):

    model = Bets
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = BetSerializer
    queryset = Bets.objects.all()
