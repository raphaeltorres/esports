import django_filters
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
from market.filters import MarketTypeFilter, MarketProfileSettingFilter, MarketStraightFilter
from market.models import *
from competition.models import *
from ..serializer import *
from ..serializer_live import *
from ..serializer_keep import *
from datetime import datetime, timedelta
from django.db import connection
from esports.utils import *
from cass.models import BetPlacement, BetsTotalNumber

class MarketOddsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all event odds market
    """
    model = Odds
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketOddsSerializer
    queryset = Odds.objects.all().order_by('id')

class EventOddsViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = EventOddsSerializer
    queryset = Event.objects.all().order_by('id')
    filter_class = MarketStraightFilter

class MarketTypeViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a new bet type.
    """
    model = MarketType
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketTypeSerializer
    filter_class = MarketTypeFilter
    filter_fields = ('game_type_id', 'status')
    queryset = MarketType.objects.all().order_by('id')

    def retrieve(self, request, pk=None):
        response = {}
        
        try:
            market = MarketType.objects.get(pk=pk)
            serializer = MarketTypeSerializer(market)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except MarketType.DoesNotExist:
            raise Http404

class MarketProfileSettingViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a new bet type.
    """
    model = MarketProfileSetting
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketProfileSerializer
    filter_class = MarketProfileSettingFilter
    filter_fields = ('game_type_id')
    queryset = MarketProfileSetting.objects.all().order_by('id')

class MarketStraightViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    # queryset = Event.objects.filter(status=True).exclude(resultprocessing_event__settlement_status='Processed').order_by('competition__name','event_date').distinct()
    queryset = Event.objects.filter(status=True).order_by('competition__name','event_date').distinct()
    filter_class = MarketStraightFilter

    def datevalidation(self, start_date, end_date):
        if not start_date and not end_date:
            raise ParseError('Date range is missing.')

        if not start_date:
            raise ParseError('Date from is missing.')

        if not end_date:
            raise ParseError('Date to is missing.')

        if end_date < start_date:
            raise ParseError('Invalid date range.')
            
    # def retrieve(self, request, pk=None):
    #     try:
    #         event = Event.objects.get(pk=pk)
    #         result_process = event.resultprocessing_event.all().first()
    #         if result_process and result_process.settlement_status == 'Processed':
    #             raise Http404
    #         serializer = MarketStraightDetailSerializer(event)
    #         return Response(serializer.data,status=status.HTTP_200_OK)
    #     except ObjectDoesNotExist:
    #         raise Http404
    
    def retrieve(self, request, pk):
        # self.queryset = Event.objects.filter(pk=pk,status=True).exclude(resultprocessing_event__settlement_status='Processed').order_by('competition__name','event_date').distinct()
        self.queryset = Event.objects.filter(pk=pk,status=True).order_by('competition__name','event_date').distinct()
        if self.queryset.count() == 0:
            raise Http404
        event =  self.list(request, True)
        return Response(next(iter(event)), status=status.HTTP_200_OK) 

    def list(self, request, callback=False):
        competition_id = request.query_params.get('competition_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        start_date = request.query_params.get('event_date_from', False)
        end_date = request.query_params.get('event_date_to', False)

        queryset = self.queryset
        if start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            # events = [row.id for row in queryset if start_date.strftime('%Y%m%d%H%M%S') <= row.event_ph_date.strftime('%Y%m%d%H%M%S') <= end_date.strftime('%Y%m%d%H%M%S')]
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if competition_id:
            queryset = queryset.filter(competition=competition_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type=game_type_id)

        ids = ','.join(map(str, queryset.values_list('id',flat=True)))
        market_straight = []

        if ids:
            event = connection.cursor()
            odd = connection.cursor()

            sql = """SELECT *,
                        ev.id,
                        ev.max_bet,
                        ev.live_stream as ev_live,
                        ev.in_play,
                        ev.name as event_name,
                        cp.id as competition_id,
                        cp.name as competition_name,
                        cp.competition_logo,
                        gt.id as game_type_id,
                        gt.game_logo as game_logo,
                        gt.name AS game_type_name,
                     (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id) AS num_markets
                     FROM event AS ev 
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     WHERE ev.id IN ({})
                     ORDER BY cp.name, ev.event_date ASC""" .format(ids)
      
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
                                'market_type_short_name' , market_type_short_name,
                                'lock_bets', lock_bets,
                                'handicap',competition_odds.handicap,
                                'handicap_from', competition_odds.handicap_from,
                                'handicap_to', competition_odds.handicap_to,
                                'base_spread', competition_odds.base_spread,
                                'status',competition_odds.status,
                                'order_number',order_number,
                                'interval', competition_odds.interval,
                                'bet_type', competition_odds.bet_type_id,
                                'bet_type_name', bet_type.name ,
                                'bet_short_name' , bet_type.short_name ,
                                'total_bets_home', total_bets_home,
                                'total_bets_away', total_bets_away,
                                'total_bets_draw', total_bets_draw ) as odds_json 
                            FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                            WHERE event_id in ({})
                            ORDER BY event_id ASC""".format(ids)
            
            odd.execute(odds_sql)
            odd_desc = odd.description

            odds_data = []

            for rw in odd.fetchall():
                h = ['home', 'odd', 'over', 'yes']
                a = ['away', 'even', 'under', 'no']
                d = ['draw']
                
                odds_raw = dict(zip([col[0] for col in odd_desc], rw))
                odd_js = json.loads(odds_raw.get('odds_json'))

                handicap = False
                if odd_js['interval'] !='NA' and (odd_js['handicap_from'] != 0 and odd_js['handicap_to'] != 0):
                    handicap_from = odd_js['handicap_from']
                    handicap_to = odd_js['handicap_to']
                try:
                    hf = float(handicap_from)
                    ht = float(handicap_to)
                    interval = float(odd_js['interval'])

                    handcap = list(frange(hf, ht, interval))
                    if handcap[-1] < ht:
                        handcap.append(ht)
                    handicap = [x for x in handcap]
                except:
                    pass

                selection_odds = odd_js['odds']
                selection = [v for k,v in enumerate(selection_odds)]

                event_odds = {
                    'event_id' : odds_raw.get('event_id'),
                    'odds_id' : odd_js['odds_id'],
                    'market_option' : odd_js['market_option'],
                    'game_market_name' : odd_js['game_market_name'] if odd_js['game_market_name'] else odd_js['market_type_name'],
                    'market_name' : odd_js['market_type_name'],
                    'lock_bets': odd_js['lock_bets'],
                    'handicap' : False if not handicap else handicap,
                    'status' : odd_js['status'],
                    'market_type_name' : odd_js['market_type_name'],
                    'market_type_short_name' : odd_js['market_type_short_name'],
                    'handicap_from' : odd_js['handicap_from'],
                    'handicap_to' : odd_js['handicap_to'],
                    'handicap_value' : odd_js['handicap'],
                    'interval' : odd_js['interval'],
                    'base_spread' : odd_js['base_spread'],
                    'selection' : reversed(sorted(selection)) if 'ou' not in odd_js['bet_short_name'].lower() else sorted(selection)
                }

                for selection_type_name in selection:
                    #bets = BetPlacement.filter(odds_id=odd_js['odds_id'], status="confirmed").allow_filtering()
                    bets = BetsTotalNumber.objects.filter(odds_id=odd_js['odds_id'])

                    try:
                        if selection_type_name in selection_odds:
                            total_bets = 0
                            numbers_bets = 0 

                            total_bet_number = bets.filter(bet_selection_type=selection_type_name).allow_filtering()
                            tbn = total_bet_number.first()

                            if tbn:
                                total_bets = tbn.total_bets
                                numbers_bets = tbn.numbers_bets
                            
                            event_odds.update({
                            selection_type_name : "%.2f" % round(selection_odds[selection_type_name], 2),
                                'total_bets_{}'.format(selection_type_name):millify(total_bets),
                                'number_bets_{}'.format(selection_type_name): numbers_bets
                            })
                    except:
                        total_bets_draw = bets.filter(bet_selection_type="draw").allow_filtering()
                        obj = total_bets_draw.first()

                        total_bet_draw = 0
                        num_market_draw = 0 
                        
                        if obj:
                            total_bet_draw = obj.total_bets
                            numbers_bets_draw = obj.numbers_bets

                        event_odds.update({
                        'total_bets_draw' : millify(total_bet_draw),
                        'total_bets_draw' : numbers_bets_draw
                    })

                    if selection_type_name == 'home':
                        event_odds.update({
                            'total_bets_draw': 0,
                            'number_bets_draw': 0
                    })

                odds_data.append(event_odds)

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                event_odds = [rw for rw in odds_data if rw.get('event_id') == raw.get('id')]

                event_data = {
                        'event_id' : raw['id'],
                        'event_name' : raw['event_name'],
                        'event_date' : raw['event_date'].isoformat() + 'Z',
                        'in_play' : False if raw['in_play'] == 0 else True,
                        'scoreline' : raw['scoreline'],
                        'competition_id' : raw['competition_id'],
                        'competition' : raw['competition_name'],
                        'game_type_id' : raw['game_type_id'],
                        'game_type_name' : raw['game_type_name'],
                        'market_profile' : None,
                        'market_profile_id' : None,
                        'participant_home' : raw['participant_home'],
                        'participant_away' : raw['participant_away'],
                        'live_stream' : raw['ev_live'],
                        'num_markets' : raw['num_markets'],
                        'event_max_bet' : raw['max_bet'],
                        'odds' : event_odds
                }

                market_straight.append(event_data)

        if callback:
            return market_straight
        # serializer = MarketStraightSerializer(queryset, many=True)
        return Response(market_straight, status=status.HTTP_200_OK)

class MarketStraightV2ViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    queryset = Event.objects.filter(status=True).exclude(resultprocessing_event__settlement_status='Processed').order_by('competition__name','event_date').distinct()
    filter_class = MarketStraightFilter

    def datevalidation(self, start_date, end_date):
        if not start_date and not end_date:
            raise ParseError('Date range is missing.')

        if not start_date:
            raise ParseError('Date from is missing.')

        if not end_date:
            raise ParseError('Date to is missing.')

        if end_date < start_date:
            raise ParseError('Invalid date range.')

    def retrieve(self, request, pk=None):
        try:
            event = Event.objects.get(pk=pk)
            result_process = event.resultprocessing_event.all().first()
            if result_process and result_process.settlement_status == 'Processed':
                raise Http404
            serializer = MarketStraightDetailSerializer(event)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            raise Http404
    
    def list(self, request):
        competition_id = request.query_params.get('competition_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        start_date = request.query_params.get('event_date_from', False)
        end_date = request.query_params.get('event_date_to', False)

        queryset = self.queryset
        if start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if competition_id:
            queryset = queryset.filter(competition=competition_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type=game_type_id)

        serializer = MarketStraightSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    # def retrieve(self, request, pk):
    #     self.queryset = Event.objects.filter(pk=pk,status=True).exclude(resultprocessing_event__settlement_status='Processed').order_by('competition__name','event_date').distinct()
    #     if self.queryset.count() == 0:
    #         raise Http404
    #     event =  self.list(request, True)
    #     return Response(next(iter(event)), status=status.HTTP_200_OK) 

    # def list(self, request, callback=False):
    #     competition_id = request.query_params.get('competition_id', False)
    #     game_type_id = request.query_params.get('game_type_id', False)
    #     start_date = request.query_params.get('event_date_from', False)
    #     end_date = request.query_params.get('event_date_to', False)

    #     queryset = self.queryset
    #     if start_date and end_date:
    #         self.datevalidation(start_date, end_date)

    #         start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
    #         end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
    #         # events = [row.id for row in queryset if start_date.strftime('%Y%m%d%H%M%S') <= row.event_ph_date.strftime('%Y%m%d%H%M%S') <= end_date.strftime('%Y%m%d%H%M%S')]
    #         queryset = queryset.filter(event_date__range=[start_date, end_date])

    #     if competition_id:
    #         queryset = queryset.filter(competition=competition_id)

    #     if game_type_id:
    #         queryset = queryset.filter(competition__game_type=game_type_id)

    #     ids = ','.join(map(str, queryset.values_list('id',flat=True)))
    #     market_straight = []

    #     if ids:
    #         event = connection.cursor()
    #         odd = connection.cursor()

    #         sql = """SELECT *,
    #                     ev.id,
    #                     ev.live_stream as ev_live,
    #                     ev.in_play,
    #                     ev.name as event_name,
    #                     cp.id as competition_id,
    #                     cp.name as competition_name,
    #                     cp.competition_logo,
    #                     gt.id as game_type_id,
    #                     gt.game_logo as game_logo,
    #                     gt.name AS game_type_name,
    #                  (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
    #                  (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
    #                  (SELECT count(id) FROM competition_odds WHERE event_id=ev.id) AS num_markets
    #                  FROM event AS ev 
    #                  LEFT JOIN competition as cp ON cp.id = ev.competition_id
    #                  LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
    #                  WHERE ev.id IN ({})
    #                  ORDER BY cp.name, ev.event_date ASC""" .format(ids)
      
    #         event.execute(sql)
    #         event_desc = event.description

    #         odds_sql = """SELECT event_id,
    #                         JSON_OBJECT(
    #                             'event_id', event_id,
    #                             'odds_id',competition_odds.id,
    #                             'odds',odds,
    #                             'market_option', market_option,
    #                             'game_market_name', game_market_name,
    #                             'market_type_name', market_type_name,
    #                             'market_type_short_name' , market_type_short_name,
    #                             'lock_bets', lock_bets,
    #                             'handicap',competition_odds.handicap,
    #                             'handicap_from', competition_odds.handicap_from,
    #                             'handicap_to', competition_odds.handicap_to,
    #                             'base_spread', competition_odds.base_spread,
    #                             'status',competition_odds.status,
    #                             'order_number',order_number,
    #                             'interval', competition_odds.interval,
    #                             'bet_type', competition_odds.bet_type_id,
    #                             'bet_type_name', bet_type.name ,
    #                             'bet_short_name' , bet_type.short_name ,
    #                             'total_bets_home', total_bets_home,
    #                             'total_bets_away', total_bets_away,
    #                             'total_bets_draw', total_bets_draw ) as odds_json 
    #                         FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
    #                         WHERE event_id in ({})
    #                         ORDER BY event_id ASC""".format(ids)
            
    #         odd.execute(odds_sql)
    #         odd_desc = odd.description

    #         odds_data = []

    #         for rw in odd.fetchall():
    #             h = ['home', 'odd', 'over', 'yes']
    #             a = ['away', 'even', 'under', 'no']
    #             d = ['draw']
                
    #             odds_raw = dict(zip([col[0] for col in odd_desc], rw))
    #             odd_js = json.loads(odds_raw.get('odds_json'))

    #             handicap = False
    #             if odd_js['interval'] !='NA' and (odd_js['handicap_from'] != 0 and odd_js['handicap_to'] != 0):
    #                 handicap_from = odd_js['handicap_from']
    #                 handicap_to = odd_js['handicap_to']
    #             try:
    #                 hf = float(handicap_from)
    #                 ht = float(handicap_to)
    #                 interval = float(odd_js['interval'])

    #                 handcap = list(frange(hf, ht, interval))
    #                 if handcap[-1] < ht:
    #                     handcap.append(ht)
    #                 handicap = [x for x in handcap if not x.is_integer()]
    #             except:
    #                 pass

    #             selection_odds = odd_js['odds']
    #             selection = [v for k,v in enumerate(selection_odds)]

    #             event_odds = {
    #                 'event_id' : odds_raw.get('event_id'),
    #                 'odds_id' : odd_js['odds_id'],
    #                 'market_option' : odd_js['market_option'],
    #                 'game_market_name' : odd_js['game_market_name'] if odd_js['game_market_name'] else odd_js['market_type_name'],
    #                 'market_name' : odd_js['market_type_name'],
    #                 'lock_bets': odd_js['lock_bets'],
    #                 'handicap' : False if not handicap else handicap,
    #                 'status' : odd_js['status'],
    #                 'market_type_name' : odd_js['market_type_name'],
    #                 'market_type_short_name' : odd_js['market_type_short_name'],
    #                 'handicap_from' : odd_js['handicap_from'],
    #                 'handicap_to' : odd_js['handicap_to'],
    #                 'handicap_value' : odd_js['handicap'],
    #                 'interval' : odd_js['interval'],
    #                 'base_spread' : odd_js['base_spread'],
    #                 'selection' : reversed(sorted(selection)) if odd_js['bet_short_name'].lower() != 'ou' else sorted(selection)
    #             }

    #             for selection_type_name in selection:
    #                 #bets = BetPlacement.filter(odds_id=odd_js['odds_id'], status="confirmed").allow_filtering()
    #                 bets = BetsTotalNumber.objects.filter(odds_id=odd_js['odds_id'])

    #                 try:
    #                     if selection_type_name in selection_odds:
    #                         total_bets = 0
    #                         num_markets = 0 

    #                         total_bet_number = bets.filter(bet_selection_type=selection_type_name).allow_filtering()
    #                         tbn = total_bet_number.first()

    #                         if tbn:
    #                             total_bets = tbn.total_bets
    #                             num_markets = tbn.num_markets
                            
    #                         event_odds.update({
    #                         selection_type_name : "%.2f" % round(selection_odds[selection_type_name], 2),
    #                         'total_bets_{}'.format(selection_type_name):millify(total_bets),
    #                         'number_bets_{}'.format(selection_type_name): num_markets
    #                         })
    #                 except:
    #                     total_bets_draw = bets.filter(bet_selection_type="draw").allow_filtering()
    #                     obj = total_bets_draw.first()

    #                     total_bet_draw = 0
    #                     num_market_draw = 0 
                        
    #                     if obj:
    #                         total_bet_draw = obj.total_bets
    #                         num_market_draw = obj.num_markets

    #                     event_odds.update({
    #                     'total_bets_draw' : millify(total_bet_draw),
    #                     'total_bets_draw' : num_market_draw
    #                 })

    #                 if selection_type_name == 'home':
    #                     event_odds.update({
    #                         'total_bets_draw': 0,
    #                         'number_bets_draw': 0
    #                 })

    #             odds_data.append(event_odds)

    #         for row in event.fetchall():
    #             raw = dict(zip([col[0] for col in event_desc], row))
    #             event_odds = [rw for rw in odds_data if rw.get('event_id') == raw.get('id')]

    #             event_data = {
    #                     'event_id' : raw['id'],
    #                     'event_name' : raw['event_name'],
    #                     'event_date' : raw['event_date'].isoformat() + 'Z',
    #                     'in_play' : False if raw['in_play'] == 0 else True,
    #                     'scoreline' : raw['scoreline'],
    #                     'competition_id' : raw['competition_id'],
    #                     'competition' : raw['competition_name'],
    #                     'game_type_id' : raw['game_type_id'],
    #                     'game_type_name' : raw['game_type_name'],
    #                     'market_profile' : None,
    #                     'market_profile_id' : None,
    #                     'participant_home' : raw['participant_home'],
    #                     'participant_away' : raw['participant_away'],
    #                     'live_stream' : raw['ev_live'],
    #                     'num_markets' : raw['num_markets'],
    #                     'odds' : event_odds
    #             }

    #             market_straight.append(event_data)

    #     if callback:
    #         return market_straight
    #     # serializer = MarketStraightSerializer(queryset, many=True)
    #     return Response(market_straight, status=status.HTTP_200_OK)

class MarketLiveViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    queryset = Event.objects.filter(status=True,event_date__gte=datetime.now()).order_by('id')
    filter_class = MarketStraightFilter

    def retrieve(self, request, pk):
        self.queryset = Event.objects.filter(pk=pk,status=True,event_date__gte=datetime.now()).order_by('id')
        if self.queryset.count() == 0:
            raise Http404
        event =  self.list(request, True)
        return Response(next(iter(event)), status=status.HTTP_200_OK) 

    def datevalidation(self, start_date, end_date):
        if not start_date and not end_date:
            raise ParseError('Date range is missing.')

        if not start_date:
            raise ParseError('Date from is missing.')

        if not end_date:
            raise ParseError('Date to is missing.')

        if end_date < start_date:
            raise ParseError('Invalid date range.')
    
    def list(self, request, callback=False):
        competition_id = request.query_params.get('competition_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        start_date = request.query_params.get('event_date_from', False)
        end_date = request.query_params.get('event_date_to', False)

        queryset = self.queryset
        if start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            # events = [row.id for row in queryset if start_date.strftime('%Y%m%d%H%M%S') <= row.event_ph_date.strftime('%Y%m%d%H%M%S') <= end_date.strftime('%Y%m%d%H%M%S')]
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if competition_id:
            queryset = queryset.filter(competition=competition_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type=game_type_id)

        ids = ','.join(map(str, queryset.values_list('id',flat=True)))
        market_straight = []

        if ids:
            event = connection.cursor()
            odd = connection.cursor()

            sql = """SELECT *,
                        ev.id,
                        ev.in_play,
                        ev.name as event_name,
                        cp.id as competition_id,
                        cp.name as competition_name,
                        cp.competition_logo,
                        gt.id as game_type_id,
                        gt.game_logo as game_logo,
                        gt.name AS game_type_name,
                     (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id) AS num_markets
                     FROM event AS ev 
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     WHERE ev.id IN ({})
                     ORDER BY cp.name, ev.event_date ASC""" .format(ids)
      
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
                                'market_type_short_name' , market_type_short_name,
                                'lock_bets', lock_bets,
                                'handicap',competition_odds.handicap,
                                'handicap_from', competition_odds.handicap_from,
                                'handicap_to', competition_odds.handicap_to,
                                'base_spread', competition_odds.base_spread,
                                'status',competition_odds.status,
                                'order_number',order_number,
                                'interval', competition_odds.interval,
                                'bet_type', competition_odds.bet_type_id,
                                'bet_type_name', bet_type.name ,
                                'bet_short_name' , bet_type.short_name ,
                                'total_bets_home', total_bets_home,
                                'total_bets_away', total_bets_away,
                                'total_bets_draw', total_bets_draw ) as odds_json 
                            FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                            WHERE event_id in ({})
                            ORDER BY event_id ASC""".format(ids)
            
            odd.execute(odds_sql)
            odd_desc = odd.description

            odds_data = []

            for rw in odd.fetchall():
                h = ['home', 'odd', 'over', 'yes']
                a = ['away', 'even', 'under', 'no']
                d = ['draw']
                
                odds_raw = dict(zip([col[0] for col in odd_desc], rw))
                odd_js = json.loads(odds_raw.get('odds_json'))

                handicap = False
                if odd_js['interval'] !='NA' and (odd_js['handicap_from'] != 0 and odd_js['handicap_to'] != 0):
                    handicap_from = odd_js['handicap_from']
                    handicap_to = odd_js['handicap_to']
                try:
                    hf = float(handicap_from)
                    ht = float(handicap_to)
                    interval = float(odd_js['interval'])

                    handcap = list(frange(hf, ht, interval))
                    if handcap[-1] < ht:
                        handcap.append(ht)
                    handicap = [x for x in handcap if not x.is_integer()]
                except:
                    pass

                selection_odds = odd_js['odds']
                selection = [v for k,v in enumerate(selection_odds)]

                event_odds = {
                    'event_id' : odds_raw.get('event_id'),
                    'odds_id' : odd_js['odds_id'],
                    'market_option' : odd_js['market_option'],
                    'game_market_name' : odd_js['game_market_name'] if odd_js['game_market_name'] else odd_js['market_type_name'],
                    'market_name' : odd_js['market_type_name'],
                    'lock_bets': odd_js['lock_bets'],
                    'handicap' : False if not handicap else handicap,
                    'status' : odd_js['status'],
                    'market_type_name' : odd_js['market_type_name'],
                    'market_type_short_name' : odd_js['market_type_short_name'],
                    'handicap_from' : odd_js['handicap_from'],
                    'handicap_to' : odd_js['handicap_to'],
                    'handicap_value' : odd_js['handicap'],
                    'interval' : odd_js['interval'],
                    'base_spread' : odd_js['base_spread'],
                    'selection' : reversed(sorted(selection)) if odd_js['bet_short_name'].lower() != 'ou' else sorted(selection)
                }

                for selection_type_name in selection:
                    bets = BetPlacement.filter(odds_id=odd_js['odds_id'], status="confirmed").allow_filtering()

                    try:
                        if selection_type_name in selection_odds:
                            total_bets = list(bets.filter(bet_selection_type=selection_type_name).values_list('bet_amount', flat=True).allow_filtering())
                            
                            event_odds.update({
                            selection_type_name : "%.2f" % round(selection_odds[selection_type_name], 2),
                            'total_bets_{}'.format(selection_type_name):millify(sum(total_bets)),
                            'number_bets_{}'.format(selection_type_name): len(total_bets)
                            })
                    except:
                        total_bets_draw = list(bets.filter(bet_selection_type="draw").values_list('bet_amount', flat=True).allow_filtering())
                        event_odds.update({
                        'total_bets_draw' : millify(sum(total_bets_draw)),
                        'total_bets_draw' : len(total_bets_draw)
                    })

                    if selection_type_name == 'home':
                        event_odds.update({
                            'total_bets_draw': 0,
                            'number_bets_draw': 0
                    })

                odds_data.append(event_odds)

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                event_odds = [rw for rw in odds_data if rw.get('event_id') == raw.get('id')]

                event_data = {
                        'event_id' : raw['id'],
                        'event_name' : raw['event_name'],
                        'event_date' : raw['event_date'].isoformat() + 'Z',
                        'in_play' : False if raw['in_play'] == 0 else True,
                        'scoreline' : raw['scoreline'],
                        'competition_id' : raw['competition_id'],
                        'competition' : raw['competition_name'],
                        'game_type_id' : raw['game_type_id'],
                        'game_type_name' : raw['game_type_name'],
                        'market_profile' : None,
                        'market_profile_id' : None,
                        'participant_home' : raw['participant_home'],
                        'participant_away' : raw['participant_away'],
                        'live_stream' : raw['live_stream'],
                        'num_markets' : raw['num_markets'],
                        'odds' : event_odds
                }

                market_straight.append(event_data)

        if callback:
            return market_straight

        return Response(market_straight, status=status.HTTP_200_OK)

class MarketKeepViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketStraightSerializer
    queryset = Event.objects.filter(event_date__lte=datetime.now()).order_by('id')
    filter_class = MarketStraightFilter

    def retrieve(self, request, pk):
        self.queryset = Event.objects.filter(pk=pk,event_date__lte=datetime.now()).order_by('id')
        if self.queryset.count() == 0:
            raise Http404
        event =  self.list(request, True)
        return Response(next(iter(event)), status=status.HTTP_200_OK) 

    def datevalidation(self, start_date, end_date):
        if not start_date and not end_date:
            raise ParseError('Date range is missing.')

        if not start_date:
            raise ParseError('Date from is missing.')

        if not end_date:
            raise ParseError('Date to is missing.')

        if end_date < start_date:
            raise ParseError('Invalid date range.')
    
    def list(self, request, callback=False):
        competition_id = request.query_params.get('competition_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        start_date = request.query_params.get('event_date_from', False)
        end_date = request.query_params.get('event_date_to', False)

        queryset = self.queryset
        if start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if competition_id:
            queryset = queryset.filter(competition=competition_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type=game_type_id)

        ids = ','.join(map(str, queryset.values_list('id',flat=True)))
        market_straight = []

        if ids:
            event = connection.cursor()
            odd = connection.cursor()

            sql = """SELECT *,
                        ev.id,
                        ev.in_play,
                        ev.name as event_name,
                        cp.id as competition_id,
                        cp.name as competition_name,
                        cp.competition_logo,
                        gt.id as game_type_id,
                        gt.game_logo as game_logo,
                        gt.name AS game_type_name,
                     (SELECT `name` FROM participant WHERE id=ev.home_participant_id) AS participant_home,
                     (SELECT `name` FROM participant WHERE id=ev.away_participant_id) AS participant_away,
                     (SELECT count(id) FROM competition_odds WHERE event_id=ev.id) AS num_markets
                     FROM event AS ev 
                     LEFT JOIN competition as cp ON cp.id = ev.competition_id
                     LEFT JOIN game_type as gt ON gt.id = cp.game_type_id
                     WHERE ev.id IN ({})
                     ORDER BY cp.name, ev.event_date ASC""" .format(ids)
      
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
                                'market_type_short_name' , market_type_short_name,
                                'lock_bets', lock_bets,
                                'handicap',competition_odds.handicap,
                                'handicap_from', competition_odds.handicap_from,
                                'handicap_to', competition_odds.handicap_to,
                                'base_spread', competition_odds.base_spread,
                                'status',competition_odds.status,
                                'order_number',order_number,
                                'interval', competition_odds.interval,
                                'bet_type', competition_odds.bet_type_id,
                                'bet_type_name', bet_type.name ,
                                'bet_short_name' , bet_type.short_name ,
                                'total_bets_home', total_bets_home,
                                'total_bets_away', total_bets_away,
                                'total_bets_draw', total_bets_draw ) as odds_json 
                            FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                            WHERE event_id in ({})
                            ORDER BY event_id ASC""".format(ids)
            
            odd.execute(odds_sql)
            odd_desc = odd.description

            odds_data = []

            for rw in odd.fetchall():
                h = ['home', 'odd', 'over', 'yes']
                a = ['away', 'even', 'under', 'no']
                d = ['draw']
                
                odds_raw = dict(zip([col[0] for col in odd_desc], rw))
                odd_js = json.loads(odds_raw.get('odds_json'))

                handicap = False
                if odd_js['interval'] !='NA' and (odd_js['handicap_from'] != 0 and odd_js['handicap_to'] != 0):
                    handicap_from = odd_js['handicap_from']
                    handicap_to = odd_js['handicap_to']
                try:
                    hf = float(handicap_from)
                    ht = float(handicap_to)
                    interval = float(odd_js['interval'])

                    handcap = list(frange(hf, ht, interval))
                    if handcap[-1] < ht:
                        handcap.append(ht)
                    handicap = [x for x in handcap if not x.is_integer()]
                except:
                    pass

                selection_odds = odd_js['odds']
                selection = [v for k,v in enumerate(selection_odds)]

                event_odds = {
                    'event_id' : odds_raw.get('event_id'),
                    'odds_id' : odd_js['odds_id'],
                    'market_option' : odd_js['market_option'],
                    'game_market_name' : odd_js['game_market_name'] if odd_js['game_market_name'] else odd_js['market_type_name'],
                    'market_name' : odd_js['market_type_name'],
                    'lock_bets': odd_js['lock_bets'],
                    'handicap' : False if not handicap else handicap,
                    'status' : odd_js['status'],
                    'market_type_name' : odd_js['market_type_name'],
                    'market_type_short_name' : odd_js['market_type_short_name'],
                    'handicap_from' : odd_js['handicap_from'],
                    'handicap_to' : odd_js['handicap_to'],
                    'handicap_value' : odd_js['handicap'],
                    'interval' : odd_js['interval'],
                    'base_spread' : odd_js['base_spread'],
                    'selection' : reversed(sorted(selection)) if odd_js['bet_short_name'].lower() != 'ou' else sorted(selection)
                }

                for selection_type_name in selection:
                    bets = BetPlacement.filter(odds_id=odd_js['odds_id'], status="confirmed").allow_filtering()

                    try:
                        if selection_type_name in selection_odds:
                            total_bets = list(bets.filter(bet_selection_type=selection_type_name).values_list('bet_amount', flat=True).allow_filtering())
                            
                            event_odds.update({
                            selection_type_name : "%.2f" % round(selection_odds[selection_type_name], 2),
                            'total_bets_{}'.format(selection_type_name):millify(sum(total_bets)),
                            'number_bets_{}'.format(selection_type_name): len(total_bets)
                            })
                    except:
                        total_bets_draw = list(bets.filter(bet_selection_type="draw").values_list('bet_amount', flat=True).allow_filtering())
                        event_odds.update({
                        'total_bets_draw' : millify(sum(total_bets_draw)),
                        'total_bets_draw' : len(total_bets_draw)
                    })

                    if selection_type_name == 'home':
                        event_odds.update({
                            'total_bets_draw': 0,
                            'number_bets_draw': 0
                    })

                odds_data.append(event_odds)

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                event_odds = [rw for rw in odds_data if rw.get('event_id') == raw.get('id')]

                event_data = {
                        'event_id' : raw['id'],
                        'event_name' : raw['event_name'],
                        'event_date' : raw['event_date'].isoformat() + 'Z',
                        'in_play' : False if raw['in_play'] == 0 else True,
                        'scoreline' : raw['scoreline'],
                        'competition_id' : raw['competition_id'],
                        'competition' : raw['competition_name'],
                        'game_type_id' : raw['game_type_id'],
                        'game_type_name' : raw['game_type_name'],
                        'market_profile' : None,
                        'market_profile_id' : None,
                        'participant_home' : raw['participant_home'],
                        'participant_away' : raw['participant_away'],
                        'live_stream' : raw['live_stream'],
                        'num_markets' : raw['num_markets'],
                        'odds' : event_odds
                }

                market_straight.append(event_data)

        if callback:
            return market_straight
            
        return Response(market_straight, status=status.HTTP_200_OK)