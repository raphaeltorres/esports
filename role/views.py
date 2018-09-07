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
import json

class AuthUserViewSet(viewsets.ViewSet):
    """
    Login Authentication
    """
    model = User
    permission_classes = [IsAuthenticated, IsAdminUser,]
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
            if user is not None:
                expiry_date = datetime.now() + timedelta(hours=24)
                
                try: 
                    token = user.auth_token
                    TokenExpiry.objects.create(token_key=token, expiry_date=expiry_date)
                except ObjectDoesNotExist:
                    token = Token.objects.create(user=user)
                    TokenExpiry.objects.create(token_key=token, expiry_date=expiry_date)

                serializer = UserSerializer(user)
                return Response(serializer.data,status=status.HTTP_200_OK)
            else:
                response['error'] = 'Invalid credentials'
                return Response(response,status=status.HTTP_400_BAD_REQUEST)
        response['error'] = serializer.errors 
        return Response(response,status=status.HTTP_400_BAD_REQUEST)

class UserViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """
    List all user, create and update user.
    """
    model = User
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = UserSerializer
    queryset = User.objects.all()

class GroupViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):

	model = Group
	permission_classes = [IsAuthenticated, IsAdminUser,]
	serializer_class = GroupSerializer
	queryset = Group.objects.all()


class AuditLogsViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = AuditLogs
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = AuditLogsSerializer
    queryset = AuditLogs.objects.all().order_by('id')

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
        start_date = request.query_params.get('date_from', False)
        end_date = request.query_params.get('date_to', False)

        where = ''

        if start_date and end_date:
            self.datevalidation(start_date, end_date)
            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S')
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S')
            
            if where == '':
                where = "where al.date_created BETWEEN '{}' AND '{}'".format(start_date, end_date) 

        queryset = "SELECT * FROM audit_log al LEFT JOIN auth_user au ON au.id = al.user_id {} order by al.id ASC".format(where)

        cursor = connection.cursor()
        cursor.execute(queryset)
        desc = cursor.description

        audit_log = []

        for row in cursor.fetchall():
            raw = dict(zip([col[0] for col in desc], row))
            audit_log.append({
                'id' : raw.get('id'),
                'activity' : raw.get('activity'),
                'activity_type' : raw.get('activity_type'),
                'activity_data' : json.loads(raw.get('activity_data')),
                'date_created' : raw.get('date_created'),
                'user' : raw.get('username')
            })

        return Response(audit_log, status=status.HTTP_200_OK)
