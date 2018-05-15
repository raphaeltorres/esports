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
from django.http import Http404
from .serializer import *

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

