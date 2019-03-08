import datetime
import json
import logging
import re
import requests
from math import floor
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.contrib.auth import authenticate
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Count, QuerySet
from django.http import Http404
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import filters
from rest_framework import viewsets, mixins, filters, serializers, status
from rest_framework.decorators import action, detail_route, list_route
from rest_framework.exceptions import NotFound, ParseError
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.views import APIView

from cass.models import *
from collections import OrderedDict
from competition.models import Event, Odds
from esports_app.api.exceptions import HttpBadRequestException
from esports.authentication import *
from esports.utils import *
from game.models import GameType
from gcapi.serializers import *
from gcapi.serializers.query_params import (
    EventV2QueryParamSerializer,
    GameLaunchV2QueryParamSerializer
)
from gcapi.utils import get_sgt_time_today_at_0hrs_in_utc
from partner.models import *
from partner.serializer import *
from transaction.models import *


LOGGER = logging.getLogger(__name__)


def get_market_tabs_for_event(event_id: int) -> List[str]:
    # for now don't use mysql regex based string matching
    # unless we require optimization here
    # this is to avoid being tied with mysql
    matcher = re.compile(r'^MAP \d+ ')
    raw_event_market_tabs = (
        v['game_market_name'][:5] for v in
        Odds.objects.filter(
            event__id=event_id,
            status__in=['open', 'pause', 'resulting'],
            game_market_name__startswith='MAP '
        ).values(
            'game_market_name'
        ).order_by(
            'game_market_name'
        ).distinct()
        if matcher.match(v['game_market_name'])
    )

    market_tabs = ['MATCH']
    for market in raw_event_market_tabs:
        if market not in market_tabs:
            market_tabs.append(market)

    return market_tabs


class FeaturedEventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, ]
    serializer_class = FeautedEventSerializer

    def get_queryset(self):
        return Event.objects.filter(
        status=True,
        odds_event__bet_type=1,
        odds_event__status__in=["open"],
        odds_event__market_option="match").exclude(resultprocessing_event__settlement_status='Processed').order_by('event_date').distinct().values_list('id',flat=True)

    def list(self, request):
        featured_event = []
        ids = ','.join(map(str, self.get_queryset()))
        event = connection.cursor()
        odds = connection.cursor()

        if ids:
            sql = """SELECT
                        ev.id,
                        competition_logo,
                        game_logo,
                        gt.name AS game_type_name,
                        cp.name AS competition_name,
                        cp.short_name AS competition_short_name,
                     (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                     (SELECT name FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT name FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                     (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name
                     FROM event AS ev
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     WHERE ev.id IN ({})""" .format(ids)

            odds_sql = """SELECT *,co.id as odds_id, co.status as odds_status, (select max_bet from event WHERE id=co.event_id) as max_bet FROM competition_odds as co
                          LEFT JOIN bet_type AS bt ON bt.id = co.bet_type_id
                          WHERE bet_type_id=1 AND event_id IN ({}) and co.status='open' and market_option='match'""".format(ids)

            odds.execute(odds_sql)
            event.execute(sql)

            event_desc = event.description
            odds_desc = odds.description

            winner_odds = []

            for rw in odds.fetchall():
                bet_selection = []
                odds_raw = dict(zip([col[0] for col in odds_desc], rw))
                odds = json.loads(odds_raw.get('odds'))
                bet_short_name = odds_raw.get('short_name').lower()

                odds_data = {
                    'odds_id' : odds_raw.get('odds_id'),
                    'event_id' : odds_raw.get('event_id'),
                    'status' : odds_raw.get('odds_status'),
                    'game_market_name' :odds_raw.get('game_market_name'),
                    'max_bet_amount' : float(odds_raw.get('max_bet')) * float(odds_raw.get('max_bet_weightage'))
                }

                for k,v in enumerate(odds):
                    bet_selection.append(v)
                    odds_data.update({v : "%.2f" % round(odds[v],2)})

                odds_data.update({'selection' : reversed(sorted(bet_selection)) if 'ou' not in bet_short_name else sorted(bet_selection)})
                winner_odds.append(odds_data)


            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))

                event_odds = next((winner_odds[i] for i,d in enumerate(winner_odds) if winner_odds[i].get('event_id') == raw.get('id')), None)

                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))

                featured_event.append({
                    'event_id' : raw.get('id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'game_logo' : settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None,
                    'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'competition_short_name' : raw.get('competition_short_name'),
                    'participant_home' : raw.get('participant_home'),
                    'participant_home_logo' : participant_home_logo,
                    'participant_away' : raw.get('participant_away'),
                    'participant_away_logo' : participant_away_logo,
                    'participant_home_short_name' : raw.get('participant_home_short_name'),
                    'participant_away_short_name' : raw.get('participant_away_short_name'),
                    'num_markets' : len(Odds.objects.filter(event=raw.get('id')).values_list('id', flat=True)),
                    'competition_name' : raw.get('competition_name')
                })

                idx = next((i for i,d in enumerate(winner_odds) if featured_event[i].get('event_id') == raw.get('id')), None)

                for k,v in enumerate(event_odds):
                    featured_event[idx].update({v : event_odds[v]})

        return Response(featured_event, status=status.HTTP_200_OK)

class UpcomingEventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, ]
    serializer_class = UpcomingEventSerializer
    queryset = Event.objects.filter(
        status=True,
        odds_event__bet_type=1,
        odds_event__status__in=["open","pause"],
        odds_event__market_option="match").order_by('event_date').distinct()

    def list(self, request):
        upcoming_event = []

        queryset = self.queryset

        live_stream = request.query_params.get('live_stream')

        if live_stream:
            if live_stream == 'true':
                queryset = queryset.filter(live_stream__isnull=False).exclude(live_stream='')
            elif live_stream == 'false':
                 queryset = queryset.filter(live_stream='')

        ids = ','.join(map(str, queryset.values_list('id', flat=True)))

        if ids:
            event = connection.cursor()

            sql = """SELECT ev.id,
                            ev.live_stream,
                            ev.name,
                            ev.in_play,
                            ev.event_date,
                            ev.event_closed_date,
                            ev.scoreline,
                            ev.max_bet,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            competition_logo,
                            game_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                     (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                     (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id AND competition_odds.status IN ('open')) AS num_markets,
                     (SELECT json_object(
                                'odds_id', competition_odds.id,
                                'odds' , odds,
                                'game_market_name', bet_type.name,
                                'status', competition_odds.status,
                                'max_bet_weightage',  bet_type.max_bet_weightage) FROM competition_odds
                        LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                        WHERE event_id = ev.id
                        AND competition_odds.bet_type_id=1
                        AND market_option = 'match'
                        AND competition_odds.status IN ('open','pause') LIMIT 1) AS json_odds
                     FROM event AS ev
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     WHERE ev.id IN ({}) ORDER BY ev.event_date ASC""" .format(ids)

            event.execute(sql)
            event_desc = event.description

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))

                json_odds = json.loads(raw.get('json_odds'))

                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))

                data  = {
                    'game_logo' :  settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name' : raw.get('competition_name'),
                    'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'competition_short_name' : raw.get('competition_short_name'),
                    'live_stream' : raw.get('live_stream'),
                    'event_id' : raw.get('id'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z',
                    'in_play' : True if raw.get('in_play') == 1 else False,
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'participant_home' : raw.get('participant_home'),
                    'participant_home_logo' : participant_home_logo,
                    'participant_away' : raw.get('participant_away'),
                    'participant_away_logo' : participant_away_logo,
                    'participant_home_short_name' : raw.get('participant_home_short_name'),
                    'participant_away_short_name' : raw.get('participant_away_short_name'),
                    'game_market_name' : json_odds['game_market_name'].upper(),
                    'odds_id' : json_odds['odds_id'],
                    'status' : json_odds['status'],
                    'max_bet_amount' : raw.get('max_bet') * json_odds['max_bet_weightage'],
                    'num_markets' : raw.get('num_markets'),
                    'selection' : reversed(sorted([v for k,v in enumerate(json_odds['odds'])]))
                }

                for k,v in enumerate(json_odds['odds']):
                    data.update({v : "%.2f" % round(json_odds['odds'][v],2) })

                upcoming_event.append(data)


        return Response(sorted(upcoming_event, key=lambda k: k['event_date']), status=status.HTTP_200_OK)

class UpcomingMatchesViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    # permission_classes = [IsAuthenticated, ]
    authentication_classes = (EsportsAuthentication,)
    serializer_class = UpcomingEventSerializer
    queryset = Event.objects.filter(
        status=True,
        odds_event__bet_type=1,
        odds_event__status__in=["open","pause"],
        odds_event__market_option="match").order_by('event_date').distinct()

    def list(self, request):
        channel = request.query_params.get('channel', 'web')
        timing = request.query_params.get('timing')
        timezone_now = timezone.now()
        queryset = self.queryset

        try:
            valid_channels = ['web', 'mobile', 'wap']
            partner = request.user
            token = partner.token

            member_log_data = {
                    'token' : str(partner.token),
                    'member_code' : partner.member_code,
                    'partner_id' : partner.partner_account.id,
                    'log_type' : 'IN',
                    'channel' : channel if channel in valid_channels else 'web',
                    'ip_address' : get_client_ip(request)
            }

            partner_member_log(member_log_data)
        except:
            pass

        if timing == 'upcoming':
            queryset = queryset.filter(event_date__gte=timezone_now)
        elif timing == 'inplay':
            queryset = queryset.filter(event_date__lte=timezone_now)

        upcoming_event = []
        ids = ','.join(map(str, queryset.values_list('id', flat=True)))

        gs = general_settings()

        if ids:
            event = connection.cursor()
            odds = connection.cursor()
            map_odds = connection.cursor()

            sql = """SELECT ev.id,
                            ev.live_stream,
                            ev.name,
                            ev.in_play,
                            ev.event_date,
                            ev.event_closed_date,
                            ev.scoreline,
                            ev.max_bet,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            competition_logo,
                            game_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                     (SELECT name FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT name FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                     (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id AND competition_odds.status IN ('open', 'pause')) AS num_markets,
                     (SELECT json_object(
                                'odds_id', competition_odds.id,
                                'odds' , odds,
                                'game_market_name', bet_type.name,
                                'status', competition_odds.status,
                                'max_bet_weightage',  bet_type.max_bet_weightage) FROM competition_odds
                        LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                        WHERE event_id = ev.id
                        AND competition_odds.bet_type_id=1
                        AND market_option = 'match'
                        AND competition_odds.status IN ('open','pause') LIMIT 1) AS json_odds
                     FROM event AS ev
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     WHERE ev.id IN ({}) ORDER BY ev.event_date ASC""".format(ids)

            event.execute(sql)
            event_desc = event.description
            odds_limit = 6

            odds_sql = """SELECT event_id,
                            JSON_OBJECT(
                                'event_id', event_id,
                                'odds_id',competition_odds.id,
                                'odds',odds,
                                'market_option', market_option,
                                'game_market_name', game_market_name,
                                'market_type_name', market_type_name,
                                'lock_bets', lock_bets,
                                'handicap',handicap,
                                'status',competition_odds.status,
                                'order_number',order_number,
                                'bet_type', competition_odds.bet_type_id,
                                'bet_type_name', bet_type.name ,
                                'bet_short_name' , bet_type.short_name ,
                                'max_bet_weightage', bet_type.max_bet_weightage ) as odds_json
                            FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                            WHERE event_id in ({}) AND market_option = "match" AND bet_type_id != 1
                            AND competition_odds.status IN ('open','pause')""".format(ids, odds_limit)

            odds.execute(odds_sql)
            odds_desc = odds.description
            odds_data = []

            for rw in odds.fetchall():
                odds_raw = dict(zip([col[0] for col in odds_desc], rw))
                odds_data.append({
                    'event_id' : odds_raw.get('event_id'),
                    'event_odds': json.loads(odds_raw.get('odds_json'))
                })

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                json_odds = json.loads(raw.get('json_odds'))
                event_odds = []

                for rw in odds_data:
                    if rw.get('event_id') == raw.get('id') and len(event_odds) < odds_limit:
                        event_odds.append(rw.get('event_odds'))

                if len(event_odds) < odds_limit:

                    map_sql = """SELECT event_id,
                            JSON_OBJECT(
                                'event_id', event_id,
                                'odds_id',competition_odds.id,
                                'odds',odds,
                                'market_option', market_option,
                                'game_market_name', game_market_name,
                                'market_type_name', market_type_name,
                                'lock_bets', lock_bets,
                                'handicap',handicap,
                                'status',competition_odds.status,
                                'order_number',order_number,
                                'bet_type', competition_odds.bet_type_id,
                                'bet_type_name', bet_type.name ,
                                'bet_short_name' , bet_type.short_name ,
                                'max_bet_weightage', bet_type.max_bet_weightage ) as odds_json
                            FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                            WHERE event_id IN ('{}') AND market_option = "map"
                            AND competition_odds.status IN ('open','pause')
                            ORDER BY game_market_name ASC
                            LIMIT {}""".format(raw.get('id'), odds_limit - len(event_odds))

                    map_odds.execute(map_sql)
                    map_odds_desc = map_odds.description

                    for maps in map_odds.fetchall():
                        maps_raw = dict(zip([col[0] for col in map_odds_desc], maps))
                        if len(event_odds) < odds_limit:
                            event_odds.append(json.loads(maps_raw.get('odds_json')))

                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))

                data  = {
                    'game_logo' :  settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name' : raw.get('competition_name'),
                    'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'competition_short_name' : raw.get('competition_short_name'),
                    'live_stream' : raw.get('live_stream'),
                    'event_id' : raw.get('id'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z',
                    'in_play' : True if raw.get('in_play') == 1 else False,
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'participant_home' : raw.get('participant_home'),
                    'participant_home_logo' : participant_home_logo,
                    'participant_away' : raw.get('participant_away'),
                    'participant_away_logo' : participant_away_logo,
                    'participant_home_short_name' : raw.get('participant_home_short_name'),
                    'participant_away_short_name' : raw.get('participant_away_short_name'),
                    'game_market_name' : json_odds['game_market_name'].upper(),
                    'odds_id' : json_odds['odds_id'],
                    'status' : json_odds['status'],
                    'max_bet_amount' : raw.get('max_bet') * json_odds['max_bet_weightage'],
                    'num_markets' : raw.get('num_markets'),
                    'selection' : reversed(sorted([v for k,v in enumerate(json_odds['odds'])])),
                    'other_match_markets' : []
                }

                for k,v in enumerate(json_odds['odds']):
                    data.update({v : "%.2f" % round(json_odds['odds'][v],2) })

                if event_odds:
                    for odds in event_odds:
                        map_option = None

                        if odds['market_option'] == 'map' or odds['market_option'] == 'round':
                            map_market_name = str(odds['game_market_name'])
                            map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
                            map_option = "".join(map_number)

                        selection = []

                        for i,j in enumerate(odds['odds']):
                            selection.append(j)

                        selection_sort = reversed(sorted(odds['odds'].items())) if 'ou' not in odds['bet_short_name'].lower() else sorted(odds['odds'].items())

                        market_option = odds['market_option']
                        market_name = odds['bet_type_name'] if odds['bet_type'] else odds['market_type_name']
                        max_bet_weightage = odds['max_bet_weightage']
                        max_bet = raw.get('max_bet')

                        max_bet_amount = get_max_bet_amount(market_option, market_name, max_bet_weightage, gs, max_bet)

                        data['other_match_markets'].append({
                                'odds_id' : odds['odds_id'],
                                'market_option' : market_option,
                                'game_market_name' : odds['game_market_name'],
                                'market_name' : market_name,
                                'lock_bets' : odds['lock_bets'],
                                'handicap' : odds['handicap'],
                                'status' : odds['status'],
                                'selection' : reversed(sorted(selection)) if 'ou' not in odds['bet_short_name'].lower() else sorted(selection),
                                'selection_option' : OrderedDict(selection_sort),
                                'map_option' : map_option,
                                'max_bet_amount' : max_bet_amount,
                                'order_number' : odds['order_number']
                            })

                upcoming_event.append(data)

        return Response(sorted(upcoming_event, key=lambda k: k['event_date']), status=status.HTTP_200_OK)

class LiveCheckerViewSet(viewsets.GenericViewSet):

    def retrieve(self, request, pk):
        timezone_now = timezone.now()
        live_stream = {}

        try:
            event = Event.objects.get(pk=pk)

            event_result_process = event.resultprocessing_event.all().first()
            event_odds = event.odds_event.filter(bet_type=1, status__in=["open","pause"], market_option="match")

            settlement_status = 'Open'
            try:
                settlement_status = event_result_process.settlement_status
            except:
                pass

            live_stream.update({
                'event_date' : {
                  'condition' : 'now() > event_date',
                  'value' : '{} > {}'.format(timezone_now, event.event_date),
                  'result' : timezone_now > event.event_date
                },
                'live_stream' : {
                  'condition' : 'live_stream__isnull=False',
                  'value' : event.live_stream,
                  'result' :True if event.live_stream and event.live_stream != '' else False
                },
                'winner_open_pause_market':{
                    'condition' : 'bet_type: winner , status: open/pause, market_option: match',
                    'value' : event_odds.count(),
                    'result' : True if event_odds.count() > 0 else False
                },
                'result_process' : {
                      'condition' : 'settlement_status=Open',
                      'value' : settlement_status,
                      'result' : True if settlement_status == 'Open' else False
                }
            })

        except ObjectDoesNotExist:
            pass

        return Response(live_stream, status=status.HTTP_200_OK)


class LiveEventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, ]
    serializer_class = LiveEventSerializer
    queryset = Event.objects.filter(
        status=True,
        live_stream__isnull=False,
        event_date__lte=timezone.now(),
        odds_event__bet_type=1,
        odds_event__status__in=["open","pause"],
        odds_event__market_option="match").exclude(live_stream='',resultprocessing_event__settlement_status='Processed').order_by('event_date').distinct()

    def list(self, request):
        live_event = []
        ids = ','.join(map(str, self.queryset.values_list('id', flat=True)))

        if ids:
            datenow = datetime.datetime.now().strftime("%Y-%m-%d")
            logging.basicConfig(filename='{}/logs/live_stream_{}.log'.format(settings.BASE_DIR,datenow),level=logging.INFO, format='%(asctime)s %(message)s')

            for_log = """
            =================================
            {}
            =================================
            """.format(ids)
            logging.info(for_log)
            event = connection.cursor()

            sql = """SELECT ev.id,
                            ev.live_stream,
                            ev.name,
                            ev.event_date,
                            ev.event_closed_date,
                            ev.scoreline,
                            ev.max_bet,
                            ev.live_stream,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            competition_logo,
                            game_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                     (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                     (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id AND competition_odds.status IN ('open')) AS num_markets,
                     (SELECT json_object(
                                'odds_id', competition_odds.id,
                                'odds' , odds,
                                'game_market_name', bet_type.name,
                                'status', competition_odds.status,
                                'max_bet_weightage',  bet_type.max_bet_weightage) FROM competition_odds
                        LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                        WHERE event_id = ev.id
                        AND competition_odds.bet_type_id=1
                        AND market_option = 'match'
                        AND competition_odds.status IN ('open','pause') LIMIT 1) AS json_odds
                     FROM event AS ev
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     WHERE ev.id IN ({}) and ev.live_stream is not null and ev.live_stream != '' """ .format(ids)

            event.execute(sql)
            event_desc = event.description

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))

                json_odds = json.loads(raw.get('json_odds'))

                max_bet_amount = get_max_bet_amount(market_option, market_name, max_bet_weightage, gs, max_bet)

                data  = {
                    'game_logo' :  settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name' : raw.get('competition_name'),
                    'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'competition_short_name' : raw.get('competition_short_name'),
                    'live_stream' : raw.get('live_stream'),
                    'event_id' : raw.get('id'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z',
                    'event_closed_date' : raw.get('event_closed_date').isoformat() + 'Z',
                    'live_stream' : raw.get('live_stream'),
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'participant_home' : raw.get('participant_home'),
                    'participant_home_logo' : settings.S3_URL + raw.get('participant_home_logo') if raw.get('participant_home_logo') else None,
                    'participant_away' : raw.get('participant_away'),
                    'participant_away_logo' : settings.S3_URL + raw.get('participant_away_logo') if raw.get('participant_away_logo') else None,
                    'participant_home_short_name' : raw.get('participant_home_short_name'),
                    'participant_away_short_name' : raw.get('participant_away_short_name'),
                    'game_market_name' : json_odds['game_market_name'].upper(),
                    'odds_id' : json_odds['odds_id'],
                    'status' : json_odds['status'],
                    'max_bet_amount' : raw.get('max_bet') * json_odds['max_bet_weightage'],
                    'num_markets' : raw.get('num_markets'),
                    'selection' : reversed(sorted([v for k,v in enumerate(json_odds['odds'])]))
                }

                for k,v in enumerate(json_odds['odds']):
                    data.update({v : "%.2f" % round(json_odds['odds'][v],2) })

                live_event.append(data)

        return Response(sorted(live_event, key=lambda k: k['event_date']), status=status.HTTP_200_OK)

class EventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, ]
    serializer_class = EventSerializer
    queryset = Event.objects.filter(status=True).order_by('event_date')

    def retrieve(self, request, pk):
        self.queryset = Event.objects.filter(pk=pk,status=True).order_by('event_date')
        if self.queryset.count() == 0:
            raise Http404
        event =  self.list(request, True)
        return Response(next(iter(event)), status=status.HTTP_200_OK)

    def list(self, request, callback=False):
        events = []
        ids = ','.join(map(str, self.queryset.values_list('id', flat=True)))

        gs = general_settings()

        if ids:
            event = connection.cursor()
            event_odds = connection.cursor()

            sql = """SELECT ev.id,
                            ev.live_stream,
                            ev.in_play,
                            ev.name as event_name,
                            ev.event_date,
                            ev.event_closed_date,
                            ev.scoreline,
                            ev.max_bet,
                            ev.live_stream,
                            ev.max_payout,
                            ev.max_bet,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            competition_logo,
                            game_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                     (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                     (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id) AS num_markets
                     FROM event AS ev
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     WHERE ev.id IN ({})""" .format(ids)

            event.execute(sql)
            event_desc = event.description

            odds_sql = """SELECT event_id,
                            JSON_OBJECT(
                                'event_id', event_id,
                                'odds_id',competition_odds.id,
                                'odds',odds,
                                'market_option', market_option,
                                'game_market_name', game_market_name,
                                'market_type_name', market_type_name,
                                'lock_bets', lock_bets,
                                'handicap',handicap,
                                'status',competition_odds.status,
                                'order_number',order_number,
                                'bet_type', competition_odds.bet_type_id,
                                'bet_type_name', bet_type.name ,
                                'bet_short_name' , bet_type.short_name ,
                                'max_bet_weightage', bet_type.max_bet_weightage ) as odds_json
                            FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                            WHERE event_id in ({}) and competition_odds.status IN ('open','pause')
                            ORDER BY event_id ASC""".format(ids)

            event_odds.execute(odds_sql)
            odds_desc = event_odds.description

            odds_data = []

            for rw in event_odds.fetchall():
                odds_raw = dict(zip([col[0] for col in odds_desc], rw))
                odds_data.append({
                    'event_id' : odds_raw.get('event_id'),
                    'event_odds': json.loads(odds_raw.get('odds_json'))
                })

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                score = raw.get('scoreline') if raw.get('scoreline') else '0:0'
                scoreline = score.split(':')
                event_odds = [rw.get('event_odds') for rw in odds_data if rw.get('event_id') == raw.get('id')]

                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))

                data  = {
                    'game_logo' :  settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name' : raw.get('competition_name'),
                    'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'competition_short_name' : raw.get('competition_short_name'),
                    'event_id' : raw.get('id'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z',
                    'event_name' : raw.get('event_name'),
                    'event_closed_date' : raw.get('event_closed_date').isoformat() + 'Z',
                    'in_play' : True if raw.get('in_play') == 1 else False,
                    'live_stream' : raw.get('live_stream'),
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'participant_home' : raw.get('participant_home'),
                    'participant_home_logo' : participant_home_logo,
                    'participant_away' : raw.get('participant_away'),
                    'participant_away_logo' : participant_away_logo,
                    'participant_home_short_name' : raw.get('participant_home_short_name'),
                    'participant_away_short_name' : raw.get('participant_away_short_name'),
                    'max_bet' : raw.get('max_bet'),
                    'max_payout' : raw.get('max_payout'),
                    'live_stream' : raw.get('live_stream'),
                    'num_markets' : raw.get('num_markets'),
                    'result_header' : {
                        'home': int(scoreline[0]),
                        'away' : int(scoreline[1])
                    },
                    'odds' : []
                }

                if event_odds:
                    for odds in event_odds:
                        map_option = None

                        if odds['market_option'] == 'map' or odds['market_option'] == 'round':
                            map_market_name = str(odds['game_market_name'])
                            map_number = re.findall(r"^MAP [0-9]+", map_market_name.lstrip())
                            map_option = "".join(map_number)

                        selection = []

                        for i,j in enumerate(odds['odds']):
                            selection.append(j)

                        selection_sort = reversed(sorted(odds['odds'].items())) if 'ou' not in odds['bet_short_name'].lower() else sorted(odds['odds'].items())

                        market_option = odds['market_option']
                        market_name = odds['bet_type_name'] if odds['bet_type'] else odds['market_type_name']
                        max_bet_weightage = odds['max_bet_weightage']
                        max_bet = raw.get('max_bet')
                        max_bet_amount = get_max_bet_amount(market_option, market_name, max_bet_weightage, gs, max_bet)

                        data['odds'].append({
                            'odds_id' : odds['odds_id'],
                            'market_option' : market_option,
                            'game_market_name' : odds['game_market_name'],
                            'market_name' : market_name,
                            'lock_bets' : odds['lock_bets'],
                            'handicap' : odds['handicap'],
                            'status' : odds['status'],
                            'selection' : reversed(sorted(selection)) if 'ou' not in odds['bet_short_name'].lower() else sorted(selection),
                            'selection_option' : OrderedDict(selection_sort),
                            'map_option' : map_option,
                            'max_bet_amount' : max_bet_amount,
                            'order_number' : odds['order_number']
                        })

                events.append(data)

        if callback:
            return events

        return Response(sorted(events, key=lambda k: k['event_date']), status=status.HTTP_200_OK)


class EventV2ViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    TIMING_INPLAY = 'inplay'
    TIMING_TODAY = 'today'
    TIMING_EARLY = 'early'
    TIMING_QUERY_PARAM_CHOICES = (
        TIMING_INPLAY,
        TIMING_TODAY,
        TIMING_EARLY,
    )

    model = Event
    authentication_classes = (EsportsAuthentication,)
    serializer_class = UpcomingEventSerializer

    def get_queryset(self) -> QuerySet:
        request = self.request
        queryset = Event.objects.filter(
            status=True,
            odds_event__bet_type=1,
            odds_event__status__in=["open", "pause"],
            odds_event__market_option="match"
        ).order_by('event_date').distinct()

        serializer = EventV2QueryParamSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        q_event_id = serializer.validated_data.get('event_id')
        q_game_id = serializer.validated_data.get('game_id')
        q_timing = serializer.validated_data.get('timing')
        q_date = serializer.validated_data.get('date')

        if q_game_id:
            queryset = queryset.filter(competition__game_type__id=q_game_id)

        if q_event_id:
            queryset = queryset.filter(pk=q_event_id)

        if q_timing:
            queryset = self._get_timing_queryset(
                queryset,
                q_timing
            )

        q_date = (
            parse_datetime('{} 00:00:00'.format(q_date))
            if q_date else None
        )
        if q_date:
            sod_dt = q_date \
                - datetime.timedelta(hours=8)
            eod_dt = sod_dt \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            queryset = queryset.filter(
                event_date__range=(sod_dt, eod_dt)
            )

        return queryset

    @action(detail=False, methods=['get'])
    def dates(self, request):
        queryset = self.get_queryset()
        queryset = queryset.values_list('event_date', flat=True).distinct()
        dates = []
        for date in queryset:
            sgt_dt = date + datetime.timedelta(hours=8)
            str_date = sgt_dt.date()
            if str_date not in dates:
                dates.append(str_date)

        return Response(dates)

    def list(self, request):
        self._track_channel()

        map_option = request.query_params.get('map_option')
        market_name = request.query_params.get('market_name')
        market_option = request.query_params.get('market_option')
        round_option = request.query_params.get('round_option')
        queryset = self.get_queryset()

        mt_option = ''

        if market_option:
            if market_option.lower() == 'match':
                mt_option = "and market_option='match'"
            elif market_option.lower() == 'map':
                mt_option = "and market_option='map' and game_market_name like '%{}%'".format(map_option.upper())
            elif market_option.lower() == 'round':
                mt_option = "and market_option='round' and game_market_name like '%{}%'".format(round_option.upper())

        if market_name:
            mt_option = " and market_type_name like '{}'".format(market_name.upper())

        events = []
        ids = ','.join(map(str, queryset.values_list('id', flat=True)))

        gs = general_settings()

        if ids:
            event = connection.cursor()
            odds = connection.cursor()

            sql = """SELECT ev.id,
                            ev.live_stream,
                            ev.name,
                            ev.in_play,
                            ev.event_date,
                            ev.event_closed_date,
                            ev.scoreline,
                            ev.max_bet,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            cr.settlement_status as settlement_status,
                            cr.result as cr_result,
                            competition_logo,
                            game_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                     (SELECT name FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT name FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                     (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id AND competition_odds.status IN ('open', 'pause')) AS num_markets,
                     (SELECT json_object(
                                'odds_id', competition_odds.id,
                                'odds' , odds,
                                'game_market_name', bet_type.name,
                                'status', competition_odds.status,
                                'max_bet_weightage',  bet_type.max_bet_weightage) FROM competition_odds
                        LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                        WHERE event_id = ev.id
                        AND competition_odds.bet_type_id=1
                        AND market_option = 'match'
                        AND competition_odds.status IN ('open','pause') LIMIT 1) AS json_odds
                     FROM event AS ev
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     LEFT JOIN competition_resultprocessing as cr ON cr.event_id = ev.id
                     WHERE ev.id IN ({event_ids}) ORDER BY ev.event_date ASC""".format(
                        event_ids=ids
                    )

            event.execute(sql)
            event_desc = event.description

            odds_sql = """SELECT event_id,
                            JSON_OBJECT(
                                'event_id', event_id,
                                'odds_id',competition_odds.id,
                                'odds',odds,
                                'market_option', market_option,
                                'game_market_name', game_market_name,
                                'market_type_name', market_type_name,
                                'lock_bets', lock_bets,
                                'handicap',handicap,
                                'status',competition_odds.status,
                                'order_number',order_number,
                                'bet_type', competition_odds.bet_type_id,
                                'bet_type_name', bet_type.name ,
                                'bet_short_name' , bet_type.short_name ,
                                'max_bet_weightage', bet_type.max_bet_weightage,
                                'selection_won', competition_odds.bet_selection_won) as odds_json
                            FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                            WHERE event_id in ({})
                            AND competition_odds.status IN ('open','pause','resulting') {}
                            ORDER BY order_number ASC""".format(ids, mt_option)

            odds.execute(odds_sql)
            odds_desc = odds.description
            odds_map = {}

            for rw in odds.fetchall():
                odds_raw = dict(zip([col[0] for col in odds_desc], rw))
                odds_event_id = odds_raw.get('event_id')

                if odds_event_id not in odds_map:
                    odds_map[odds_event_id] = []

                odds_dict_json = json.loads(odds_raw.get('odds_json'))

                print(odds_dict_json['max_bet_weightage'], odds_dict_json['market_option'], odds_dict_json['bet_short_name'])

                if odds_dict_json['market_option'] in ['round', 'map']:
                    gs_weightage = gs.get('map_round_{}'.format(odds_dict_json['bet_short_name'].lower()))
                    odds_dict_json['max_bet_weightage'] = gs_weightage if gs_weightage else odds_dict_json['max_bet_weightage']


                if 'odds' in odds_dict_json:
                    selection = [k for k in odds_dict_json['odds']]
                    odds_dict_json['selection'] = sorted(
                        selection,
                        reverse=('over' not in selection)
                    )

                odds_map[odds_event_id].append(odds_dict_json)

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                event_id = raw.get('id')
                settlement_status = raw.get('settlement_status')
                json_odds = json.loads(raw.get('json_odds'))
                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))
                markets = []

                if event_id in odds_map:
                    odds_markets = odds_map[event_id] if odds_map[event_id] else []
                    result = json.loads(raw.get('cr_result')) \
                        if raw.get('cr_result') else None

                    for om in odds_markets:
                        om['selection_won'] = om['selection_won'] if settlement_status == 'Processed' else None
                        om['result_value'] = None
                        if result:
                            odds_result = next(
                                (
                                    item for item in result
                                    if item["odds_id"] == om["odds_id"]
                                ),
                                False
                            )
                            if odds_result:
                                om['result_value'] = odds_result['value']
                        om['max_bet_amount'] = raw.get('max_bet') * om['max_bet_weightage']
                        om.pop('max_bet_weightage')

                        markets.append(om)
                    # markets = self._ordered_market_list(markets)

                game_logo = settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None

                if market_option and market_option.lower() == 'match':
                    for index, value in enumerate(markets):
                        if value['bet_short_name'] == 'WIN':
                            del markets[index]
                            markets = [value] + markets
                            break

                data = {
                    'game_logo' :  game_logo,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name': (
                        raw.get('competition_short_name')
                        if raw.get('competition_short_name')
                        else raw.get('competition_name')
                    ),
                    'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'live_stream' : raw.get('live_stream'),
                    'event_id' : raw.get('id'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z',
                    'in_play' : True if raw.get('in_play') == 1 else False,
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'participant_home_name': (
                        raw.get('participant_home_short_name')
                        if raw.get('participant_home_short_name')
                        else raw.get('participant_home')
                    ),
                    'participant_home_logo' : participant_home_logo if participant_home_logo else game_logo,
                    'participant_away_name': (
                        raw.get('participant_away_short_name')
                        if raw.get('participant_away_short_name')
                        else raw.get('participant_away')
                    ),
                    'participant_away_logo' : participant_away_logo if participant_away_logo else game_logo,
                    'game_market_name' : json_odds['game_market_name'].upper(),
                    # 'odds_id' : json_odds['odds_id'],
                    'status' : json_odds['status'],
                    'max_bet_amount' : raw.get('max_bet') * json_odds['max_bet_weightage'],
                    'num_markets' : raw.get('num_markets'),
                    # 'selection' : reversed(sorted([v for k,v in enumerate(json_odds['odds'])])),
                    'scoreline' : raw.get('scoreline'),
                    'market_tabs': get_market_tabs_for_event(event_id),
                    'markets' : markets
                }

                for k,v in enumerate(json_odds['odds']):
                    data.update({v : "%.2f" % round(json_odds['odds'][v],2) })

                if market_name:
                    if markets:
                        events.append(data)
                else:
                    if len(markets) > 0:
                        events.append(data)

        return Response(sorted(events, key=lambda k: k['event_date']), status=status.HTTP_200_OK)

    def _ordered_market_list(self, data):
        priority_list = ['WIN', 'AH', 'OU', 'OE', 'SPYN', 'SPHA']
        ordered_list = []
        unordered_list = []

        win_list = []
        ah_list = []
        ou_list = []
        oe_list = []
        spyn_list = []
        spha_list = []

        for row in data:
            val = row.get('bet_short_name')
            if val in priority_list:
                if val == 'WIN': win_list.append(row)
                if val == 'AH': ah_list.append(row)
                if val == 'OU': ou_list.append(row)
                if val == 'OE': oe_list.append(row)
                if val == 'SPYN': spyn_list.append(row)
                if val == 'SPHA': spha_list.append(row)
            else:
                unordered_list.append(row)

        ordered_list = ordered_list+win_list+ah_list+ou_list+oe_list+spyn_list+spha_list+unordered_list
        return ordered_list

    def _get_timing_queryset(
            self,
            queryset: QuerySet,
            timing_value: Optional[str] = None
    ) -> str:
        if timing_value not in self.TIMING_QUERY_PARAM_CHOICES:
            return queryset

        if timing_value == self.TIMING_INPLAY:
            return queryset.filter(
                event_date__lte=timezone.now()
            )
        elif timing_value == self.TIMING_TODAY:
            eod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    + datetime.timedelta(hours=24) \
                    - datetime.timedelta(seconds=1)
            return queryset.filter(
                event_date__range=(timezone.now(), eod_dt)
            )
        elif timing_value == self.TIMING_EARLY:
            tomorrow_dt = get_sgt_time_today_at_0hrs_in_utc() \
                    + datetime.timedelta(days=1)
            return queryset.filter(
                event_date__gte=tomorrow_dt
            )

        return queryset

    def _track_channel(self) -> None:
        request = self.request
        if not request.META.get('HTTP_USER_AGENT'):
            return

        WEB_AGENT_RE = re.compile(r".*(Macintosh|Windows)", re.IGNORECASE)
        if WEB_AGENT_RE.match(request.META.get('HTTP_USER_AGENT')):
            channel = 'web'
        else:
            channel = 'wap'

        try:
            valid_channels = ['web', 'mobile', 'wap']
            partner = request.user

            member_log_data = {
                'token': str(partner.token),
                'member_code': partner.member_code,
                'partner_id': partner.partner_account.id,
                'log_type': 'IN',
                'channel': channel if channel in valid_channels else 'web',
                'ip_address': get_client_ip(request)
            }

            partner_member_log(member_log_data)
        except:
            pass


class ResultEventViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    authentication_classes = (EsportsAuthentication,)
    # permission_classes = [IsAuthenticated, ]
    serializer_class = ResultEventSerializer

    def get_queryset(self):
        start_date = timezone.now() - datetime.timedelta(days=3)
        end_date = timezone.now()

        queryset = Event.objects.filter(
                    status=True,
                    event_date__gte=start_date,
                    event_date__lte=end_date.strftime('%Y-%m-%d 23:59:59'),
                    odds_event__bet_type=1,
                    odds_event__status__in=["resulting"],
                    odds_event__market_option="match").order_by('-event_date').distinct()

        return queryset

    def retrieve(self, request, pk):
        channel = request.query_params.get('channel', 'web')

        try:
            valid_channels = ['web', 'mobile', 'wap']
            partner = request.user
            token = partner.token

            member_log_data = {
                    'token' : str(partner.token),
                    'member_code' : partner.member_code,
                    'partner_id' : partner.partner_account.id,
                    'log_type' : 'IN',
                    'channel' : channel if channel in valid_channels else 'web',
                    'ip_address' : get_client_ip(request)
            }

            partner_member_log(member_log_data)
        except:
            pass

        start_date = timezone.now() - datetime.timedelta(days=3)
        end_date = timezone.now()

        self.queryset = Event.objects.filter(
            pk=pk,
            status=True,
            event_date__gte=start_date,
            event_date__lte=end_date.strftime('%Y-%m-%d 23:59:59'),
            odds_event__bet_type=1,
            odds_event__status__in=["resulting"],
            odds_event__market_option="match").order_by('-event_date').distinct()

        if self.queryset.count() == 0:
            raise Http404

        event = connection.cursor()
        odds_con = connection.cursor()
        map_con = connection.cursor()

        sql = """SELECT ev.id,
                            ev.name,
                            ev.event_date,
                            ev.event_closed_date,
                            cr.settlement_status,
                            competition_logo,
                            game_logo,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            ev.scoreline,
                            SUBSTRING_INDEX(scoreline, ':', 1) as scoreline_home,
                            SUBSTRING_INDEX(scoreline, ':', -1) as scoreline_away,
                    (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                    (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                    (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                    (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                    (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                    (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                    (SELECT json_object('odd_id', id, 'odds' , odds) FROM competition_odds WHERE event_id = ev.id AND bet_type_id=1 AND market_option = 'match' AND status='resulting' LIMIT 1) AS json_odds
                    FROM event AS ev
                    LEFT JOIN competition_resultprocessing cr ON cr.event_id = ev.id
                    LEFT JOIN competition AS cp ON cp.id = ev.competition_id
                    LEFT JOIN game_type AS gt ON gt.id = cp.game_type_id
                    WHERE ev.id IN ({}) AND ev.status = 1""" .format(pk)

        event.execute(sql)
        event_desc = event.description

        odds_sql = """SELECT *,
                        co.id as odds_id,
                        co.handicap as handicap,
                        co.bet_type_id as bet_type_id,
                        bt.name as bet_type_name,
                        bt.short_name as bet_short_name,
                        co.status as odds_status,
                        (SELECT result FROM competition_resultprocessing WHERE event_id = co.event_id) as results
                      FROM competition_odds as co
                      LEFT JOIN bet_type AS bt ON bt.id = co.bet_type_id
                      WHERE event_id = {} and bet_selection_won is not null""".format(pk)

        odds_con.execute(odds_sql)
        odds_desc = odds_con.description

        odds_data = []

        for odds in odds_con.fetchall():
            odds_raw = dict(zip([col[0] for col in odds_desc], odds))
            map_option = None

            selection = [v for k,v in enumerate(json.loads(odds_raw.get('odds')))]

            map_result_header = {}

            if odds_raw['market_option'] == 'map' or odds_raw['market_option'] == 'round':
                map_market_name = str(odds_raw['game_market_name'])
                map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
                map_option = "".join(map_number)

                if odds_raw['bet_type_name'].lower() == 'winner':
                    map_results = json.loads(odds_raw['results'])
                    odds_search = next((item for item in map_results if item["odds_id"] == odds_raw['odds_id']), False)
                    map_sql = """SELECT SUBSTRING_INDEX(JSON_UNQUOTE(JSON_EXTRACT('{0}', '$.value')), ':', 1) as scoreline_home,
                                        SUBSTRING_INDEX(JSON_UNQUOTE(JSON_EXTRACT('{0}', '$.value')), ':', -1) as scoreline_away
                              """.format(json.dumps(odds_search))
                    map_con.execute(map_sql)
                    map_desc = map_con.description

                    for mres in map_con.fetchall():
                        map_raw = dict(zip([col[0] for col in map_desc], mres))
                        map_raw.get('scoreline_home')
                        map_result_header = {
                            'home' : int(map_raw.get('scoreline_home')) if map_raw.get('scoreline_home') else 0,
                            'away' : int(map_raw.get('scoreline_away')) if map_raw.get('scoreline_away') else 0
                        }

            data = {
                'odds_id' : odds_raw['odds_id'],
                'game_market_name' : odds_raw['game_market_name'],
                'market_option' : odds_raw['market_option'],
                'market_name' : odds_raw['bet_type_name'] if odds_raw['bet_type_id'] else odds_raw['market_type_name'],
                'handicap' : odds_raw['handicap'],
                'selection' : reversed(sorted(selection)) if 'ou' not in odds_raw['bet_short_name'].lower() else sorted(selection),
                'map_option' : map_option,
                'result' : {
                    'winner' : odds_raw['bet_selection_won']
                    }
                }

            if odds_raw['market_option'] == 'map' and odds_raw['bet_type_name'].lower() == 'winner':
                data.update({'result_header' :  map_result_header})

            odds_data.append(data)

        row = event.fetchone()
        raw = dict(zip([col[0] for col in event_desc], row))
        score = raw.get('scoreline')
        scoreline = [sc for sc in score.split(':')]
        selection = [v.lower() for k,v in enumerate(json.loads(raw.get('json_odds'))['odds'])]

        h = ['home', 'odd', 'over', 'yes']
        a = ['away', 'even', 'under', 'no']
        d = ['draw']


        result_header = {}
        for x in selection:
            if x in h:
                result_header.update({x: int(raw.get('scoreline_home')) if raw.get('scoreline_home') else 0})
            if x in a:
                result_header.update({x: int(raw.get('scoreline_away')) if raw.get('scoreline_away') else 0})

        participant_home_logo = formaturl(raw.get('participant_home_logo'))
        participant_away_logo = formaturl(raw.get('participant_away_logo'))

        settlement_status = raw.get('settlement_status')
        settlement = 'resulting'

        if settlement_status == 'Processed':
            settlement = 'settled'

        game_logo = settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None

        data = {
                'event_id' : raw.get('id'),
                'event_name' : raw.get('name'),
                'event_date' : raw.get('event_date').isoformat() + 'Z',
                'event_closed_date' : raw.get('event_closed_date').isoformat() + 'Z',
                'game_type_id' : raw.get('game_type_id'),
                'game_type_name' : raw.get('game_type_name'),
                'game_logo' : game_logo,
                'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                'competition_id' : raw.get('competition_id'),
                'competition_name' : raw.get('competition_name'),
                'competition_short_name' : raw.get('competition_short_name'),
                'participant_home' : raw.get('participant_home'),
                'participant_home_logo' : participant_home_logo if participant_home_logo else game_logo,
                'participant_away' : raw.get('participant_away'),
                'participant_away_logo' : participant_away_logo if participant_away_logo else game_logo,
                'participant_home_short_name' : raw.get('participant_home_short_name'),
                'participant_away_short_name' : raw.get('participant_away_short_name'),
                'result_header' : result_header,
                'status' : settlement,
                'odds' : odds_data
        }

        return Response(data, status=status.HTTP_200_OK)

    def list(self, request):
        channel = request.query_params.get('channel', 'web')

        try:
            valid_channels = ['web', 'mobile', 'wap']
            partner = request.user
            token = partner.token

            member_log_data = {
                    'token' : str(partner.token),
                    'member_code' : partner.member_code,
                    'partner_id' : partner.partner_account.id,
                    'log_type' : 'IN',
                    'channel' : channel if channel in valid_channels else 'web',
                    'ip_address' : get_client_ip(request)
            }

            partner_member_log(member_log_data)
        except:
            pass

        result_event = []
        ids = ','.join(map(str, self.get_queryset().values_list('id', flat=True)))

        if ids:
            event = connection.cursor()

            sql = """SELECT ev.id,
                            ev.name,
                            ev.event_date,
                            ev.event_closed_date,
                            cr.settlement_status,
                            competition_logo,
                            game_logo,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            ev.scoreline,
                            SUBSTRING_INDEX(scoreline, ':', 1) as scoreline_home,
                            SUBSTRING_INDEX(scoreline, ':', -1) as scoreline_away,
                    (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                    (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                    (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                    (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                    (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                    (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                    (SELECT json_object('odd_id', id, 'odds' , odds, 'status' , status) FROM competition_odds WHERE event_id = ev.id AND bet_type_id=1 AND market_option = 'match' AND status='resulting' LIMIT 1) AS json_odds
                    FROM event AS ev
                    LEFT JOIN competition_resultprocessing cr ON cr.event_id = ev.id
                    LEFT JOIN competition AS cp ON cp.id = ev.competition_id
                    LEFT JOIN game_type AS gt ON gt.id = cp.game_type_id
                    WHERE ev.id IN ({}) AND ev.status = 1""" .format(ids)

            event.execute(sql)
            event_desc = event.description

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))

                result_header = {
                        'home' : int(raw.get('scoreline_home')) if raw.get('scoreline_home') else 0,
                        'away' : int(raw.get('scoreline_away')) if raw.get('scoreline_away') else 0
                }

                settlement_status = raw.get('settlement_status')
                settlement = 'resulting'

                if settlement_status == 'Processed':
                    settlement = 'settled'

                game_logo = settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None
                data = {
                    'event_id' : raw.get('id'),
                    'event_name' : raw.get('name'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z',
                    'event_closed_date' : raw.get('event_closed_date').isoformat() + 'Z',
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'game_logo' : game_logo,
                    'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name' : raw.get('competition_name'),
                    'competition_short_name' : raw.get('competition_short_name'),
                    'participant_home' : raw.get('participant_home'),
                    'participant_home_logo' : participant_home_logo if participant_home_logo else game_logo,
                    'participant_away' : raw.get('participant_away'),
                    'participant_away_logo' : participant_away_logo if participant_away_logo else game_logo,
                    'participant_home_short_name' : raw.get('participant_home_short_name'),
                    'participant_away_short_name' : raw.get('participant_away_short_name'),
                    'status' : settlement,
                    'result' :result_header
                }

                result_event.append(data)

        return Response(sorted(result_event, key=lambda k: k['event_date'], reverse=True), status=status.HTTP_200_OK)


class ResultEventV2ViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    TIMING_QUERY_TODAY = 'today'
    TIMING_QUERY_YESTERDAY = 'yesterday'
    TIMING_QUERY_DAY_BEFORE = 'day_before'
    TIMING_QUERY_CHOICES = (
        TIMING_QUERY_TODAY,
        TIMING_QUERY_YESTERDAY,
        TIMING_QUERY_DAY_BEFORE
    )


    model = Event
    authentication_classes = (EsportsAuthentication,)
    serializer_class = ResultEventSerializer

    def get_queryset(self):
        date_filter = {}
        date = self.request.query_params.get('date')
        if not date:
            start_date = timezone.now() - datetime.timedelta(days=3)
            end_date = timezone.now()
            date_filter = {
                'event_date__gte': start_date,
                'event_date__lte': end_date.strftime('%Y-%m-%d 23:59:59'),
            }
        else:
            start_date = datetime.datetime.strptime(date, '%Y-%m-%d')
            start_date = start_date - datetime.timedelta(hours=8)
            end_date = (
                start_date + datetime.timedelta(days=1)
                - datetime.timedelta(seconds=1)
            )
            date_filter = {
                'event_date__range': (start_date, end_date)
            }

        queryset = Event.objects.filter(
                    status=True,
                    odds_event__bet_type=1,
                    odds_event__status__in=["resulting"],
                    odds_event__market_option="match", **date_filter).order_by('-event_date').distinct()

        return queryset

    def retrieve(self, request, pk):
        channel = request.query_params.get('channel', 'web')

        try:
            valid_channels = ['web', 'mobile', 'wap']
            partner = request.user
            token = partner.token

            member_log_data = {
                    'token' : str(partner.token),
                    'member_code' : partner.member_code,
                    'partner_id' : partner.partner_account.id,
                    'log_type' : 'IN',
                    'channel' : channel if channel in valid_channels else 'web',
                    'ip_address' : get_client_ip(request)
            }

            partner_member_log(member_log_data)
        except:
            pass

        start_date = timezone.now() - datetime.timedelta(days=3)
        end_date = timezone.now()

        self.queryset = Event.objects.filter(
            pk=pk,
            status=True,
            event_date__gte=start_date,
            event_date__lte=end_date.strftime('%Y-%m-%d 23:59:59'),
            odds_event__bet_type=1,
            odds_event__status__in=["resulting"],
            odds_event__market_option="match").order_by('-event_date').distinct()

        if self.queryset.count() == 0:
            raise Http404

        event = connection.cursor()
        odds_con = connection.cursor()
        map_con = connection.cursor()

        sql = """SELECT ev.id,
                            ev.name,
                            ev.event_date,
                            ev.event_closed_date,
                            cr.settlement_status,
                            competition_logo,
                            game_logo,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            ev.scoreline,
                            SUBSTRING_INDEX(scoreline, ':', 1) as scoreline_home,
                            SUBSTRING_INDEX(scoreline, ':', -1) as scoreline_away,
                    (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                    (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                    (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                    (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                    (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                    (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                    (SELECT json_object('odd_id', id, 'odds' , odds) FROM competition_odds WHERE event_id = ev.id AND bet_type_id=1 AND market_option = 'match' AND status='resulting' LIMIT 1) AS json_odds
                    FROM event AS ev
                    LEFT JOIN competition_resultprocessing cr ON cr.event_id = ev.id
                    LEFT JOIN competition AS cp ON cp.id = ev.competition_id
                    LEFT JOIN game_type AS gt ON gt.id = cp.game_type_id
                    WHERE ev.id IN ({}) AND ev.status = 1""" .format(pk)

        event.execute(sql)
        event_desc = event.description

        odds_sql = """SELECT *,
                        co.id as odds_id,
                        co.handicap as handicap,
                        co.bet_type_id as bet_type_id,
                        bt.name as bet_type_name,
                        bt.short_name as bet_short_name,
                        co.status as odds_status,
                        (SELECT result FROM competition_resultprocessing WHERE event_id = co.event_id) as results
                      FROM competition_odds as co
                      LEFT JOIN bet_type AS bt ON bt.id = co.bet_type_id
                      WHERE event_id = {} and bet_selection_won is not null""".format(pk)

        odds_con.execute(odds_sql)
        odds_desc = odds_con.description

        odds_data = []

        for odds in odds_con.fetchall():
            odds_raw = dict(zip([col[0] for col in odds_desc], odds))
            map_option = None

            selection = [v for k,v in enumerate(json.loads(odds_raw.get('odds')))]

            map_result_header = {}

            if odds_raw['market_option'] == 'map' or odds_raw['market_option'] == 'round':
                map_market_name = str(odds_raw['game_market_name'])
                map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
                map_option = "".join(map_number)

                if odds_raw['bet_type_name'].lower() == 'winner':
                    map_results = json.loads(odds_raw['results'])
                    odds_search = next((item for item in map_results if item["odds_id"] == odds_raw['odds_id']), False)
                    map_sql = """SELECT SUBSTRING_INDEX(JSON_UNQUOTE(JSON_EXTRACT('{0}', '$.value')), ':', 1) as scoreline_home,
                                        SUBSTRING_INDEX(JSON_UNQUOTE(JSON_EXTRACT('{0}', '$.value')), ':', -1) as scoreline_away
                              """.format(json.dumps(odds_search))
                    map_con.execute(map_sql)
                    map_desc = map_con.description

                    for mres in map_con.fetchall():
                        map_raw = dict(zip([col[0] for col in map_desc], mres))
                        map_raw.get('scoreline_home')
                        map_result_header = {
                            'home' : int(map_raw.get('scoreline_home')) if map_raw.get('scoreline_home') else 0,
                            'away' : int(map_raw.get('scoreline_away')) if map_raw.get('scoreline_away') else 0
                        }

            data = {
                'odds_id': odds_raw['odds_id'],
                'game_market_name': odds_raw['game_market_name'],
                'market_option': odds_raw['market_option'],
                'market_name': odds_raw['bet_type_name'] if odds_raw['bet_type_id'] else odds_raw['market_type_name'],
                'handicap': odds_raw['handicap'],
                'selection': reversed(sorted(selection)) if 'ou' not in odds_raw['bet_short_name'].lower() else sorted(selection),
                'map_option': map_option,
                'selection_won': odds_raw['bet_selection_won']
            }

            if odds_raw['market_option'] == 'map' and odds_raw['bet_type_name'].lower() == 'winner':
                data.update({'result_header' :  map_result_header})

            odds_data.append(data)
        odds_data = self._ordered_market_list(odds_data)

        row = event.fetchone()
        raw = dict(zip([col[0] for col in event_desc], row))
        score = raw.get('scoreline')
        scoreline = [sc for sc in score.split(':')]
        selection = [v.lower() for k,v in enumerate(json.loads(raw.get('json_odds'))['odds'])]

        h = ['home', 'odd', 'over', 'yes']
        a = ['away', 'even', 'under', 'no']
        d = ['draw']

        result_header = {}
        for x in selection:
            if x in h:
                result_header.update({x: int(raw.get('scoreline_home')) if raw.get('scoreline_home') else 0})
            if x in a:
                result_header.update({x: int(raw.get('scoreline_away')) if raw.get('scoreline_away') else 0})

        participant_home_logo = formaturl(raw.get('participant_home_logo'))
        participant_away_logo = formaturl(raw.get('participant_away_logo'))

        settlement_status = raw.get('settlement_status')
        settlement = 'resulting'

        if settlement_status == 'Processed':
            settlement = 'settled'

        event_id = raw.get('id')

        game_logo = settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None
        competition_name = raw.get('competition_name')
        competition_short_name = raw.get('competition_short_name')

        data = {
            'event_id': event_id,
            'event_name': raw.get('name'),
            'event_date': raw.get('event_date').isoformat() + 'Z',
            'event_closed_date': raw.get('event_closed_date').isoformat() + 'Z',
            'game_type_id': raw.get('game_type_id'),
            'game_type_name': raw.get('game_type_name'),
            'game_logo': game_logo,
            'competition_logo': settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
            'competition_id': raw.get('competition_id'),
            'competition_name': competition_short_name if competition_short_name else competition_name,
            'competition_short_name': competition_short_name if competition_short_name else competition_name,
            'participant_home': raw.get('participant_home'),
            'participant_home_logo': participant_home_logo if participant_home_logo else game_logo,
            'participant_away': raw.get('participant_away'),
            'participant_away_logo': participant_away_logo if participant_away_logo else game_logo,
            'participant_home_short_name': raw.get('participant_home_short_name'),
            'participant_away_short_name': raw.get('participant_away_short_name'),
            'result_header': result_header,
            'status': settlement,
            'markets': odds_data,
            'market_tabs': get_market_tabs_for_event(event_id)
        }

        return Response(data, status=status.HTTP_200_OK)

    def list(self, request):
        channel = request.query_params.get('channel', 'web')
        event_id = request.query_params.get('event_id')
        market_option = request.query_params.get('market_option')
        map_option = request.query_params.get('map_option')
        game_type_id = request.query_params.get('game_type_id')
        q_timing = request.query_params.get('timing')
        q_date = request.query_params.get('date')

        if q_timing and q_date:
            raise HttpBadRequestException(
                detail=(
                    'Request must not have query_param '
                    'values for both "date" & "timing"'
                )
            )

        try:
            valid_channels = ['web', 'mobile', 'wap']
            partner = request.user
            token = partner.token

            member_log_data = {
                    'token' : str(partner.token),
                    'member_code' : partner.member_code,
                    'partner_id' : partner.partner_account.id,
                    'log_type' : 'IN',
                    'channel' : channel if channel in valid_channels else 'web',
                    'ip_address' : get_client_ip(request)
            }

            partner_member_log(member_log_data)
        except:
            pass

        result_event = []
        queryset = self.get_queryset()

        if event_id:
            queryset = queryset.filter(pk=event_id)

        where = ""
        if game_type_id:
            where = "AND gt.id = {}".format(game_type_id)

        mt_option = ''

        if market_option:
            if market_option.lower() == 'match':
                mt_option = "AND market_option='match'"
            elif market_option.lower() == 'map':
                mt_option = "AND market_option='map' AND game_market_name like '%{}%'".format(map_option)

        ids = ','.join(map(str, queryset.values_list('id', flat=True)))

        if ids:
            event = connection.cursor()
            odds_con = connection.cursor()
            map_con = connection.cursor()

            sql = """
                SELECT ev.id,
                    ev.name,
                    ev.event_date,
                    ev.event_closed_date,
                    cr.settlement_status,
                    competition_logo,
                    game_logo,
                    gt.name AS game_type_name,
                    gt.id AS game_type_id,
                    cp.id AS competition_id,
                    cp.name as competition_name,
                    cp.short_name AS competition_short_name,
                    ev.scoreline,
                    SUBSTRING_INDEX(scoreline, ':', 1) as scoreline_home,
                    SUBSTRING_INDEX(scoreline, ':', -1) as scoreline_away,
                    (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                    (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                    (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                    (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                    (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                    (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                    (SELECT json_object('odd_id', id, 'odds' , odds) FROM competition_odds WHERE event_id = ev.id AND bet_type_id=1 AND market_option = 'match' AND status='resulting' LIMIT 1) AS json_odds
                FROM event AS ev
                LEFT JOIN competition_resultprocessing cr ON cr.event_id = ev.id
                LEFT JOIN competition AS cp ON cp.id = ev.competition_id
                LEFT JOIN game_type AS gt ON gt.id = cp.game_type_id
                WHERE
                    ev.id IN ({event_ids})
                    AND ev.status = 1
                    {where}
                    {timing_where_query}
                    {without_event_id_prev_3days_where_query}
                    {where_date}
            """.format(
                event_ids=ids,
                where=where,
                timing_where_query=self._get_timing_where_query(
                    'ev', q_timing
                ),
                without_event_id_prev_3days_where_query=(
                    self._get_prev_3days_where_query(
                        'ev',
                        request.query_params.get('event_id')
                    )
                    if not q_date else ""
                ),
                where_date=self._get_date_where_query('ev', q_date)
            )

            odds_sql = """
                    SELECT *,
                        co.id as odds_id,
                        co.event_id as event_id,
                        co.handicap as handicap,
                        co.bet_type_id as bet_type_id,
                        bt.name as bet_type_name,
                        bt.short_name as bet_short_name,
                        co.status as odds_status,
                        (SELECT result FROM competition_resultprocessing WHERE event_id = co.event_id) as results
                      FROM competition_odds as co
                      LEFT JOIN bet_type AS bt ON bt.id = co.bet_type_id
                      LEFT JOIN event ON event.id = co.event_id
                      WHERE event_id IN ({event_ids})
                        AND bet_selection_won is not null
                        {mt_option}
                        {timing_where_query}
                        {without_event_id_prev_3days_where_query}
                        {where_date}
            """.format(
                event_ids=ids,
                mt_option=mt_option,
                timing_where_query=self._get_timing_where_query(
                    'event', q_timing
                ),
                without_event_id_prev_3days_where_query=(
                    self._get_prev_3days_where_query(
                        'event',
                        request.query_params.get('event_id')
                    )
                    if not q_date else ""
                ),
                where_date=self._get_date_where_query('event', q_date)
            )
            LOGGER.debug('sql: %s', sql)
            LOGGER.debug('odds_sql: %s', odds_sql)

            event.execute(sql)
            event_desc = event.description
            odds_con.execute(odds_sql)
            odds_desc = odds_con.description

            odds_map = {}

            for odds in odds_con.fetchall():
                odds_raw = dict(zip([col[0] for col in odds_desc], odds))

                map_option = None

                selection = [v for k,v in enumerate(json.loads(odds_raw.get('odds')))]

                map_result_header = {}

                if odds_raw['market_option'] == 'map' or odds_raw['market_option'] == 'round':
                    map_market_name = str(odds_raw['game_market_name'])
                    map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
                    map_option = "".join(map_number)

                    if odds_raw['bet_type_name'].lower() == 'winner':
                        map_results = json.loads(odds_raw['results'])
                        odds_search = next((item for item in map_results if item["odds_id"] == odds_raw['odds_id']), False)
                        map_sql = """SELECT SUBSTRING_INDEX(JSON_UNQUOTE(JSON_EXTRACT('{0}', '$.value')), ':', 1) as scoreline_home,
                                            SUBSTRING_INDEX(JSON_UNQUOTE(JSON_EXTRACT('{0}', '$.value')), ':', -1) as scoreline_away
                                  """.format(json.dumps(odds_search))
                        map_con.execute(map_sql)
                        map_desc = map_con.description

                        for mres in map_con.fetchall():
                            map_raw = dict(zip([col[0] for col in map_desc], mres))
                            map_raw.get('scoreline_home')
                            map_result_header = {
                                'home' : int(map_raw.get('scoreline_home')) if map_raw.get('scoreline_home') else 0,
                                'away' : int(map_raw.get('scoreline_away')) if map_raw.get('scoreline_away') else 0
                            }

                odds_search = False

                if odds_raw['results']:
                    odds = json.loads(odds_raw['results'])
                    odds_search = next((item for item in odds if item["odds_id"] == odds_raw['odds_id']), False)

                scoreline = None
                if odds_search:
                    if odds_search['result_type'].lower() == 'scoreline':
                        scoreline = odds_search['value']

                data = {
                    'event_id' : odds_raw['event_id'],
                    'odds_id' : odds_raw['odds_id'],
                    'game_market_name' : odds_raw['game_market_name'],
                    'market_option' : odds_raw['market_option'],
                    'market_name' : odds_raw['bet_type_name'] if odds_raw['bet_type_id'] else odds_raw['market_type_name'],
                    'handicap' : odds_raw['handicap'],
                    'selection' : reversed(sorted(selection)) if 'ou' not in odds_raw['bet_short_name'].lower() else sorted(selection),
                    'map_option' : map_option,
                    'scoreline' : scoreline,
                    'selection_won': odds_raw['bet_selection_won'],
                    'bet_short_name': odds_raw['bet_short_name'],
                }

                if odds_raw['market_option'] == 'map' and odds_raw['bet_type_name'].lower() == 'winner':
                    data.update({'result_header' :  map_result_header})

                if odds_raw['event_id'] not in odds_map:
                    odds_map[odds_raw['event_id']] = []
                odds_map[odds_raw['event_id']].append(data)

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))

                event_id = raw.get('id')
                score = raw.get('scoreline')
                scoreline = [sc for sc in score.split(':')]
                selection = [v.lower() for k,v in enumerate(json.loads(raw.get('json_odds'))['odds'])]

                h = ['home', 'odd', 'over', 'yes']
                a = ['away', 'even', 'under', 'no']
                d = ['draw']

                result_header = {}
                for x in selection:
                    if x in h:
                        result_header.update({x: int(raw.get('scoreline_home')) if raw.get('scoreline_home') else 0})
                    if x in a:
                        result_header.update({x: int(raw.get('scoreline_away')) if raw.get('scoreline_away') else 0})

                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))

                settlement_status = raw.get('settlement_status')
                settlement = 'resulting'

                if settlement_status == 'Processed':
                    settlement = 'settled'

                event_id = raw.get('id')
                game_logo = settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None

                market_list = odds_map[event_id] if event_id in odds_map else []
                market_list = self._ordered_market_list(market_list)
                competition_name = raw.get('competition_name')
                competition_short_name = raw.get('competition_short_name')
                event_closed_date = raw.get('event_closed_date').isoformat() + 'Z' if raw.get('event_closed_date') else None

                data = {
                    'event_id': event_id,
                    'event_name': raw.get('name'),
                    'event_date': raw.get('event_date').isoformat() + 'Z',
                    'event_closed_date': event_closed_date,
                    'game_type_id': raw.get('game_type_id'),
                    'game_type_name': raw.get('game_type_name'),
                    'game_logo': game_logo,
                    'competition_logo': settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'competition_id': raw.get('competition_id'),
                    'competition_name': competition_short_name if competition_short_name else competition_name,
                    'competition_short_name': competition_short_name if competition_short_name else competition_name,
                    'participant_home_name': (
                        raw.get('participant_home_short_name')
                        if raw.get('participant_home_short_name')
                        else raw.get('participant_home')
                    ),
                    'participant_home_logo': participant_home_logo if participant_home_logo else game_logo,
                    'participant_away_name': (
                        raw.get('participant_away_short_name')
                        if raw.get('participant_away_short_name')
                        else raw.get('participant_away')
                    ),
                    'participant_away_logo': participant_away_logo if participant_away_logo else game_logo,
                    'result_header': result_header,
                    'status': settlement,
                    'markets': market_list,
                    'market_tabs': get_market_tabs_for_event(event_id)
                }

                result_event.append(data)

        return Response(sorted(result_event, key=lambda k: k['event_date'], reverse=True), status=status.HTTP_200_OK)

    def _ordered_market_list(self, data):
        priority_list = ['WIN', 'AH', 'OU', 'OE', 'SPYN', 'SPHA']
        ordered_list = []
        unordered_list = []

        win_list = []
        ah_list = []
        ou_list = []
        oe_list = []
        spyn_list = []
        spha_list = []

        for row in data:
            val = row.get('bet_short_name')
            if val in priority_list:
                if val == 'WIN': win_list.append(row)
                if val == 'AH': ah_list.append(row)
                if val == 'OU': ou_list.append(row)
                if val == 'OE': oe_list.append(row)
                if val == 'SPYN': spyn_list.append(row)
                if val == 'SPHA': spha_list.append(row)
            else:
                unordered_list.append(row)

        ordered_list = ordered_list+win_list+ah_list+ou_list+oe_list+spyn_list+spha_list+unordered_list
        return ordered_list

    def _get_timing_where_query(
            self,
            table_name: str = 'event',
            param: Optional[str] = None
    ) -> str:
        if param not in self.TIMING_QUERY_CHOICES:
            return ""

        sod_dt_str = ""
        eod_dt_str = ""
        if param == self.TIMING_QUERY_TODAY:
            today_sod_dt = get_sgt_time_today_at_0hrs_in_utc()
            today_eod_dt = today_sod_dt \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            sod_dt_str = today_sod_dt.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            eod_dt_str = today_eod_dt.strftime(
                "%Y-%m-%d %H:%M:%S"
            )

        elif param == self.TIMING_QUERY_YESTERDAY:
            yesterday_sod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                - datetime.timedelta(hours=24)
            yesterday_eod_dt = yesterday_sod_dt \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            sod_dt_str = yesterday_sod_dt.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            eod_dt_str = yesterday_eod_dt.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        elif param == self.TIMING_QUERY_DAY_BEFORE:
            daybefore_sod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                - datetime.timedelta(hours=48)
            daybefore_eod_dt = daybefore_sod_dt \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            sod_dt_str = daybefore_sod_dt.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            eod_dt_str = daybefore_eod_dt.strftime(
                "%Y-%m-%d %H:%M:%S"
            )

        if sod_dt_str and eod_dt_str:
            return """
                AND {table_name}.event_date BETWEEN
                    "{sod_dt}" AND "{eod_dt}"
            """.format(
                table_name=table_name,
                sod_dt=sod_dt_str,
                eod_dt=eod_dt_str,
            )
        return ""

    def _get_prev_3days_where_query(
            self,
            table_name: str = 'event',
            event_id: Optional[int] = None
    ) -> str:
        if event_id:
            return ""

        prev_3days_dt = get_sgt_time_today_at_0hrs_in_utc() \
            - datetime.timedelta(hours=72)

        return 'AND {table_name}.event_date >= "{prev_3days_dt}"'.format(
            table_name=table_name,
            prev_3days_dt=prev_3days_dt.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        )

    def _get_date_where_query(self, table_name: str, date_str: str) -> str:
        if not date_str:
            return ""

        date = datetime.datetime.strptime(date_str, "%Y-%m-%d")
        sod_datetime = date - datetime.timedelta(days=1)
        return (
            'AND {table_name}.event_date BETWEEN "{sod}" AND "{eod}"'
        ).format(
            table_name=table_name,
            sod='{} 16:00:00'.format(sod_datetime.strftime('%Y-%m-%d')),
            eod='{} 15:59:59'.format(date.strftime('%Y-%m-%d'))
        )


class GCNotificationsViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Notifications
    permission_classes = [IsAuthenticated, ]
    serializer_class = NotificationsSerializer
    queryset = Notifications.objects.all().order_by('-notification_datetime')

    def list(self, request):
        end_date = timezone.now()
        start_date = end_date - datetime.timedelta(days=7)
        queryset = self.queryset.filter(notification_datetime__range=[start_date, end_date])
        serializer = NotificationsSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class GameV2ViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    model = GameType
    permission_classes = [IsAuthenticated, ]

    TIMING_QUERY_TODAY = 'today'
    TIMING_QUERY_INPLAY = 'inplay'
    TIMING_QUERY_EARLY = 'early'
    TIMING_QUERY_REST = 'rest'
    TIMING_QUERY_CHOICES = (
        TIMING_QUERY_TODAY,
        TIMING_QUERY_INPLAY,
        TIMING_QUERY_EARLY,
        TIMING_QUERY_REST,
    )

    def get_queryset(self):
        request = self.request
        q_date = request.query_params.get('date')
        q_settlement_status = request.query_params.get('settlement_status')

        q_date = (
            parse_datetime('{} 00:00:00'.format(q_date))
            if q_date else None
        )

        q_kwargs = self._get_timing_queryset(
            request.query_params.get('timing')
        )
        q_kwargs.update({
            'competition_game_type__event__status': True,
            'competition_game_type__event__odds_event__bet_type__id': 1,
            'competition_game_type__event__odds_event__market_option': 'match',
            'competition_game_type__event__odds_event__status__in': ('open', 'pause'),
        })
        if q_date:
            sod_dt = q_date \
                - datetime.timedelta(hours=8)
            eod_dt = sod_dt \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            q_kwargs['competition_game_type__event__event_date__range'] = (sod_dt, eod_dt)
        if q_settlement_status == 'true':
            q_kwargs['competition_game_type__event__resultprocessing_event__settlement_status'] = 'Processed'

        queryset = GameType.objects.filter(**q_kwargs)
        return queryset

    def retrieve(self, request, pk=None):
        queryset = self.get_queryset()
        game_queryset = queryset.values(
                'id', 'name', 'short_name', 'game_logo'
            ).\
            annotate(event_count=Count('competition_game_type__event__id')).\
            order_by('-event_count')
        game = game_queryset.filter(id=pk).first()
        data = {}
        if game:
            data = {
                'game_id': game.get('id'),
                'game_short_name': game.get('short_name'),
                'game_name': game.get('name'),
                'game_logo': (
                    settings.S3_URL + game.get('game_logo')
                    if game.get('game_logo') else None
                ),
                'event_count': game.get('event_count'),
                'markets': self._get_markets(
                    queryset.filter(id=game.get('id'))
                    .values_list(
                        'competition_game_type__event__id',
                        flat=True
                    )
                )
            }
        else:
            try:
                game = GameType.objects.values(
                    'id', 'name', 'short_name', 'game_logo'
                ).get(id=pk)
                data = {
                    'game_id': game.get('id'),
                    'game_short_name': game.get('short_name'),
                    'game_name': game.get('name'),
                    'game_logo': (
                        settings.S3_URL + game.get('game_logo')
                        if game.get('game_logo') else None
                    ),
                    'event_count': 0,
                    'markets': []
                }
            except GameType.DoesNotExist:
                raise NotFound()
        return Response(data, status=status.HTTP_200_OK)

    def list(self, request):
        data = cache.get_or_set(self._get_cache_key(), self._get_list_data, 60)
        return Response(data, status=status.HTTP_200_OK)

    def _get_list_data(self):
        queryset = self.get_queryset()
        game_queryset = queryset.values(
                'id', 'name', 'short_name', 'game_logo'
            ).\
            annotate(event_count=Count('competition_game_type__event__id')).\
            order_by('-event_count')
        data = [
            {
                'game_id': game.get('id'),
                'game_short_name': game.get('short_name'),
                'game_name': game.get('name'),
                'game_logo': (
                    settings.S3_URL + game.get('game_logo')
                    if game.get('game_logo') else None
                ),
                'event_count': game.get('event_count'),
                'markets': self._get_markets(
                    queryset.filter(id=game.get('id'))
                    .values_list(
                        'competition_game_type__event__id',
                        flat=True
                    )
                )
            }
            for game in game_queryset
        ]
        data += [
            {
                'game_id': game.get('id'),
                'game_short_name': game.get('short_name'),
                'game_name': game.get('name'),
                'game_logo': (
                    settings.S3_URL + game.get('game_logo')
                    if game.get('game_logo') else None
                ),
                'event_count': 0,
                'markets': []
            }
            for game in GameType.objects.values(
                'id', 'name', 'short_name', 'game_logo'
            ).exclude(id__in=[d['game_id'] for d in data]).order_by('id')
        ]
        return data

    def _get_cache_key(self):
        key = '{0}?{1}'.format(self.request.path, self.request.query_params)
        return key

    def _get_markets(self, event_ids: List[int]) -> List[Dict[str, Any]]:
        if not event_ids:
            return []

        q_settlement_status = self.request.\
                query_params.\
                get('settlement_status')
        market_queryset = Odds.objects.values(
                'market_type_name', 'bet_type__short_name'
            ).annotate(market_count=Count('*')).\
            order_by('-market_count').\
            filter(
                event__id__in=event_ids,
                status__in=('open', 'pause'),
            )
        if q_settlement_status == 'true':
            market_queryset = market_queryset.filter(
                bet_type__name='win',
                market_option='match',
                settlement_status='settled'
            )
        market_list =  [
            {
                'market_name': market.get('market_type_name'),
                'bet_short_name': market.get('bet_type__short_name'),
                'market_count': market.get('market_count')
            }
            for market in market_queryset
        ]
        return self._ordered_market_list(market_list)

    def _ordered_market_list(self, data):
        priority_list = ['WINNER', 'WINNER (MAPS)', 'MAP HANDICAP', 'TOTAL MAPS']
        ordered_list = []
        unordered_list = []

        for row in data:
            val = row.get('market_name')
            if val in priority_list:
                ordered_list.insert(priority_list.index(val), row)
            else:
                unordered_list.append(row)

        ordered_list = ordered_list + unordered_list
        return ordered_list

    def _get_timing_queryset(
            self,
            timing: Optional[str] = None
    ) -> Dict['str', Any]:
        if timing not in self.TIMING_QUERY_CHOICES:
            return {}

        if timing == self.TIMING_QUERY_TODAY:
            start_date = timezone.now()
            end_date = get_sgt_time_today_at_0hrs_in_utc() \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            return {
                'competition_game_type__event__event_date__range': (start_date, end_date)
            }
        if timing == self.TIMING_QUERY_INPLAY:
            return {
                'competition_game_type__event__event_date__lte': timezone.now()
            }
        if timing == self.TIMING_QUERY_EARLY:
            start_date = get_sgt_time_today_at_0hrs_in_utc() \
                + datetime.timedelta(hours=24)
            return {
                'competition_game_type__event__event_date__gte': start_date
            }
        if timing == self.TIMING_QUERY_REST:
            start_date = get_sgt_time_today_at_0hrs_in_utc() \
                - datetime.timedelta(hours=72)
            end_date = get_sgt_time_today_at_0hrs_in_utc() \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            return {
                'competition_game_type__event__event_date__range': (start_date, end_date)
            }

        return {}

class GameViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = GameType
    permission_classes = [IsAuthenticated, ]
    serializer_class = GameSerializer
    queryset = GameType.objects.all().order_by('id')

    def list(self, request):
        queryset = self.queryset

        serializer = GameSerializer(queryset, many=True)
        return Response(sorted(serializer.data, key=lambda k: k['event_count'], reverse=True), status=status.HTTP_200_OK)

class GameAdsViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = GameType
    permission_classes = [IsAuthenticated, ]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = GameAdsSerializer
    queryset = GameAds.objects.all().order_by('id')

class MemberCurrentViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = PartnerAccount
    permission_classes = [IsAuthenticated, ]
    serializer_class = MemberSerializer
    queryset = PartnerAccount.objects.all().order_by('id')

class GCTransactionViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    TRANSACTION_STATUS_QUERY_CURRENT = 'current'
    TRANSACTION_STATUS_QUERY_HISTORY = 'history'
    TRANSACTION_STATUS_QUERY_CHOICES = (
        TRANSACTION_STATUS_QUERY_CURRENT,
        TRANSACTION_STATUS_QUERY_HISTORY
    )
    TRANSACTION_TIMING_QUERY_TODAY = 'today'
    TRANSACTION_TIMING_QUERY_YESTERDAY = 'yesterday'
    TRANSACTION_TIMING_QUERY_REST = 'rest'
    TRANSACTION_TIMING_QUERY_ALL = 'all'
    TRANSACTION_TIMING_QUERY_INPLAY = 'inplay'
    TRANSACTION_TIMING_QUERY_CHOICES = (
        TRANSACTION_TIMING_QUERY_TODAY,
        TRANSACTION_TIMING_QUERY_YESTERDAY,
        TRANSACTION_TIMING_QUERY_REST,
        TRANSACTION_TIMING_QUERY_ALL,
        TRANSACTION_TIMING_QUERY_INPLAY
    )

    TRANSACTION_STATUS_TIMING_QUERY_CONSTRAINT = {
        TRANSACTION_STATUS_QUERY_CURRENT: [
            i for i in TRANSACTION_TIMING_QUERY_CHOICES
        ],
        TRANSACTION_STATUS_QUERY_HISTORY: [
            TRANSACTION_TIMING_QUERY_TODAY,
            TRANSACTION_TIMING_QUERY_YESTERDAY,
            TRANSACTION_TIMING_QUERY_REST
        ]
    }

    """
    List all of transactions
    """
    model = Transaction
    authentication_classes = (PartnerAuthentication, )
    serializer_class = GCTransactionSerializer
    queryset = Transaction.objects.all().order_by('-date_created')

    def list(self, request):
        transactions = []

        cursor = connection.cursor()
        queryset = """SELECT *,
                             transaction.date_created as transaction_date,
                             competition.name as competition_name,
                             competition.short_name as competition_short_name,
                             p_home.name AS participant_home_name,
                             p_away.name AS participant_away_name,
                             p_home.short_name AS participant_home_short_name,
                             p_away.short_name AS participant_away_short_name,
                             event.event_date as event_date,
                             game_type.game_logo as game_logo
                      FROM transaction
                      LEFT JOIN competition_odds ON competition_odds.id = transaction.odd_id
                      LEFT JOIN event ON event.id = competition_odds.event_id
                      LEFT JOIN competition ON competition.id = event.competition_id
                      LEFT JOIN game_type ON game_type.id=competition.game_type_id
                      LEFT JOIN participant p_home ON p_home.id = event.home_participant_id
                      LEFT JOIN participant p_away ON p_away.id = event.away_participant_id
                      WHERE member_id={user_id} and transaction_type = 'bet'
                        {transaction_timing_where_query}
                      ORDER BY transaction.date_created DESC
        """.format(
            user_id=request.user.id,
            transaction_timing_where_query=(
                self._get_transaction_timing_where_query(
                    'event',
                    request.query_params.get('timing')
                )
            )
        )

        q_timing = request.query_params.get('timing')
        q_transaction_type = request.query_params.get('transaction_type')
        timing_constraint = self.TRANSACTION_STATUS_TIMING_QUERY_CONSTRAINT[
            q_transaction_type
        ] if q_transaction_type is not None else []

        if q_transaction_type \
                and q_timing \
                and q_timing not in timing_constraint:
            return Response(
                {
                    'error': 'allowed timing for {0}: {1}'.format(
                        q_transaction_type,
                        self.TRANSACTION_STATUS_TIMING_QUERY_CONSTRAINT[
                                q_transaction_type
                        ]
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        cursor.execute(queryset)
        desc = cursor.description
        for row in cursor.fetchall():
            odds_handicap = {}
            raw = dict(zip([col[0] for col in desc], row))

            event_date = raw.get('event_date')
            data = {
                'transaction_type' : raw.get('transaction_type'),
                'currency' : raw.get('currency'),
                'amount' : raw.get('amount'),
                'date_created' : raw.get('transaction_date').isoformat() + 'Z',
                'event_date': (
                    (event_date.isoformat() + 'Z')
                    if event_date else None
                ),
                'game_logo': (
                    (settings.S3_URL + raw.get('game_logo'))
                    if raw.get('game_logo') else None
                ),
            }

            if raw.get('transaction_type') == 'deposit' or raw.get('transaction_type') == 'withdraw':
                data.update({'reference_no' : raw.get('reference_no')})
            elif raw.get('transaction_type') == 'bet':
                result = '-'
                combo = False
                try:
                    bet = BetPlacement.get(id=raw.get('reference_no'))
                except:
                    bet = BetPlacement.filter(combo_bet_id=raw.get('reference_no')).first()
                if bet:
                    if bet.combo_status:
                        combo = ComboBets.objects.filter(id=raw.get('reference_no')).first()
                    if bet.result:
                        result = round(bet.winnings,2) if bet.result == 'win' else -(bet.bet_amount)

                    if q_transaction_type \
                        and not self._is_status_good_for_transaction_type(
                                q_transaction_type,
                                bet.status
                            ):
                        continue


                    data.update({
                        'bet_id' : bet.id,
                        'reference_no' : bet.id,
                        'bet_selection': bet.bet_selection_type,
                        'odds' : round(bet.odds,2) if not bet.combo_status else round(combo.combo_odds,2),
                        'handicap' : bet.handicap,
                        'status' : bet.status,
                        'earnings' : result,
                        'game_type_name' : bet.game_type_name,
                        'game_market_name' : bet.game_market_name,
                        'competition_name': (
                            raw.get('competition_short_name')
                            if raw.get('competition_short_name')
                            else bet.competition_name
                        ),
                        'participant_home_name': (
                            raw.get('participant_home_short_name')
                            if raw.get('participant_home_short_name')
                            else raw.get('participant_home_name')
                        ),
                        'participant_away_name': (
                            raw.get('participant_away_short_name')
                            if raw.get('participant_away_short_name')
                            else raw.get('participant_away_name')
                        ),
                        'event_name' : bet.event_name,
                        'currency' : bet.currency,
                        'amount' : bet.bet_amount if not bet.combo_status else combo.combo_amount,
                        'settlement_date' : bet.settlement_date_created.isoformat()+'Z' if bet.settlement_date_created else None,
                    })

            transactions.append(data)

        return Response(transactions, status=status.HTTP_200_OK)

    def _is_status_good_for_transaction_type(
            self,
            transaction_type: str,
            bet_status: str
    ) -> bool:
        if transaction_type not in self.TRANSACTION_STATUS_QUERY_CHOICES:
            return False

        status_list = ['settled', 'cancelled']
        if transaction_type == self.TRANSACTION_STATUS_QUERY_CURRENT:
            return bet_status not in status_list
        if transaction_type == self.TRANSACTION_STATUS_QUERY_HISTORY:
            return bet_status in status_list

        return False

    def _get_transaction_timing_where_query(
            self,
            table_name: str = "event",
            param: Optional[str] = None
    ) -> str:
        if param not in self.TRANSACTION_TIMING_QUERY_CHOICES:
            return ""

        if param == self.TRANSACTION_TIMING_QUERY_TODAY:
            eod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            return """
                AND {table_name}.event_date BETWEEN
                    "{now_dt}" AND "{eod_dt}"
            """.format(
                table_name=table_name,
                now_dt=timezone.now().strftime("%Y-%m-%d %H:%M:%S"),
                eod_dt=eod_dt.strftime("%Y-%m-%d %H:%M:%S")
            )
        if param == self.TRANSACTION_TIMING_QUERY_YESTERDAY:
            yesterday_sod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                - datetime.timedelta(hours=24)
            yesterday_eod_dt = get_sgt_time_today_at_0hrs_in_utc() \
                - datetime.timedelta(seconds=1)

            return """
                AND {table_name}.event_date BETWEEN
                    "{yesterday_sod_dt}" AND "{yesterday_eod_dt}"
            """.format(
                table_name=table_name,
                yesterday_sod_dt=yesterday_sod_dt.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                yesterday_eod_dt=yesterday_eod_dt.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )
        if param == self.TRANSACTION_TIMING_QUERY_REST:
            two_days_before_dt = get_sgt_time_today_at_0hrs_in_utc() \
                - datetime.timedelta(hours=48)
            return """
                AND (
                    {table_name}.event_date <= "{two_days_before_dt}"
                    OR {table_name}.event_date IS NULL
                )
            """.format(
                table_name=table_name,
                two_days_before_dt=two_days_before_dt.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )
        if param == self.TRANSACTION_TIMING_QUERY_INPLAY:
            return 'AND {table_name}.event_date <= "{now_dt}"'.format(
                table_name=table_name,
                now_dt=timezone.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )

        return ""


class GameLaunchV2ViewSet(viewsets.GenericViewSet):
    model = Transaction
    serializer_class = GCTransactionSerializer
    queryset = Transaction.objects.all().order_by('-date_created')

    def list(self, request):
        request_params = request.query_params

        q_serializer = GameLaunchV2QueryParamSerializer(
            data=request.query_params
        )
        q_serializer.is_valid(raise_exception=True)

        token = q_serializer.validated_data.get('token', False)
        partner_member_token = q_serializer.validated_data.get(
            'partner_member_token', False
        )

        channel = request_params.get('channel', 'web')

        if token and partner_member_token:
            try:
                partner = Partner.objects.get(auth_token=token)
                response = {
                    'operator_id' : partner.id,
                    'callback' : str(partner.callback)
                }

                headers = {'Authorization': '9a49ee4977441b035b4f135804d610c62c05b359d9b388fd6ee15afcb81f5e9a'}

                r = requests.post(str(partner.callback), headers=headers, json={'token': partner_member_token})

                if r.status_code == 200:

                    json_data = r.json()

                    if not json_data:
                        return Response({'errors' : 'Partner Token is invalid.'}, status=status.HTTP_401_UNAUTHORIZED)

                    obj, created = PartnerAccount.objects.get_or_create(
                        partner_account=partner,
                        member_code=json_data['loginName'])

                    token = obj.token

                    if created:
                        obj.category = AccountCategory.objects.get(pk=1)
                        obj.registered_ip_address = get_client_ip(request)
                        obj.save()
                        partner_token = PartnerToken.objects.create(**{'partner_account' : obj})
                        token = partner_token.token

                    if not created:
                        partner_token = PartnerToken.objects.create(**{'partner_account' : obj})
                        token = partner_token.token
                        obj.registered_ip_address = get_client_ip(request)
                        obj.save()

                    data = {
                        'token' : token,
                        'ip_address' : obj.registered_ip_address
                    }

                    return Response(data, status=status.HTTP_200_OK)
                elif r.status_code == 500:
                    return Response({'errors' : 'Problem with the operators callback.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                return Response({'errors' : 'Token is invalid.'}, status=status.HTTP_401_UNAUTHORIZED)
            except ObjectDoesNotExist:
                response = {'errors' : 'Token is invalid.'}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)
        else:
            response = {'errors' : 'token and partner_member_token parameter is required.'}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

class GameLaunchViewSet(viewsets.GenericViewSet):
    model = Transaction
    serializer_class = GCTransactionSerializer
    queryset = Transaction.objects.all().order_by('-date_created')

    def list(self, request):
        request_params = request.query_params
        auth = request_params.get('auth', False)
        token = request_params.get('token', False)

        if token:
            try:
                partner = Partner.objects.get(auth_token=token)
                response = {
                    'operator_id' : partner.id,
                    'callback' : str(partner.callback)
                }
                return Response(response, status=status.HTTP_200_OK)
            except ObjectDoesNotExist:
                response = {'errors' : 'Token is invalid.'}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)
        else:
            response = {'errors' : 'Token parameters is required.'}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

class BetAmountViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    model = Odds
    # serializer_class = BetAmountSerializer
    authentication_classes = (PartnerAuthentication, )
    queryset = Odds.objects.all()

    def retrieve(self, request, pk):
        multiplier = request.user.category.multiplier
        selection = request.query_params.get('selection')

        res = {}

        if not selection:
            response = {'errors' : {'message': 'Please provide a selection.'}}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)
        else:

            odds = Odds.objects.get(pk=pk)

            if isinstance(odds.odds, dict):
                selection_list = [*odds.odds]

                if selection not in selection_list:
                    response = {'errors' : {'message': 'Invalid selection. Selections available: {}'.format(selection_list)}}
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)

            res = {'allowed_bet_amount' : floor(odds.allowed_bet_amount(pk, selection, multiplier))}

        return Response(res, status=status.HTTP_200_OK)

class GCFavouriteViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    model = PartnerAccountFavourite
    serializer_class = PartnerFavouriteSerializer
    authentication_classes = (PartnerAuthentication, )
    queryset = PartnerAccountFavourite.objects.all()

    def list(self, request):

        partner_favourite = request.user.member_favourite.all()
        partner_favourite = partner_favourite.exclude(
            odds_id__settlement_status='settled'
        )
        odds_ids_queryset = partner_favourite.values_list('odds_id', flat=True)
        odds_ids = ','.join(map(str, odds_ids_queryset))

        print(odds_ids)

        queryset = Event.objects.filter(
            status=True,
            odds_event__id__in=odds_ids_queryset
        ).order_by('event_date').distinct()

        event_id = request.query_params.get('event_id')
        game_id = request.query_params.get('game_id')
        market_name = request.query_params.get('market_name')
        market_option = request.query_params.get('market_option')
        map_option = request.query_params.get('map_option')
        round_option = request.query_params.get('round_option')

        if game_id:
            queryset = queryset.filter(competition__game_type__id=game_id)

        if event_id:
            queryset = queryset.filter(pk=event_id)

        mt_option = ''
        odds_id = ''

        if market_option:
            if market_option.lower() == 'match':
                mt_option = "and market_option='match'"
            elif market_option.lower() == 'map':
                mt_option = "and market_option='map' and game_market_name like '%{}%'".format(map_option.upper())
            elif market_option.lower() == 'round':
                mt_option = "and market_option='round' and game_market_name like '%{}%'".format(round_option.upper())

        if market_name:
            mt_option = " and market_type_name like '{}'".format(market_name.upper())

        odds_id = 'AND competition_odds.id IN ({})'.format(odds_ids)

        events = []
        ids = ','.join(map(str, queryset.values_list('id', flat=True)))

        gs = general_settings()

        if ids:
            event = connection.cursor()
            odds = connection.cursor()

            sql = """SELECT ev.id,
                            ev.live_stream,
                            ev.name,
                            ev.in_play,
                            ev.event_date,
                            ev.event_closed_date,
                            ev.scoreline,
                            ev.max_bet,
                            gt.name AS game_type_name,
                            gt.id AS game_type_id,
                            cp.id AS competition_id,
                            cp.name as competition_name,
                            cp.short_name AS competition_short_name,
                            cr.settlement_status as settlement_status,
                            competition_logo,
                            game_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.home_participant_id) AS participant_home_logo,
                     (SELECT participant_logo FROM participant WHERE id=ev.away_participant_id) AS participant_away_logo,
                     (SELECT name FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT name FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT short_name FROM participant WHERE id=ev.home_participant_id) AS participant_home_short_name,
                     (SELECT short_name FROM participant WHERE id=ev.away_participant_id) AS participant_away_short_name,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id AND competition_odds.status IN ('open', 'pause')) AS num_markets
                     FROM event AS ev
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     LEFT JOIN competition_resultprocessing as cr ON cr.event_id = ev.id
                     WHERE ev.id IN ({}) AND (cr.settlement_status = 'Opened' OR cr.settlement_status IS NULL)
                     ORDER BY ev.event_date ASC""".format(ids)

            event.execute(sql)
            event_desc = event.description

            odds_sql = """
                        SELECT event_id,
                            JSON_OBJECT(
                                'event_id', event_id,
                                'odds_id',competition_odds.id,
                                'odds',odds,
                                'market_option', market_option,
                                'game_market_name', game_market_name,
                                'market_type_name', market_type_name,
                                'lock_bets', lock_bets,
                                'handicap',handicap,
                                'status',competition_odds.status,
                                'order_number',order_number,
                                'bet_type', competition_odds.bet_type_id,
                                'bet_type_name', bet_type.name ,
                                'bet_short_name' , bet_type.short_name ,
                                'max_bet_weightage', bet_type.max_bet_weightage,
                                'selection_won', competition_odds.bet_selection_won) as odds_json
                        FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                        WHERE event_id in ({event_ids})
                            {mt_option} {odds_id} {game_type_id}
            """.format(
                event_ids=ids,
                mt_option=mt_option,
                odds_id=odds_id,
                game_type_id=self._get_game_type_id_filter(
                    'competition_odds',
                    request.query_params.get('game_type_id')
                )
            )

            odds.execute(odds_sql)
            odds_desc = odds.description
            odds_map = {}

            for rw in odds.fetchall():
                odds_raw = dict(zip([col[0] for col in odds_desc], rw))
                odds_event_id = odds_raw.get('event_id')

                if odds_event_id not in odds_map:
                    odds_map[odds_event_id] = []
                odds_map[odds_event_id].append(json.loads(odds_raw.get('odds_json')))

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                event_id = raw.get('id')
                settlement_status = raw.get('settlement_status')
                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))
                markets = []

                if event_id in odds_map:
                    odds_markets = odds_map[event_id] if odds_map[event_id] else []

                    for om in odds_markets:
                        om['selection_won'] = om['selection_won'] if settlement_status == 'Processed' else None
                        om['max_bet_amount'] = (
                            raw.get('max_bet') * om.pop('max_bet_weightage')
                        )
                        selection = [sel_key for sel_key in om['odds']]
                        selection = sorted(
                            selection,
                            reverse=('over' not in selection)
                        )
                        om['selection'] = selection
                        markets.append(om)

                data  = {
                    'game_logo' :  settings.S3_URL + raw.get('game_logo') if raw.get('game_logo') else None,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name' : raw.get('competition_name'),
                    'competition_logo' : settings.S3_URL + raw.get('competition_logo') if raw.get('competition_logo') else None,
                    'competition_short_name' : raw.get('competition_short_name'),
                    'live_stream' : raw.get('live_stream'),
                    'event_id' : raw.get('id'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z',
                    'in_play' : True if raw.get('in_play') == 1 else False,
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'participant_home_name': (
                        raw.get('participant_home_short_name')
                        if raw.get('participant_home_short_name')
                        else raw.get('participant_home')
                    ),
                    'participant_home_logo' : participant_home_logo,
                    'participant_away_name': (
                        raw.get('participant_away_short_name')
                        if raw.get('participant_away_short_name')
                        else raw.get('participant_away')
                    ),
                    'participant_away_logo' : participant_away_logo,
                    'num_markets' : raw.get('num_markets'),
                    'winner_scoreline' : raw.get('scoreline'),
                    'markets' : markets
                }

                if market_name:
                    if markets:
                        events.append(data)
                else:
                    if len(markets) > 0 or odds_ids:
                        events.append(data)

        return Response(sorted(events, key=lambda k: k['event_date']), status=status.HTTP_200_OK)

    def create(self, request):
        response = {}

        partner = request.user

        request.data['member'] = partner.id
        request.data['member_code'] = partner.member_code
        request.data['partner_id'] = partner.partner_account.id

        serializer = PartnerFavouriteSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

    def _get_game_type_id_filter(
            self,
            table_name: str = 'competition_odds',
            game_type_id: Optional[str] = None
    ) -> str:
        if not game_type_id:
            return ""

        return "AND {table_name}.game_type_id={game_type_id}".format(
            table_name=table_name,
            game_type_id=game_type_id
        )
