import datetime
import json
import logging
import re
import requests
from math import floor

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
from rest_framework.views import APIView

from cass.models import *
from collections import OrderedDict
from competition.models import Event, Odds
from gcapi.serializers import FeautedEventSerializer

class ScorelineAnalysisViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, ]

    def get_queryset(self):
        return Event.objects.filter(
                    status=True,
                    event_date__gte='2018-10-21 00:00:00'
                ).exclude(
                    resultprocessing_event__settlement_status='Processed'
                ).order_by(
                    'event_date'
                ).distinct().values_list('id',flat=True)

    def list(self, request):
        events = []
        queryset = self.get_queryset()
        timezone_now = timezone.now()
        selection_a = 'selection_a'
        selection_b = 'selection_b'
        h = ['home', 'odd', 'over', 'yes']
        a = ['away', 'even', 'under', 'no']
        d = ['draw']

        scoreline_focus_from = request.query_params.get('scoreline_focus_from', 0)
        scoreline_focus_to = request.query_params.get('scoreline_focus_to', 0)
        ou_focus_from = request.query_params.get('ou_focus_from', 0)
        ou_focus_to = request.query_params.get('ou_focus_to', 0)
        inplay = request.query_params.get('inplay')
        game_type_id = request.query_params.get('game_type_id')
        competition_id = request.query_params.get('competition_id')
        event_id = request.query_params.get('event_id') 
        steps = 1 if int(scoreline_focus_from) < 0 else -1
        start_date = datetime.datetime.strptime('{:%Y-%m-%d} 00:00:00'.format(timezone_now), '%Y-%m-%d %H:%M:%S')
        end_date = datetime.datetime.strptime('{:%Y-%m-%d} 23:59:59'.format(timezone_now), '%Y-%m-%d %H:%M:%S')

        if inplay == 'false':
            queryset = queryset.filter(event_date__gte=timezone_now)
        elif inplay == 'true':
            queryset = queryset.filter(event_date__lte=timezone_now)

        if game_type_id:
            queryset = queryset.filter(competition__game_type__id=game_type_id)

        if competition_id:
            queryset = queryset.filter(competition__id=competition_id)

        if event_id:
            queryset = queryset.filter(id=event_id)
            bets = BetPlacement.objects.filter(event_id=event_id, combo_status=False).allow_filtering()
        else:
            bets = BetPlacement.objects.filter(
                        combo_status=False,
                        date_created__gte=start_date,
                        date_created__lte=end_date
                    )

        scoreline_from_to = list(range(int(scoreline_focus_from), int(scoreline_focus_to), steps))
        ou_focus_from_to = list(range(int(ou_focus_from), int(ou_focus_to), 1))
        
        if scoreline_from_to:
            scoreline_from_to.append(int(scoreline_focus_to))

        if ou_focus_from_to:
            ou_focus_from_to.append(int(ou_focus_to))

        ids = ','.join(map(str, queryset))
        event_ids = list(queryset.values_list('id', flat=True))

        if ids:
            event_data = {}
            odds_data = {}

            with connection.cursor() as cursor:
                sql = """SELECT
                            event_id as event_id,
                            ev.name,
                            ev.event_date as event_date,
                            scoreline,
                            market_option,
                            CONCAT('[',GROUP_CONCAT(DISTINCT CONCAT('',
                                JSON_OBJECT(
                                    'bet_type_name', bt.short_name,
                                    'market_option', market_option,
                                    'selection', bet_type_selection
                                    ),
                            '') ORDER BY bet_type_name DESC), ']') as odds_data
                            FROM competition_odds co
                            LEFT JOIN event ev ON ev.id = co.event_id
                            LEFT JOIN bet_type bt ON co.bet_type_id = bt.id
                            WHERE event_id IN ({}) and bet_type_name != '1x2'
                            AND bet_type_selection IS NOT NULL AND market_option IN ('match','map')
                            GROUP BY event_id, ev.name, scoreline, market_option
                            ORDER BY event_date ASC
                            """.format(ids)
                cursor.execute(sql)
                desc = cursor.description
                data = cursor.fetchall()

            event_bets = {}
            total = 'total_ticket_amount'

            for bt in bets.limit(None):
                bet_selection_type = bt.bet_selection_type
                bet_result_type = bt.bet_result_type
                handicap = math.floor(bt.handicap) if bt.handicap else None
                event_id = bt.event_id
                winnings = round(bt.winnings,2)
                bet_amount = bt.bet_amount
                win_loss = round((winnings - bet_amount),2)
                market_option = bt.market_option

                if market_option:

                    if bt.event_id not in event_bets:
                        event_bets[event_id] = {
                            'map' : {
                                'win_group': {},
                                'ou_group' : {},
                                'sp' : {
                                    selection_a : 0,
                                    selection_b : 0
                                }
                            },
                            'match' : {
                                'win_group': {},
                                'ou_group' : {},
                                'sp' : {
                                    selection_a : 0,
                                    selection_b : 0
                                }
                            }
                        }

                        if total not in event_bets[event_id]:
                            event_bets[bt.event_id].update({
                                'total_ticket_amount' : 0
                        })

                    if bet_result_type == 'P':
                        if bet_selection_type in h:
                            event_bets[event_id][market_option]['sp'][selection_a] += (bt.winnings-bt.bet_amount)
                            event_bets[event_id][market_option]['sp'][selection_b] += (-bt.bet_amount)
                        elif bet_selection_type in a:
                            event_bets[event_id][market_option]['sp'][selection_b] += (bt.winnings-bt.bet_amount)
                            event_bets[event_id][market_option]['sp'][selection_a] += (-bt.bet_amount)
                    elif handicap and bet_selection_type in ['over', 'under']:
                        for ou in ou_focus_from_to:
                            if ou not in event_bets[event_id][market_option]['ou_group']:
                                event_bets[event_id][market_option]['ou_group'][ou] = {
                                    'winloss': 0
                                }

                                if bet_selection_type == 'over':
                                    winloss = (round(bt.winnings,2) - bt.bet_amount) if ou > handicap else (-bt.bet_amount)
                                if bet_selection_type == 'under':
                                    winloss = (round(bt.winnings,2) - bt.bet_amount) if ou < handicap else (-bt.bet_amount)

                                event_bets[event_id][market_option]['ou_group'][ou]['winloss'] = event_bets[event_id][market_option]['ou_group'][ou]['winloss'] + winloss
                    else:
                        handicap_value = bt.handicap
                        for sc in scoreline_from_to:
                            home = sc if sc >= 0 else 0
                            away = 0 if sc >= 0 else abs(sc)
                            winner = None
                            if sc not in event_bets[event_id][market_option]['win_group']:
                                event_bets[event_id][market_option]['win_group'][sc] = []

                            if bet_selection_type in ['odd','event']:
                                if (home+away) % 2 == 0:
                                    winner = 'even'
                                else:
                                    winner = 'odd'
                            elif bet_selection_type in ['home', 'away']:
                                if handicap_value and sc != 0:
                                    if handicap_value < 0:
                                        home = home + (handicap_value)
                                    elif handicap_value > 0:
                                        home = home + (-handicap_value)

                                if home > away:
                                    winner = 'home'
                                elif home < away:
                                    winner = 'away'
                                else:
                                    winner = 'draw'

                            if winner == bet_selection_type and winner != 'draw':
                                event_bets[event_id][market_option]['win_group'][sc].append(win_loss)
                            elif winner =='draw':
                                event_bets[event_id][market_option]['win_group'][sc].append(bet_amount)
                            else:
                                event_bets[event_id][market_option]['win_group'][sc].append(-bet_amount)

                if bt.event_id in event_bets:
                    event_bets[bt.event_id][total] = event_bets[bt.event_id][total] + bt.bet_amount

            merged_odds = []

            for row in data:
                raw = dict(zip([col[0] for col in desc], row))
                event_id = raw.get('event_id')
                odds = json.loads(raw.get('odds_data'))
                merged_odds = merged_odds + odds

                if event_id not in event_data:
                    event_data[event_id] = {}
                event_data[event_id].update({
                    'event_id' : raw.get('event_id'),
                    'name' : raw.get('name'),
                    'scoreline' : raw.get('scoreline'),
                    'event_date' : raw.get('event_date')
                })

                if event_id not in odds_data:
                    odds_data[event_id] = []
                odds_data[event_id] = odds_data[event_id] + odds

            for ev in event_data:
                event_id = ev
                focus = {}
                analysis = []

                bet_types = odds_data[ev]

                for rw in bet_types:
                    bet_type_name = rw['bet_type_name'].upper()
                    market_option = rw['market_option']

                    if market_option not in focus:
                        focus[market_option] = {}

                    if bet_type_name in ['WIN','AH','OE']:
                        if 'win' not in focus[market_option]:
                            focus[market_option]['win'] = []
                        focus[market_option]['win'].append({
                            'name' : bet_type_name,
                            'market_option' : market_option
                        })

                    elif bet_type_name in ['OU']:
                        if 'ou' not in focus[market_option]:
                            focus[market_option]['ou'] = []
                        focus[market_option]['ou'].append({
                            'name' : bet_type_name,
                            'market_option' : market_option
                        })
                    elif 'SP' in bet_type_name:

                        if 'sp' not in focus[market_option] and rw['selection']:
                            focus[market_option]['sp'] = []

                        if rw['selection']:
                            focus[market_option]['sp'].append({
                                'name' : 'SP',
                                selection_a : rw['selection'][0].upper(),
                                selection_b : rw['selection'][1].upper()
                            })

                for fc in focus:
                    for markets in focus[fc]:
                        market_focus = focus[fc][markets]
                        market_option = fc.lower()
                        win_analysis = []

                        if markets == 'win' and scoreline_from_to:
                            for win in scoreline_from_to:
                                wloss = 0
                                win_data = {
                                    'focus' : str(win)
                                }

                                if event_id in event_bets:
                                    focus_win = True if win in event_bets[event_id][fc]['win_group'] else False
                                    wloss = sum(event_bets[event_id][fc]['win_group'][win]) if focus_win else 0
                                win_data.update({
                                        'win_loss' : wloss
                                    })
                                win_analysis.append(win_data)

                            analysis.append({
                                'market_option' : market_option,
                                'market_type' : '/'.join(map(str, [n['name'] for n in market_focus])),
                                'analysis' : win_analysis
                            })

                        elif markets == 'ou' and ou_focus_from_to:
                            ou_analysis = []
                            for ou in ou_focus_from_to:
                                ou_win_loss = 0
                                ou_data = {
                                    'focus' : ou
                                }

                                if event_id in event_bets and event_bets[event_id][fc]['ou_group']:
                                    ou_win_loss = event_bets[event_id][fc]['ou_group'][ou]
                                ou_data.update({
                                    'win_loss' : ou_win_loss['winloss'] if isinstance(ou_win_loss,dict) else ou_win_loss
                                })
                                ou_analysis.append(ou_data)

                            analysis.append({
                                'market_option' : fc,
                                'market_type' : markets.upper(),
                                'analysis' : ou_analysis
                            })
                        elif markets == 'sp':
                            proposition = {
                                selection_a : [sp[selection_a] for sp in market_focus],
                                selection_b :[sp[selection_b] for sp in market_focus]
                            }

                            sp_analyis = []
                            for sp in proposition:
                                sp_win_loss = 0
                                data = {
                                    'focus' : '/'.join(map(str, reversed(proposition[sp]))),
                                }

                                if event_id in event_bets:
                                    sp_win_loss = event_bets[event_id][fc]['sp'][selection_a] if sp == selection_a else event_bets[event_id][fc]['sp'][selection_b]

                                data.update({
                                    'win_loss' : sp_win_loss
                                })

                                sp_analyis.append(data)

                            analysis.append({
                                'market_option' : fc,
                                'market_type' : markets.upper(),
                                'analysis' : reversed(sorted(sp_analyis, key=lambda k: k['focus']))
                            })

                event_data[ev].update({
                    'total_ticket_amount' : event_bets[event_id][total] if event_id in event_bets else 0,
                    'focus' : analysis
                })

                events.append(event_data[ev])

        return Response(sorted(events, key=lambda k: k['event_date']), status=status.HTTP_200_OK)

