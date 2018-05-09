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
from game.models import *
from ..serializer import GameSerializer, GameProfileSerializer, GProfileSerializer

class GameViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a new game.
    """
    model = GameType
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = GameSerializer
    queryset = GameType.objects.all().order_by('id')

class GameProfileViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a game profile.
    """
    model = GameProfile
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = GameProfileSerializer
    queryset = GameProfile.objects.all().order_by('id')

    def create(self, request):
        response = {}
        serializer = GProfileSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)
