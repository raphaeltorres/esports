from django.shortcuts import render
from rest_framework import viewsets, mixins, filters, status
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.response import Response
from partner.models import PartnerAccount
from .serializer import *


class TransactionViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all of transactions
    """
    model = Transaction
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = TransactionSerializer
    queryset = Transaction.objects.all()


class BalanceViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all of balance
    """
    model = Balance
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = BalanceSerializer
    queryset = Balance.objects.all()

    def list(self, request):
    	member_id = request.query_params.get('member', False)
    	# queryset = Balance.objects.filter(member=member_id).aggregate(Sum('balance'))
    	queryset = Balance.objects.values(
    		'member','operator_id','currency').annotate(balances=Sum('balance')).order_by('member')

    	if member_id:
    		queryset = queryset.filter(member__member_code=member_id)
    
    	serializer = BalanceSerializer(queryset, many=True)
    	return Response(serializer.data, status=status.HTTP_200_OK)
