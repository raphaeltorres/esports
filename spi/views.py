from .serializer import *
from partner.models import *
import requests, json
from datetime import datetime
from django.shortcuts import render
from django.contrib.auth import authenticate
from django.http import Http404
from django.core.exceptions import ObjectDoesNotExist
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
from partner.filters import PartnerAccountFilter, CancelBetsFilter
from report.serializer import WagerEnquirySerializer
from competition.models import ResultProcessing
from esports.authentication import *
from rest_framework.permissions import AllowAny
import re

class FreezePartnerAccountViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):

    model = PartnerAccount
    authentication_classes = (GameTokenAuthentication, )
    serializer_class = FreezeSerializer
    queryset = PartnerAccount.objects.all()

    def create(self, request, *args, **kwargs):
    
        try:
        	member = request.data.get('member')
        	partner_account = PartnerAccount.objects.get(partner_account__id=request.user.id, member_code=member)
        	serializer = FreezeSerializer(partner_account, data=request.data)
        	if serializer.is_valid():
        		serializer.save()
        		return Response(serializer.data, status=status.HTTP_200_OK)
        	return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except ObjectDoesNotExist:
        	return Response({'errors' : {'member' : ['Invalid member.']}}, status=status.HTTP_400_BAD_REQUEST)

class LogoutPartnerAccountViewSet(viewsets.GenericViewSet):

	model = PartnerAccount
	authentication_classes = (GameTokenAuthentication, )
	serializer_class = FreezeSerializer
	queryset = PartnerAccount.objects.all()

	def create(self, request, *args, **kwargs):
		try:
			member = request.data.get('member')
			partner_account = PartnerAccount.objects.get(partner_account__id=request.user.id, member_code=member)
			PartnerToken.objects.create(** {'partner_account' : partner_account})
			return Response({'message' : 'Member has been logout.'}, status=status.HTTP_200_OK)
		except ObjectDoesNotExist:
			return Response({'errors' : {'member' : ['Invalid member.']}}, status=status.HTTP_400_BAD_REQUEST)


        