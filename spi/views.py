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
from transaction.serializer import TransferStatusSerializer
from competition.models import ResultProcessing
from partner.models import PartnerAccount
from cass.models import *
from esports.authentication import *
from rest_framework.permissions import AllowAny
import re


class SPIBetTransactionViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all of balance
    """
    model = PartnerAccount
    authentication_classes = (GameTokenAuthentication, )
    serializer_class = FreezeSerializer
    queryset = PartnerAccount.objects.all()
    
    def list(self, request):
        member_id = request.query_params.get('member', False)
        queryset = PartnerAccount.objects.filter(partner_account__id=request.user.id)

        bets = BetPlacement.objects.filter(partner_id=request.user.id)

        if member_id:
            try:
                member = queryset.filter(member_code=member_id).get()
                bets = bets.filter(partner_account=member.id).allow_filtering()
            except ObjectDoesNotExist:
                return Response({'errors' : {'member' : ['Member not found.']}}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = BetTransactionSerializer([dict(row) for row in bets], many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class SPITransferStatusViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    List all of transactions
    """
    model = Transaction
    authentication_classes = (GameTokenAuthentication, )
    serializer_class = TransferStatusSerializer
    queryset = Transaction.objects.all()

    def list(self, request):
        reference_no = request.query_params.get('reference_no', False)
        operator_id = request.query_params.get('operator_id')

        if operator_id:
            if int(operator_id) != request.user.id:
                return Response({'errors' : {'operator_id' : ['Invalid operator id.']}}, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({'errors' : {'operator_id' : ['This field is required.']}}, status=status.HTTP_400_BAD_REQUEST)

        queryset = Transaction.objects.filter(member__partner_account__id=request.user.id).order_by('-date_created')

        if reference_no:
            queryset = queryset.filter(reference_no=reference_no)

        serializer = TransferStatusSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class FreezePartnerAccountViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):

    model = PartnerAccount
    authentication_classes = (GameTokenAuthentication, )
    serializer_class = FreezeSerializer
    queryset = PartnerAccount.objects.all()

    def create(self, request, *args, **kwargs):
        try:
            member = request.data.get('member')
            operator_id = request.data.get('operator_id')
            print(member)
            print(operator_id)
            
            if operator_id:
                if int(operator_id) != request.user.id:
                    return Response({'errors' : {'operator_id' : ['Invalid operator id.']}}, status=status.HTTP_400_BAD_REQUEST)
            else:
                return Response({'errors' : {'operator_id' : ['This field is required.']}}, status=status.HTTP_400_BAD_REQUEST)
            
            partner_account = PartnerAccount.objects.get(partner_account__id=request.user.id, member_code=member)
            serializer = FreezeSerializer(partner_account, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except ObjectDoesNotExist:
        	return Response({'errors' : {'member' : ['Member not found.']}}, status=status.HTTP_404_NOT_FOUND)

class LogoutPartnerAccountViewSet(viewsets.GenericViewSet):

    model = PartnerAccount
    authentication_classes = (GameTokenAuthentication, )
    serializer_class = FreezeSerializer
    queryset = PartnerAccount.objects.all()

    def create(self, request, *args, **kwargs):
        try:
            member = request.data.get('member')
            operator_id = request.data.get('operator_id')
            
            if operator_id:
                if int(operator_id) != request.user.id:
                    return Response({'errors' : {'operator_id' : ['Invalid operator id.']}}, status=status.HTTP_400_BAD_REQUEST)
            else:
                return Response({'errors' : {'operator_id' : ['This field is required.']}}, status=status.HTTP_400_BAD_REQUEST)

            partner_account = PartnerAccount.objects.get(partner_account__id=request.user.id, member_code=member)
            PartnerToken.objects.create(** {'partner_account' : partner_account})
            return Response({'message' : 'Member has been logout.'}, status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            return Response({'errors' : {'member' : ['Member not found.']}}, status=status.HTTP_404_NOT_FOUND)


        