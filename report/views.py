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
from partner.models import Partner
from .serializer import WagerReportSerializer
from .filters import WagerReportFilter


class InstantBet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
	
	model = Partner
	permission_classes = [IsAuthenticated, IsAdminUser,]
	serializer_class = WagerReportSerializer
	queryset = Partner.objects.all()

class WagerReportViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
	
	model = Partner
	permission_classes = [IsAuthenticated, IsAdminUser,]
	serializer_class = WagerReportSerializer
	queryset = Partner.objects.all()
	filter_class = WagerReportFilter