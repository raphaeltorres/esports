import logging

from django.shortcuts import render
from django.contrib.auth import authenticate
from django.db.models import Case, When , Value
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
from competition.models import *
from ..serializer import *
from ..filters import *
from django.db.models import Q, F
from datetime import timedelta
from django.db import connection
import logging
from django.conf import settings
from datetime import datetime,tzinfo,timedelta
from esports.utils import *
from django.db import transaction

LOGGER = logging.getLogger(__name__)


class CompetitionViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a competition.
    """
    model = Competition
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = CompetitionSerializer
    filter_class = CompetitionFilter
    filter_fields = ('id','game_type_id','name')
    queryset = Competition.objects.all().order_by('name')

    def retrieve(self, request, pk):
        self.queryset = Competition.objects.filter(pk=pk)
        if self.queryset.count() == 0:
            raise Http404
        competition = self.list(request, True)
        return Response(next(iter(competition)), status=status.HTTP_200_OK)

    def list(self, request, callback=False):
        competition_id = request.query_params.get('id')
        game_type_id = request.query_params.get('game_type_id')
        game_profile_id = request.query_params.get('game_profile_id')
        market_profile_id = request.query_params.get('market_profile_id')
        name = request.query_params.get('name')
        cstatus = request.query_params.get('status')
        q_source = request.query_params.get('source')
        q_source_id = request.query_params.get('source_id')

        queryset = self.queryset

        if competition_id:
            queryset = queryset.filter(pk=competition_id)

        if game_type_id:
            queryset = queryset.filter(game_type__id=game_type_id)

        if game_profile_id:
            queryset = queryset.filter(game_profile__id=game_profile_id)

        if market_profile_id:
            queryset = queryset.filter(market_profile__id=market_profile_id)

        if name:
            queryset = queryset.filter(name=name)

        if cstatus:
            queryset = queryset.filter(status=cstatus)

        if q_source:
            queryset = queryset.filter(source=q_source)
        if q_source_id:
            queryset = queryset.filter(source_id=q_source_id)

        ids = ','.join(map(str, queryset.values_list('id',flat=True)))
        competition_list = []

        if ids:
            competition = connection.cursor()

            sql = """
                    SELECT *,
                        competition.id as competition_id,
                        competition.name as competition_name,
                        competition.short_name as competition_short_name,
                        competition.status as competition_status,
                        game_type.id as game_type_id,
                        game_type.name as game_type_name,
                        game_profile.id as game_profile_id
                    FROM competition
                    LEFT JOIN game_type on competition.game_type_id = game_type.id
                    LEFT JOIN game_profile on game_profile.id = competition.game_profile_id WHERE competition.id IN ({})
                    ORDER BY competition.name ASC""".format(ids)

            competition.execute(sql)
            competition_desc = competition.description

            for row in competition.fetchall():
                raw = dict(zip([col[0] for col in competition_desc], row))

                competition_list.append({
                    'id' : raw.get('competition_id'),
                    'name' : raw.get('competition_name'),
                    'short_name' : raw.get('competition_short_name'),
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'game_profile_id' : raw.get('game_profile_id'),
                    'game_profile_name' : raw.get('game_profile_name'),
                    'market_profile_id' : None,
                    'market_profile_name' : None,
                    'order_number': raw.get('order_number'),
                    'status' : True if raw.get('competition_status') else False,
                    'combo_bet': raw.get('combo_bet'),
                    'start_date': raw.get('start_date').isoformat() + 'Z' if raw.get('start_date') else None,
                    'end_date' : raw.get('end_date').isoformat() + 'Z' if raw.get('end_date') else None,
                    'live_stream' : raw.get('live_stream'),
                    'competition_logo' : settings.BASE_URL + settings.MEDIA_URL + str(raw.get('competition_logo')) if raw.get('competition_logo') else None
                })
        if callback:
            return competition_list

        # serializer = CompetitionSerializer(queryset, many=True)
        return Response(competition_list, status=status.HTTP_200_OK)

    def create(self, request):
        response = {}
        serializer = CompetitionSerializer(
            data=request.data, context={'request': request}
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

    def get_serializer(self, *args, **kwargs):
        return CompetitionSerializer(
            *args, **kwargs, context={'request': self.request}
        )

class CompetitionUnsettledViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a competition.
    """
    model = Competition
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = CompetitionSerializer
    filter_class = CompetitionFilter
    filter_fields = ('id','game_type_id','name')
    queryset = Competition.objects.filter(
        event__odds_event__bet_selection_won__isnull=True).exclude(event__odds_event__isnull=True).order_by('name').distinct()


class TicketCheckerViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = TicketCheckerSerializer
    queryset = Event.objects.all().order_by('order_number')

class EventViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a event.
    """
    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = EventSerializer
    queryset = Event.objects.all().order_by('order_number')
    filter_class = EventFilter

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
        competition_name = request.query_params.get('competition_name')
        game_name = request.query_params.get('game_name')
        start_date = request.query_params.get('from_date')
        end_date = request.query_params.get('to_date')
        q_source = request.query_params.get('source')
        q_source_id = request.query_params.get('source_id')

        queryset = Event.objects.extra(select={'event_ph_date': "convert_tz(event_date,'+00:00','+08:00')"}).all().order_by('order_number')

        if game_name:
            queryset = queryset.filter(competition__game_type__name__contains=game_name)

        if competition_name:
            queryset = queryset.filter(competition__name__contains=competition_name)

        if start_date and end_date:
            self.datevalidation(start_date, end_date)
            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if q_source:
            queryset = queryset.filter(source=q_source)
        if q_source_id:
            queryset = queryset.filter(source_id=q_source_id)

        serializer = queryset.values(
                             "id",
                             "name",
                             "description",
                             "live_stream",
                             "in_play",
                             "in_play_trigger",
                             "auto_pause",
                             "event_date",
                             "event_closed_date",
                             "ground_type",
                             "order_number",
                             "status",
                             "scoreline",
                             "max_bet",
                             "max_payout",
                             game_type_id=models.F('competition__game_type__id'),
                             game_type_name=models.F('competition__game_type__name'),
                             competition_id=models.F('competition__id'),
                             competition_name=models.F('competition__name'),
                             home_participant_id=models.F('home_participant__id'),
                             home_participant_name=models.F('home_participant__name'),
                             away_participant_id=models.F('away_participant__id'),
                             away_participant_name=models.F('away_participant__name'),
                             game_profile_id=Case(
                                When(game_profile=None, then=models.F('competition__game_profile__id')),
                                default=models.F('game_profile__id')
                            ),
                            game_profile_name=Case(
                                When(game_profile=None, then=models.F('competition__game_profile__game_profile_name')),
                                default=models.F('game_profile__game_profile_name')
                            ),

                    )

        return Response(serializer, status=status.HTTP_200_OK)

    def create(self, request):
        response = {}
        serializer = EventSerializer(
            data=request.data, context={'request': request}
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

    def get_serializer(self, *args, **kwargs):
        return EventSerializer(
            *args, **kwargs, context={'request': self.request}
        )

class ParticipantViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a event.
    """
    model = Participant
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = ParticipantSerializer
    filter_class = ParticipantFilter
    filter_fields = ('id','status','game_type_id','name')
    queryset = Participant.objects.all().order_by('name')

    def list(self, request):
        participant_id = request.query_params.get('id')
        game_type_id = request.query_params.get('game_type_id')
        name = request.query_params.get('name')
        cstatus= request.query_params.get('status')
        participant_type = request.query_params.get('participant_type')
        q_source = request.query_params.get('source')
        q_source_id = request.query_params.get('source_id')

        queryset = self.queryset

        if participant_id:
            queryset = queryset.filter(pk=participant_id)

        if game_type_id:
            queryset = queryset.filter(game_type__id=game_type_id)

        if name:
            queryset = queryset.filter(name=name)

        if cstatus:
            queryset = queryset.filter(status=cstatus)

        if participant_type:
            queryset = queryset.filter(participant_type=participant_type)

        if q_source:
            queryset = queryset.filter(source=q_source)
        if q_source_id:
            queryset = queryset.filter(source_id=q_source_id)

        ids = ','.join(map(str, queryset.values_list('id',flat=True)))
        participant_list = []

        if ids:
            participant = connection.cursor()

            sql = """
                   SELECT *,
                    participant.id as participant_id,
                    participant.name as participant_name,
                    participant.status as participant_status,
                    game_type.name as game_type_name ,
                    participant.short_name as participant_short_name
                   FROM participant LEFT JOIN game_type ON game_type.id = participant.game_type_id
                   WHERE participant.id IN ({})
                   ORDER BY participant.name ASC
                  """.format(ids)

            participant.execute(sql)
            participant_desc = participant.description

            for row in participant.fetchall():
                raw = dict(zip([col[0] for col in participant_desc], row))

                participant_list.append({
                    'id' : raw.get('participant_id'),
                    'name' : raw.get('participant_name'),
                    'participant_type' : raw.get('participant_type'),
                    'game_type_id' : raw.get('game_type_id'),
                    'game_type_name' : raw.get('game_type_name'),
                    'short_name' : raw.get('participant_short_name'),
                    'participant_logo' : settings.CLOUD_FRONT_URL + settings.MEDIA_URL + raw.get('participant_logo') if raw.get('participant_logo') else None,
                    'status' : True if raw.get('participant_status') == 1 else False

                })

        return Response(participant_list, status=status.HTTP_200_OK)

class OddsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = Odds
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET',]
    serializer_class = OddsSerializer
    queryset = Odds.objects.all().order_by('id')

    def create(self, request):
        response = {}
        serializer = OddsSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        response['errors'] = serializer.errors
        #return error if data didn't passed the serialization.
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

class EventResultingViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    List all user, or create a event.
    """
    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    logging_methods = ['GET','POST', 'PUT']
    serializer_class = EventSerializer
    queryset = Event.objects.all().order_by('order_number')

    def retrieve(self, request, pk):
        response = {}

        try:
            resulting = []
            closed = []

            event = Event.objects.get(pk=pk)
            event_odds = event.odds_event.all()
            winner_market = [match.id for match in event_odds.filter(bet_type=1)]

            for row in event_odds.exclude(bet_type=1):
                if (sum(row.total_bets_home) > 0 or sum(row.total_bets_away) > 0 or sum(row.total_bets_draw) > 0):
                    resulting.append(row.id)
                else:
                    closed.append(row.id)

            event_odds.filter(id__in=[*resulting, *winner_market]).update(status='resulting')
            event_odds.filter(id__in=closed).update(status='closed')
            socket_notification([*resulting, *winner_market, *closed])

            serializer = EventSerializer(event)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            return Response({'event' : 'Event not found.'}, status=status.HTTP_404_NOT_FOUND)

class ResultProcessingViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = Event
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = ListResultProcessingSerializer
    queryset = Event.objects.filter(status=True).order_by('id')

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
        game_type_id = request.query_params.get('game_type_id')
        competition_id = request.query_params.get('competition_id')
        event_id = request.query_params.get('event_id')
        start_date = request.query_params.get('from_date', False)
        end_date = request.query_params.get('to_date', False)
        settlement_status = request.query_params.get('status', False)
        sorting = request.query_params.get('sort', False)
        sort = 'cp.name, ev.event_date'

        if sorting:
            if sorting.lower() == 'timing':
                sort = 'ev.event_date'

        queryset = self.queryset

        if event_id:
            queryset = queryset.filter(id=event_id)

        if game_type_id:
            queryset = queryset.filter(competition__game_type__id=game_type_id)

        if competition_id:
            queryset = queryset.filter(competition__id=competition_id)

        if start_date and end_date:
            self.datevalidation(start_date, end_date)
            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(event_date__range=[start_date, end_date])

        if settlement_status:
            if settlement_status.lower() == 'settled':
                queryset = queryset.filter(resultprocessing_event__settlement_status='Processed')
            elif settlement_status.lower() == 'unsettled':
                queryset = queryset.filter(Q(resultprocessing_event__settlement_status='Opened') | Q(resultprocessing_event__isnull=True))

        ids = ','.join(map(str, queryset.values_list('id',flat=True)))
        result_process = []

        if ids:
            event = connection.cursor()
            odd = connection.cursor()

            sql = """
                SELECT
                    ev.id as event_id,
                    ev.name,
                    ev.event_date,
                    cp.name as competition_name,
                    gm.name as game_type_name,
                    rp.id,
                    rp.id as result_process_id,
                    rp.result,
                    rp.result_status,
                    rp.settlement_status,
                    ev.source as source,
                    ev.source_id as source_id
                FROM event ev
                LEFT JOIN competition_resultprocessing rp ON ev.id = rp.event_id
                LEFT JOIN competition cp ON cp.id = ev.competition_id
                LEFT JOIN game_type gm ON gm.id = cp.game_type_id
                WHERE ev.id IN ({})
                ORDER BY {} ASC
            """.format(ids, sort)

            event.execute(sql)
            event_desc = event.description

            odds_sql = """SELECT event_id,
                            JSON_OBJECT(
                                'settlement_status', settlement_status,
                                'event_id', event_id,
                                'odds_id',competition_odds.id,
                                'odds',odds,
                                'market_option', market_option,
                                'game_market_name', game_market_name,
                                'market_type_name', market_type_name,
                                'market_type_short_name' , market_type_short_name,
                                'bet_selection_won', bet_selection_won,
                                'bet_type_name', bet_type.name,
                                'bet_type_short_name', bet_type.short_name,
                                'bet_type_id', bet_type.id,
                                'result_type', bet_type.result_type) as odds_json
                            FROM competition_odds LEFT JOIN bet_type ON bet_type.id = competition_odds.bet_type_id
                            WHERE event_id in ({}) AND competition_odds.status = 'resulting'
                            ORDER BY event_id ASC""".format(ids)

            odd.execute(odds_sql)
            odd_desc = odd.description

            odds_data = []

            for rw in odd.fetchall():
                odds_raw = dict(zip([col[0] for col in odd_desc], rw))
                odd_js = json.loads(odds_raw.get('odds_json'))

                event_odds = {
                    'event_id' : odds_raw.get('event_id'),
                    'odds_id' : odd_js['odds_id'],
                    'odds' : odd_js['odds'],
                    'result_type' : odd_js['result_type'],
                    'market_option' : odd_js['market_option'],
                    'game_market_name' : odd_js['game_market_name'],
                    'market_type_name' : odd_js['market_type_name'],
                    'market_type_short_name' : odd_js['market_type_short_name'],
                    'bet_type_name' : odd_js['bet_type_name'],
                    'bet_type_short_name' : odd_js['bet_type_short_name'],
                    'bet_selection_won' : odd_js['bet_selection_won'],
                    'bet_type_id' : odd_js['bet_type_id'],
                    'settlement_status' : odd_js['settlement_status']
                }

                odds_data.append(event_odds)

            for row in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], row))
                results = raw['result']
                result_status = 'Not Resulted'
                if raw['result_status']:
                    result_status = 'Not Resulted' if raw['result_status'] == 'NR' else 'Resulted'
                settlement_status = raw['settlement_status'] if raw['settlement_status'] else "Opened"
                event_odds = [rw for rw in odds_data if rw.get('event_id') == raw.get('event_id')]
                result_json = []

                for odds in event_odds:
                    result_type = 'Scoreline' if odds['result_type'] == 'S' else 'Proposition'

                    if results:
                        odds_search = next((item for item in json.loads(results) if item["odds_id"] == odds['odds_id']), False)
                        selection = [v for k,v in enumerate(odds['odds'])]
                        result_type = 'Scoreline' if odds['result_type'] == 'S' else 'Proposition'

                        if odds_search:
                            odds_search.update({
                                'game_market_name' : odds['game_market_name'] if odds['game_market_name'] is not None else odds['market_type_name'],
                                'selection_won' : odds['bet_selection_won'] if odds['bet_selection_won'] != "" else None,
                                'bet_short_name' : odds['bet_type_short_name'],
                                'result_type': result_type,
                                'market_option': odds['market_option'],
                                'settlement_status' : odds['settlement_status']
                            })

                            if result_type.lower() == 'proposition':
                                odds_search.update({'selection' : reversed(sorted(selection)) if 'ou' not in odds['bet_type_short_name'].lower() else sorted(selection)})

                            result_json.append(odds_search)
                        else:
                            x = {
                                  "odds_id": odds['odds_id'],
                                  "game_market_name": odds['game_market_name'],
                                  "market_option" : odds['market_option'],
                                  "result_type": result_type,
                                  "selection_won" : odds['bet_selection_won'] if odds['bet_selection_won'] != "" else None,
                                  "bet_short_name" : odds['bet_type_short_name'],
                                  'settlement_status' : odds['settlement_status'],
                                  "value": None
                                }

                            if result_type.lower() == 'proposition':
                                x.update({'selection' : reversed(sorted([v for k,v in enumerate(odds['odds'])])) if 'ou' not in odds['bet_type_short_name'].lower() else sorted([v for k,v in enumerate(odds['odds'])])})
                                # x.update({"selection" : reversed(sorted([v for k,v in enumerate(odds['odds'])]))})

                            result_json.append(x)
                    elif not results:
                        # if (odds['market_option'] =='match') or (odds['market_option'] =='map' and odds['bet_type_id'] ==1) or odds['result_type'] == 'P':
                        x = {
                                "odds_id": odds['odds_id'],
                                "game_market_name": odds['game_market_name'],
                                "market_option" : odds['market_option'],
                                "result_type": result_type,
                                "selection_won" : odds['bet_selection_won'] if odds['bet_selection_won'] != "" else None,
                                  # "selection" : reversed(sorted(selection)) if odds['bet_type_short_name'].lower() != 'ou' else sorted(selection),
                                "bet_short_name" : odds['bet_type_short_name'],
                                'settlement_status' : odds['settlement_status'],
                                "value": None
                        }

                        if result_type.lower() == 'proposition':
                            x.update({'selection' : reversed(sorted([v for k,v in enumerate(odds['odds'])])) if 'ou' not in odds['bet_type_short_name'].lower() else sorted([v for k,v in enumerate(odds['odds'])])})
                            # x.update({"selection" : reversed(sorted([v for k,v in enumerate(odds['odds'])]))})

                        result_json.append(x)

                match_market = []
                map_market = []
                round_market = []

                for res in result_json:
                    market_option = res['market_option']
                    if market_option == 'match':
                        match_market.append(res)
                    elif market_option == 'map':
                        map_market.append(res)
                    elif market_option == 'round':
                        round_market.append(res)

                matches = sorted(match_market, key=lambda k: k['game_market_name'])
                maps = sorted(map_market, key=lambda k: k['game_market_name'])
                rounds = sorted(round_market, key=lambda k: k['game_market_name'])

                data = {
                    "event_id": raw['event_id'],
                    "result_process_id": raw['result_process_id'],
                    "event_name": raw['name'],
                    "event_date": raw['event_date'].isoformat() + 'Z',
                    "game_type_name": raw['game_type_name'],
                    "competition_name": raw['competition_name'],
                    "result_status": result_status,
                    "settlement_status": settlement_status,
                    'source': raw['source'],
                    'source_id': raw['source_id'],
                    "result": [*matches, *maps, *rounds]
                }

                result_process.append(data)

        # serializer = ListResultProcessingSerializer(queryset, many=True)
        return Response(result_process, status=status.HTTP_200_OK)

    def create(self, request):
        response = {}
        event = request.data.get('event')

        with transaction.atomic():
            result_process = ResultProcessing.objects.select_for_update().filter(event=event)

            if result_process.exists():
                serializer = ResultProcessingV2Serializer(result_process.first(), data=request.data, context={'request': request})
            else:
                serializer = ResultProcessingV2Serializer(data=request.data, context={'request': request})

            if serializer.is_valid():
                serializer.save()
                event = serializer.data['event_id']
                queryset = Event.objects.filter(pk=event)
                result = ListResultProcessingSerializer(queryset, many=True)
                return Response(result.data, status=status.HTTP_201_CREATED)
            response['errors'] = serializer.errors
            #return error if data didn't passed the serialization.
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

