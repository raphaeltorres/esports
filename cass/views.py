import datetime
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
from .serializer import *
from role.serializer import UserSerializer
from esports.authentication import *

# Create your views here.
class BetsViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = BetPlacement.objects.all()

    def list(self, request):
        queryset = [dict(row) for row in etPlacement.objects.all()]
        serializer = CancelBetsSerializer(queryset, many=False)

        return Response(queryset, status=status.HTTP_200_OK)

class BetPlacementViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    model = User
    authentication_classes = (PartnerAuthentication, )
    serializer_class = UserSerializer
    queryset = User.objects.filter(groups__name="Customer").order_by('id')

    def create(self, request):
        response = {}

        request.data['partner_account'] = request.user.id

        serializer = PlaceBetSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
        	serializer.save()
        	return Response(serializer.data, status=status.HTTP_201_CREATED)
        #return error if data didn't passed the serialization.
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class CancelledBetsViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = BetPlacement.objects.filter(status="confirmed")
    
    def list(self, request):
        queryset = [dict(row) for row in BetPlacement.objects.filter(status="confirmed")]
        serializer = CancelBetsSerializer(queryset, many=False)

        return Response(serializer.data, status=status.HTTP_200_OK)
