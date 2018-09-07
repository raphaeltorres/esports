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
from ..serializer import *
from esports.authentication import EsportsAuthentication, NoAuthentication
from django.core.exceptions import ObjectDoesNotExist
from ..filters import *
from django.db import connection
from django.conf import settings

class GameViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a new game.
    """
    model = GameType
    authentication_classes = (NoAuthentication, )
    #permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = GameSerializer
    queryset = GameType.objects.all().order_by('id')

    def list(self, request):
        queryset = "SELECT * FROM game_type order by id ASC"

        cursor = connection.cursor()
        cursor.execute(queryset)
        desc = cursor.description

        game_type = []

        for row in cursor.fetchall():
            raw = dict(zip([col[0] for col in desc], row))
            game_type.append({
                'id' : raw.get('id'),
                'name' : raw.get('name'),
                'short_name' : raw.get('short_name'),
                'game_logo' : settings.BASE_URL + settings.MEDIA_URL + raw.get('game_logo')

            })

        connection.close()

        return Response(game_type, status=status.HTTP_200_OK)


class GameAdsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a new game.
    """
    model = GameType
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = GameAdsSerializer
    queryset = GameAds.objects.all().order_by('id')

class GameProfileViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a game profile.
    """
    model = GameProfile
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = GameProfileSerializer
    filter_class = GameProfileFilter
    filter_fields = ('game_type_id')
    queryset = GameProfile.objects.all().order_by('id')


class GameSettingUpdate(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    
    def get_object(self, pk):
        try:
            return GameSettings.objects.get(pk=pk)
        except ObjectDoesNotExist:
            raise Http404

    def put(self, request, format=None):
        response = {}
        obj = []
        bulk = isinstance(request.data, list)
        if bulk:
            errors = []
            for data in request.data:
                setting = self.get_object(data['id'])
                serializer = UpdateSettingSerializer(setting, data=data)
                if serializer.is_valid():
                    serializer.save()
                    obj.append(serializer.data)
                else:
                    response['errors'] = serializer.errors
                    errors.append(serializer.errors)
                    #return error if data didn't passed the serialization.
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)
            return Response(obj, status=status.HTTP_201_CREATED)
        response['errors'] = 'Expecting list as request.'
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

class GameSettingsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a game profile.
    """
    model = GameSettings
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = GameSettingSerializer
    queryset = GameSettings.objects.all().order_by('id')

    def create(self, request, *args, **kwargs):
        response = {}
        obj = []
        bulk = isinstance(request.data, list)
        
        if bulk:
            errors = []
            for data in request.data:
                serializer = GameSettingSerializer(data=data, context={ 'request': request } )
                if serializer.is_valid():
                    serializer.save()
                    obj.append(serializer.data)
                else:
                    response['errors'] = serializer.errors
                    errors.append(serializer.errors)
                    #return error if data didn't passed the serialization.
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)
            return Response(obj, status=status.HTTP_201_CREATED)
        else:
            serializer = GameSettingSerializer(data=request.data, context={ 'request': request })

            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            response['errors'] = serializer.errors
            #return error if data didn't passed the serialization. 
            return Response(response, status=status.HTTP_400_BAD_REQUEST) 



