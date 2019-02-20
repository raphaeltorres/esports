from django.shortcuts import render
from django.contrib.auth import authenticate
from django.contrib.auth.models import User , Group , Permission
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
from rest_framework.authtoken.models import Token
from partner.models import TokenExpiry
from .serializer import *
from .models import *
from datetime import datetime
from django.db import connection
from esports.authentication import EsportsAuthentication
from cass.models import *
import json

class AuthUserViewSet(viewsets.ViewSet):
    """
    Login Authentication
    """
    model = User
    permission_classes = [IsAuthenticated, ]
    authentication_classes = (EsportsAuthentication, )
    serializer_class = AuthSerializer
    queryset = User.objects.all()

    def create(self, request, *args, **kwargs):
        data = request.data
        response = {}
        serializer = AuthSerializer(data=data, context={'request': request})

        if serializer.is_valid():
            username = data['username']
            password = data['password']

            user = authenticate(username=username, password=password)
            print(user)
            if user is not None:
                expiry_date = datetime.datetime.now() + datetime.timedelta(hours=24)
                
                try: 
                    token = user.auth_token
                    TokenExpiry.objects.create(token_key=token, expiry_date=expiry_date)
                except ObjectDoesNotExist:
                    token = Token.objects.create(user=user)
                    TokenExpiry.objects.create(token_key=token, expiry_date=expiry_date)

                serializer = AuthUserSerializer(user)
                return Response(serializer.data,status=status.HTTP_200_OK)
            else:
                response['error'] = 'Invalid credentials'
                return Response(response,status=status.HTTP_400_BAD_REQUEST)
        response['error'] = serializer.errors 
        return Response(response,status=status.HTTP_400_BAD_REQUEST)

class UserViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, create and update user.
    """
    model = User
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = UserSerializer
    queryset = User.objects.all()

class UserPasswordViewSet(mixins.CreateModelMixin, viewsets.GenericViewSet):
    """
    List all user, create and update user.
    """
    model = User
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = UserPasswordSerializer
    queryset = User.objects.all()

    def create(self, request, *args, **kwargs):
        response = {}
        user = User.objects.get(pk=request.user.id)
        serializer =  UserPasswordSerializer(user, data=request.data, context={'request': request})
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data,status=status.HTTP_200_OK)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class GroupViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

	model = Group
	permission_classes = [IsAuthenticated, IsAdminUser,]
	serializer_class = GroupSerializer
	queryset = Group.objects.all()

class AuditLogsViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = CassAuditLogs.objects.all()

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
        start_date = request.query_params.get('date_from')
        end_date = request.query_params.get('date_to')
        user = request.query_params.get('user')
        event_id = request.query_params.get('event_id')
        odds_id = request.query_params.get('odds_id')

        audit_log = []
        queryset = CassAuditLogs.objects.all()

        if user:
            queryset = queryset.filter(user=user).allow_filtering()

        if event_id:
            queryset = queryset.filter(activity_type="Event",activity__like="%Event {}%".format(event_id)).allow_filtering()

        if odds_id:
            queryset = queryset.filter(activity__like="%Odds {}%".format(odds_id)).allow_filtering()
            
        if  start_date and end_date:
            self.datevalidation(start_date, end_date)
            start_date = datetime.datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(date_created__gte=start_date, date_created__lte=end_date).allow_filtering()
        
        data = [dict(row) for row in queryset]
        serializer = AuditLogsSerializer(data)
        return Response(reversed(sorted(serializer.data, key=lambda k: k['date_created'])), status=status.HTTP_200_OK)
