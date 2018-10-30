import datetime, requests, re
from django.db import connections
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
from role.serializer import UserSerializer
from esports.authentication import *
from datetime import timedelta
from partner.models import *
from transaction.models import *
from cass.models import *
import json

# Create your views here.
class PartnerAccountBalanceViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = PartnerAccount.objects.all()
    serializer_class = UserSerializer

    def list(self, request):
    	json_file = []
    	for row in PartnerAccount.objects.filter(partner_account=1):
            transaction = row.transaction_partner_account.exclude(transaction_type__in=['unsettle'])

            member_win = BetPlacement.objects.filter(member_code=row.member_code, result='win').allow_filtering()
            member_loss = BetPlacement.objects.filter(member_code=row.member_code, result='win').allow_filtering()

            earnings = []
            deposit = []
            withdraw = []
            bets = []

            for trn in transaction:
                if trn.transaction_type == 'deposit':
                    deposit.append(trn.amount)
                elif trn.transaction_type == 'withdraw':
                    withdraw.append(trn.amount)
                elif trn.transaction_type == 'win' or trn.transaction_type == 'draw':
                    earnings.append(trn.amount)
                elif trn.transaction_type == 'cancel':
                    earnings.append(trn.amount)
                elif trn.transaction_type == 'bet':
                    bets.append(trn.amount)

            computed_amount = round((sum(earnings) + sum(deposit)) - (sum(withdraw) + sum(bets)),2)
            current_balance = round(row.wallet_balance,2)

            if computed_amount != current_balance:
                print('{}: [{}:{}]'.format(row.member_code, current_balance ,computed_amount))
                json_file.append({
                    'member_code' : row.member_code,
                    'computed_amount' : computed_amount,
                    'current_balance' : current_balance,
                    'total_deposit' : sum(deposit),
                    'total_withdrawal' : round((sum(withdraw) + sum(bets)),2),
                    'total_win_loss' : sum(member_win.values_list('bet_amount', flat=True))  + sum(member_loss.values_list('bet_amount', flat=True))
                })
    	return Response(json_file, status=status.HTTP_200_OK)

class NegativeAccountBalanceViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = PartnerAccount.objects.all()
    serializer_class = UserSerializer

    def list(self, request):
    	json_file = []
    	for row in PartnerAccount.objects.filter(partner_account=1):
            transaction = row.transaction_partner_account.exclude(transaction_type__in=['unsettle'])

            member_win = BetPlacement.objects.filter(member_code=row.member_code, result='win').allow_filtering()
            member_loss = BetPlacement.objects.filter(member_code=row.member_code, result='win').allow_filtering()

            earnings = []
            deposit = []
            withdraw = []
            bets = []

            for trn in transaction:
                if trn.transaction_type == 'deposit':
                    deposit.append(trn.amount)
                elif trn.transaction_type == 'withdraw':
                    withdraw.append(trn.amount)
                elif trn.transaction_type == 'win' or trn.transaction_type == 'draw':
                    earnings.append(trn.amount)
                elif trn.transaction_type == 'cancel':
                    earnings.append(trn.amount)
                elif trn.transaction_type == 'bet':
                    bets.append(trn.amount)

            computed_amount = round((sum(earnings) + sum(deposit)) - (sum(withdraw) + sum(bets)),2)
            current_balance = round(row.wallet_balance,2)

            if current_balance < 0:
                print('{}: [{}:{}]'.format(row.member_code, current_balance ,computed_amount))
                json_file.append({
                    'member_code' : row.member_code,
                    'computed_amount' : computed_amount,
                    'current_balance' : current_balance,
                    'total_deposit' : sum(deposit),
                    'total_withdrawal' : round((sum(withdraw) + sum(bets)),2),
                    'total_win_loss' : sum(member_win.values_list('bet_amount', flat=True))  + sum(member_loss.values_list('bet_amount', flat=True))
                })
    	return Response(json_file, status=status.HTTP_200_OK)

class WrongPayoutViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = PartnerAccount.objects.all()
    serializer_class = UserSerializer

    def list(self, request):
        json_file = []
        
        transaction = Transaction.objects.filter(date_created__range=['2018-10-19 00:00:00', '2018-10-22 23:59:59'], transaction_type='win')

        for row in transaction:
            bets = BetPlacement.objects.get(id=row.reference_no)
            winnings = round(bets.winnings, 2)

            if winnings != row.balance_transaction.balance:
                row.amount = winnings
                row.balance_transaction.balance = winnings
                row.balance_transaction.save()
                row.save()

                json_file.append({
                    'reference_no' : row.reference_no,
                    'transaction_amount' : row.amount,
                    'correct_amount' : winnings,
                    'date' : row.date_created
                })

        return Response(json_file, status=status.HTTP_200_OK)