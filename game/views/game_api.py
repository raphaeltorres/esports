from django.db import connection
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
from esports.authentication import EsportsAuthentication
from django.core.exceptions import ObjectDoesNotExist
from ..filters import *

class GameViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a new game.
    """
    model = GameType
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = GameSerializer
    queryset = GameType.objects.prefetch_related().order_by('id')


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
    filter_fields = ('game_type_id', 'status')
    queryset = GameProfile.objects.all().order_by('id')

    def retrieve(self, request, pk):
        self.queryset = GameProfile.objects.all().filter(pk=pk)
        if self.queryset.count() == 0:
            raise Http404
        game_profile =  self.list(request, True)
        return Response(next(iter(game_profile)), status=status.HTTP_200_OK)

    def list(self, request, callback=False):
        game_type_id = request.query_params.get('game_type_id')

        game_profile = []
        queryset = self.queryset

        # quickfix for now.Investigate why status in filter_fields doesn't work
        if 'status' in request.query_params:
            if self.request.query_params.get('status'):
                queryset = queryset.filter(status=True)
            else:
                queryset = queryset.filter(status=False)

        if game_type_id:
            queryset = queryset.filter(game_type__id=game_type_id)

        import logging
        logging.getLogger().error(queryset.query)
        ids = ','.join(map(str, queryset.values_list('id', flat=True)))
        if ids:
            gameprofile = connection.cursor()
            gprofile_market = connection.cursor()

            sql = """SELECT *,
                        game_profile.id as game_profile_id,
                        game_type.id as game_type_id,
                        game_type.name as game_type_name
                     FROM game_profile
                     INNER JOIN game_type ON game_profile.game_type_id = game_type.id
                     WHERE game_profile.id IN ({})""" .format(ids)

            gameprofile.execute(sql)
            gameprofile_desc = gameprofile.description

            gpm = """SELECT
                        gmp.id as game_market_profile_id,
                        gmp.game_market_name as game_market_name,
                        gmp.game_profile_id as game_profile_id,
                        gmp.order_number as order_number,
                        gmp.market_option as market_option,
                        gmp.selected as selected,
                        mt.id as market_type_id,
                        mt.name as name,
                        bt.short_name as bet_type,
                        bt.result_type as result_type,
                        bt.allow_handicap as handicap,
                        (SELECT CONCAT('[',GROUP_CONCAT(CONCAT('"', name, '"')), ']') FROM bet_selection_type bst
                         LEFT JOIN bet_selection_type_details st ON st.id = bst.bet_selection_type_details_id
                         WHERE bet_type_id = bt.id
                         GROUP BY bet_type_id) as selection
                    FROM game_market_profile gmp
                    LEFT JOIN market_type mt ON mt.id = gmp.market_type_id
                    LEFT JOIN bet_type bt ON bt.id = mt.bet_type_id
                    WHERE game_profile_id IN ({})
                    ORDER BY gmp.order_number, gmp.id ASC""".format(ids)

            gprofile_market.execute(gpm)
            gpm_desc = gprofile_market.description

            game_profile_market = []

            for rw in gprofile_market.fetchall():
                gpm_raw = dict(zip([col[0] for col in gpm_desc], rw))

                game_profile_market.append({
                    'game_profile_id' : gpm_raw.get('game_profile_id'),
                    'game_profile_data' : {
                        'id' : gpm_raw.get('game_market_profile_id'),
                        'market_type' : gpm_raw.get('market_type_id'),
                        'order_number' : gpm_raw.get('order_number'),
                        'name' : gpm_raw.get('name'),
                        'game_market_name' : gpm_raw.get('game_market_name'),
                        'bet_type' : gpm_raw.get('bet_type'),
                        'market_option' : gpm_raw.get('market_option'),
                        'selection' :  json.loads(gpm_raw.get('selection')),
                        'handicap' : True if gpm_raw.get('handicap') == 1 else False,
                        'result_type' : 'Scoreline' if gpm_raw.get('result_type') == 'S' else 'Proposition',
                        'selected' : True if gpm_raw.get('selected') == 1 else False
                    }

                })

            for row in gameprofile.fetchall():
                raw = dict(zip([col[0] for col in gameprofile_desc], row))
                profilemarket = [rw['game_profile_data'] for rw in game_profile_market if rw.get('game_profile_id') == raw.get('game_profile_id')]

                game_profile.append({
                    'id' : raw.get('game_profile_id'),
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'game_profile_name': raw.get('game_profile_name'),
                    'description': raw.get('description'),
                    'status': raw.get('status'),
                    'num_maps' : raw.get('num_maps'),
                    'num_rounds' : raw.get('num_rounds'),
                    'profilemarket' : profilemarket
                })

        if callback:
            return game_profile

        return Response(game_profile, status=status.HTTP_200_OK)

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

class GameSettingsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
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



