from typing import Optional

from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from game.models import GameType, GameAds
from competition.models import Event
from partner.models import *
from transaction.models import *
from cass.models import *
from django.conf import settings
from django.db.models import Sum
import datetime, re, math, json
from datetime import timedelta
from django.utils import timezone
from django.db import connection
from esports.utils import *

from gcapi.utils import get_sgt_time_today_at_0hrs_in_utc


class FeautedEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = Event
        fields = ('id','name',)

    def to_representation(self, obj):
        odds = {}
        winner_odds = obj.odds_event.filter(status='open', market_option="match", bet_type=1).first()

        participant_home_logo = formaturl(obj.home_participant.participant_logo)
        participant_away_logo = formaturl(obj.away_participant.participant_logo)

        if winner_odds:
            odds = {
                'game_type_name' : obj.competition.game_type.name,
                'game_market_name' : winner_odds.bet_type.name.upper(),
                'game_logo' : settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
                'selection' : [sel.bet_selection_type_details.name.lower() for sel in winner_odds.bet_type.bet_selection_type.filter(selected=True)],
                'participant_home' : obj.home_participant.name,
                'participant_home_logo' : participant_home_logo,
                'participant_away' : obj.away_participant.name,
                'participant_away_logo' : participant_away_logo,
                'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
                'odds_id' : winner_odds.id if winner_odds else None,
                'status' : winner_odds.status if winner_odds else None,
                'max_bet_amount' : winner_odds.max_bet_amount,
                'num_markets' : obj.odds_event.all().count()
            }

            if winner_odds:
                for bet_selection in winner_odds.bet_type.bet_selection_type.filter(selected=True):
                    selection =  bet_selection.bet_selection_type_details.name.lower()
                    odds.update({selection : "%.2f" % round(winner_odds.odds[selection],2)})

        return odds

class UpcomingEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = Event
        fields = ('id','name',)

    def to_representation(self, obj):
        odds = {}
        winner_odds = obj.odds_event.filter(status__in=['open','pause'], market_option="match", bet_type=1).first()

        if winner_odds:
            odds = {
                'game_logo' :  settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
                'competition_id' : obj.competition.id,
                'competition_name' : obj.competition.name,
                'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
                'live_stream' : obj.live_stream,
                'event_id' : obj.id,
                'event_date' : obj.event_date,
                'game_type_id' : obj.competition.game_type.id,
                'game_type_name' : obj.competition.game_type.name,
                'game_market_name' : winner_odds.bet_type.name.upper(),
                'selection' : [sel.bet_selection_type_details.name.lower() for sel in winner_odds.bet_type.bet_selection_type.filter(selected=True)],
                'participant_home' : obj.home_participant.name,
                'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
                'participant_away' : obj.away_participant.name,
                'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
                'odds_id' : winner_odds.id,
                'status' : winner_odds.status,
                'max_bet_amount' : winner_odds.max_bet_amount,
                'num_markets' : obj.odds_event.filter(status='open').count()
            }

            for bet_selection in winner_odds.bet_type.bet_selection_type.filter(selected=True):
                selection =  bet_selection.bet_selection_type_details.name.lower()
                odds.update({selection : "%.2f" % round(winner_odds.odds[selection],2)})

        return odds

class LiveEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = Event
        fields = ('id','name',)

    def to_representation(self, obj):
        winner_odds = obj.odds_event.filter(market_option="match").first()

        odds = {
            'game_logo' :  settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
            'competition_id' : obj.competition.id,
            'competition_name' : obj.competition.name,
            'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
            'live_stream' : obj.live_stream,
            'event_id' : obj.id,
            'event_date' : obj.event_date,
            'event_closed_date' : obj.event_closed_date,
            'game_type_id' : obj.competition.game_type.id,
            'game_type_name' : obj.competition.game_type.name,
            'game_market_name' : winner_odds.bet_type.name.upper(),
            'selection' : [sel.bet_selection_type_details.name.lower() for sel in winner_odds.bet_type.bet_selection_type.filter(selected=True)],
            'participant_home' : obj.home_participant.name,
            'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
            'participant_away' : obj.away_participant.name,
            'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
            'odds_id' : winner_odds.id,
            'status' : winner_odds.status,
            'num_markets' : obj.odds_event.all().count()
        }

        for bet_selection in winner_odds.bet_type.bet_selection_type.filter(selected=True):
            selection =  bet_selection.bet_selection_type_details.name.lower()
            odds.update({selection : "%.2f" % round(winner_odds.odds[selection],2)})

        return odds

class EventSerializer(serializers.ModelSerializer):

    class Meta:
        model = Event
        fields = ('id','name',)

    def to_representation(self, obj):
        event_odds = obj.odds_event.filter(status__in=['open','pause'])
        score = obj.scoreline
        scoreline = score.split(':')

        event_data = {
            'event_id' : obj.id,
            'event_name' : obj.name,
            'event_date' : obj.event_date,
            'competition_id' : obj.competition.id,
            'competition_name' : obj.competition.name,
            'game_type_id' : obj.competition.game_type.id,
            'game_type_name' : obj.competition.game_type.name,
            'participant_home' : obj.home_participant.name,
            'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
            'participant_away' : obj.away_participant.name,
            'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
            'max_bet' : obj.max_bet,
            'max_payout' : obj.max_payout,
            'live_stream' : obj.live_stream,
            'num_markets' : obj.odds_event.all().count(),
            'result_header' : {
                'home': int(scoreline[0]),
                'away' : int(scoreline[1])
            },
            'odds' : []
        }

        for odds in event_odds:

            map_option = None

            if odds.market_option == 'map' or odds.market_option == 'round':
                map_market_name = str(odds.game_market_name)
                map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
                map_option = "".join(map_number)

            odds_data = {}

            for i,j in enumerate(odds.odds):
                handicap_odds = odds.odds[j]
                odds_data.update({j : math.floor(handicap_odds*100)/100})

                # if odds.bet_type.category == 'WS' and handicap_odds != 0:
                #   if handicap_odds < 0:
                #       euro = 1+(1/abs(handicap_odds))
                #       odds_data.update({j : math.floor(euro*100)/100})
                #   else:
                #       euro = 1+handicap_odds
                #       odds_data.update({j : math.floor(euro*100)/100 })
                # else:
                #   odds_data.update({j : math.floor(handicap_odds*100)/100})

            odds = {
                'odds_id' : odds.id,
                'market_option' : odds.market_option,
                'game_market_name' : odds.game_market_name,
                'market_name' : odds.bet_type.name if odds.bet_type else odds.market_type_name,
                'lock_bets' : odds.lock_bets,
                'handicap' : odds.handicap,
                'status' : odds.status,
                'selection' : [sel.bet_selection_type_details.name.lower() for sel in odds.bet_type.bet_selection_type.filter(selected=True)],
                'selection_option' : odds_data,
                'map_option' : map_option,
                'max_bet_amount' : odds.max_bet_amount,
                'order_number' : obj.order_number
            }

            event_data['odds'].append(odds)

        return event_data

class ResEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = Event
        fields = ('id','name',)

    def to_representation(self, obj):
        winner_odds = obj.odds_event.filter(bet_type=1,market_option="match").first()
        results = obj.resultprocessing_event.all().values().first()
        selection = [sel.bet_selection_type_details.name.lower() for sel in winner_odds.bet_type.bet_selection_type.filter(selected=True)]
        score = obj.scoreline
        scoreline = score.split(':')

        event_data = {
            'event_id' : obj.id,
            'event_name' : obj.name,
            'event_date' : obj.event_date,
            'event_closed_date' : obj.event_closed_date,
            'game_type_id' : obj.competition.game_type.id,
            'game_type_name' : obj.competition.game_type.name,
            'game_logo' : settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
            'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
            'competition_id' : obj.competition.id,
            'competition_name' : obj.competition.name,
            'participant_home' : obj.home_participant.name,
            'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
            'participant_away' : obj.away_participant.name,
            'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
            'result' : { selection[i]: int(scoreline[i]) for i in range(0, len(selection)) }
        }

        # if results:
        #   odds_id = [row["odds_id"]for row in results['result']]
        #   if winner_odds.id in odds_id:
        #       odds_result = next(item for item in results['result'] if item["odds_id"] == winner_odds.id)
        #       if odds_result['result_type'] == 'Scoreline':
        #           if odds_result['value'] != "":
        #               scoreline = odds_result['value'].split(':', 1)
        #               event_data['result'].update({ selection[i]: int(scoreline[i]) for i in range(0, len(selection))})
        #           else:
        #               event_data['result'].update({sel : 0 for sel in selection })
        # else:
        #   event_data['result'].update({sel : 0 for sel in selection })

        return event_data


class ResultEventSerializer(serializers.ModelSerializer):

    class Meta:
        model = Event
        fields = ('id','name',)

    def to_representation(self, obj):
        event_odds = obj.odds_event.filter(bet_selection_won__isnull=False)
        results = obj.resultprocessing_event.all().values().first()
        score = obj.scoreline
        scoreline = score.split(':')

        participant_home_logo = formaturl(obj.home_participant.participant_logo)
        participant_away_logo = formaturl(obj.away_participant.participant_logo)

        event_data = {
            'event_id' : obj.id,
            'event_name' : obj.name,
            'event_date' : obj.event_date,
            'event_closed_date' : obj.event_closed_date,
            'game_type_name' : obj.competition.game_type.name,
            'game_type_id' : obj.competition.game_type.id,
            'game_logo' : settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
            'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
            'competition_id' : obj.competition.id,
            'competition_name' : obj.competition.name,
            'participant_home' : obj.home_participant.name,
            'participant_home_logo' : participant_home_logo,
            'participant_away' : obj.away_participant.name,
            'participant_away_logo' : participant_away_logo,
            'result_header' : {
                'home': int(scoreline[0]),
                'away' : int(scoreline[1])
            },
            'odds' : []
        }

        for odds in event_odds:
            selection = [sel.bet_selection_type_details.name.lower() for sel in odds.bet_type.bet_selection_type.filter(selected=True)]

            map_option = None

            if odds.market_option == 'map' or odds.market_option == 'round':
                map_market_name = str(odds.game_market_name)
                map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
                map_option = "".join(map_number)

            odds_data = {
                'odds_id' : odds.id,
                'market_option' : odds.market_option,
                'game_market_name' : odds.game_market_name,
                'market_name' : odds.bet_type.name if odds.bet_type else odds.market_type_name,
                'handicap' : odds.handicap,
                'selection' : reversed(sorted(selection)) if odds.bet_type.short_name.lower() != 'ou' else sorted(selection),
                'map_option' : map_option,
                'result' : {
                    'winner' : odds.bet_selection_won
                }
            }

            event_data['odds'].append(odds_data)

        return event_data

class ListGameSerializer(serializers.ModelSerializer):

    class Meta:
        model = GameType
        fields = ('id','name','short_name')

    def to_representation(self, obj):

        game = {
            'game_type_id' : obj.id,
            'game_type_name' : obj.name
        }

        events_data = []

        competitions = obj.competition_game_type.all().order_by('start_date')
        num_event = 0

        for row in competitions:
            events = row.event_set.all().order_by('event_date')

            for event in events:
                serializer = EventSerializer(event)
                events_data.append(serializer.data)
                num_event = num_event + 1

        game['events'] = events_data
        game['num_event'] = num_event

        return game


class GameV2Serializer(serializers.ModelSerializer):
    # TODO: create mixin for these. Same algo with some in gcapi.views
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

    class Meta:
        model = GameType
        fields = ('id','name','short_name')

    def to_representation(self, obj):
        all_games = 0
        event_data = []
        event_count = 0

        request = self.context.get('request')
        q_date = request.query_params.get('date')
        q_settlement_status = request.query_params.get('settlement_status')

        event_date_filter = ''
        q_date = (
            parse_datetime('{} 00:00:00'.format(q_date))
            if q_date else None
        )
            
        settlement_status_filter = "AND co.settlement_status IS NULL"
        processed_filter = ""

        if q_settlement_status == 'true':
            settlement_status_filter = "AND bt.name = 'win' AND co.market_option = 'match' AND co.settlement_status = 'settled'"
            processed_filter = "AND competition_resultprocessing.settlement_status = 'Processed'"


        if q_date:
            sod_dt = q_date \
                - datetime.timedelta(hours=8)
            eod_dt = sod_dt \
                + datetime.timedelta(hours=24) \
                - datetime.timedelta(seconds=1)
            event_date_filter = """
                AND event.event_date BETWEEN
                    '{sod_dt}' AND '{eod_dt}'
            """.format(
                sod_dt=sod_dt.strftime("%Y-%m-%d %H:%M:%S"),
                eod_dt=eod_dt.strftime("%Y-%m-%d %H:%M:%S")
            )

        sql_query = """
                SELECT
                    *,
                    event.id as event_id,
                    event.name as event_name,
                    competition.id as competition_id,
                    competition.name as competition_name,
                    game_type.id as game_type_id,
                    (
                        SELECT participant_logo
                        FROM participant
                        WHERE id=event.home_participant_id
                    ) AS participant_home_logo,
                    (
                        SELECT participant_logo
                        FROM participant
                        WHERE id=event.away_participant_id
                    ) AS participant_away_logo,
                    (
                        SELECT `name`
                        FROM participant
                        WHERE id=event.home_participant_id
                    ) AS participant_home,
                    (
                        SELECT `name`
                        FROM participant
                        WHERE id=event.away_participant_id
                    ) AS participant_away,
                    (
                        SELECT json_object('odd_id', id, 'odds' , odds)
                        FROM competition_odds
                        WHERE event_id = event.id
                            AND bet_type_id=1
                            AND market_option = 'match'
                            AND status IN ('open','pause')
                        LIMIT 1
                    ) as json_odds,
                    (
                        SELECT count(id)
                        FROM competition_odds
                        WHERE event_id = event.id
                    ) as num_markets
                FROM event
                    LEFT JOIN competition
                        ON competition.id = event.competition_id
                    LEFT JOIN game_type
                        ON game_type.id = competition.game_type_id
                    LEFT JOIN competition_resultprocessing
                        ON competition_resultprocessing.event_id = event.id
                WHERE
                    event.status = 1
                    AND game_type.id = {}
                    {}
                    {}
                    {}
                ORDER BY event.id ASC
        """.format(
            obj.id,
            self._get_timing_where_query(
                'event',
                request.query_params.get('timing')
            ),
            event_date_filter,
            processed_filter
        )

        cursor = connection.cursor()
        cursor.execute(sql_query)
        desc = cursor.description

        event_ids = []

        for row in cursor.fetchall():
            if q_settlement_status == 'true':
                event_count =  event_count + 1

            raw = dict(zip([col[0] for col in desc], row))

            event_id = raw.get('event_id')
            

            if event_id not in event_ids:
                event_ids.append(event_id)

            if raw.get('json_odds'):
                json_odds = json.loads(raw.get('json_odds'))['odds']

                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))

                odds = {
                    'event_id' : event_id,
                    'event_name' : raw.get('event_name'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z' if raw.get('event_date') else None,
                    'event_closed_date' : raw.get('event_closed_date').isoformat() + 'Z' if raw.get('event_closed_date') else None,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name' : raw.get('competition_name'),
                    'competition_date' : raw.get('start_date').isoformat() +'Z' if raw.get('start_date') else None,
                    'game_type_id' : raw.get('game_type_id'),
                    'home' : raw.get('participant_home'),
                    'home_logo' : participant_home_logo,
                    'away' : raw.get('participant_away'),
                    'away_logo' : participant_away_logo
                }

                for j,i in enumerate(json_odds):
                    odds.update({i+'_odds' : "%.2f" % round(json_odds[i],2)})

                event_count =  event_count + 1
                event_data.append(odds)

        markets = []

        if event_ids:
            ids = ','.join(map(str, event_ids))
            market = connection.cursor()
            market.execute("""
                SELECT
                    co.market_type_name AS market_type_name,
                    bt.short_name AS bet_short_name,
                    count(co.market_type_name) AS market_count
                FROM
                    competition_odds co
                LEFT JOIN bet_type bt ON
                    bt.id = co.bet_type_id
                WHERE
                    co.event_id in ({})
                    {}
                    AND co.status IN ('open', 'pause')
                GROUP BY
                    co.market_type_name,
                    bt.short_name
            """.format(ids, settlement_status_filter))

            market_desc = market.description
            for mt in market.fetchall():
                mt_raw = dict(zip([col[0] for col in market_desc], mt))
                markets.append({
                    'market_name': mt_raw.get('market_type_name'),
                    'bet_short_name': mt_raw.get('bet_short_name'),
                    'market_count': mt_raw.get('market_count')
                })

        return {
            'game_id' : obj.id,
            'game_name' : obj.name,
            'game_short_name' : obj.short_name,
            'game_logo' : settings.S3_URL + str(obj.game_logo) if obj.game_logo else None,
            'event_count' : event_count,
            'markets' : sorted(markets, key=lambda k: k['market_count'], reverse=True) if markets else markets
        }

    def _get_timing_where_query(
            self,
            table_name: str = 'event',
            timing: Optional[str] = None
    ) -> str:
        if timing not in self.TIMING_QUERY_CHOICES:
            return ""

        if timing == self.TIMING_QUERY_TODAY:
            start_date = timezone.now()
            end_date = get_sgt_time_today_at_0hrs_in_utc() \
                + timedelta(hours=24) \
                - timedelta(seconds=1)
            return """
                AND {table_name}.event_date
                    BETWEEN '{start_date}' AND '{end_date}'
            """.format(
                table_name=table_name,
                start_date=start_date.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                end_date=end_date.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )
        if timing == self.TIMING_QUERY_INPLAY:
            start_date = timezone.now()
            return """
                AND {table_name}.event_date <= '{start_date}'
            """.format(
                table_name=table_name,
                start_date=start_date.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )
        if timing == self.TIMING_QUERY_EARLY:
            start_date = get_sgt_time_today_at_0hrs_in_utc() \
                + timedelta(hours=24)
            return """
                AND {table_name}.event_date >= '{start_date}'
            """.format(
                table_name=table_name,
                start_date=start_date.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )
        if timing == self.TIMING_QUERY_REST:
            start_date = get_sgt_time_today_at_0hrs_in_utc() \
                - timedelta(hours=72)
            end_date = get_sgt_time_today_at_0hrs_in_utc() \
                + timedelta(hours=24) \
                - timedelta(seconds=1)
            return """
                AND {table_name}.event_date
                    BETWEEN '{start_date}' AND '{end_date}'
            """.format(
                table_name=table_name,
                start_date=start_date.strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                end_date=end_date.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )

        return ""



class GameSerializer(serializers.ModelSerializer):

    class Meta:
        model = GameType
        fields = ('id','name','short_name')

    def to_representation(self, obj):
        all_games = 0
        event_data = []
        event_count = 0
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cursor = connection.cursor()
        cursor.execute("""SELECT *,event.id as event_id, event.name as event_name,competition.id as competition_id, competition.name as competition_name,
                          game_type.id as game_type_id,
                          (SELECT participant_logo FROM participant WHERE id=event.home_participant_id) AS participant_home_logo,
                          (SELECT participant_logo FROM participant WHERE id=event.away_participant_id) AS participant_away_logo,
                          (SELECT `name` FROM participant WHERE id=event.home_participant_id) AS participant_home,
                          (SELECT `name` FROM participant WHERE id=event.away_participant_id) AS participant_away,
                          (SELECT json_object('odd_id', id, 'odds' , odds) FROM competition_odds where event_id = event.id and bet_type_id=1 and market_option = 'match' and status IN ('open','pause') LIMIT 1) as json_odds,
                          (SELECT count(id) FROM competition_odds where event_id = event.id) as num_markets
                          FROM event LEFT JOIN competition ON competition.id = event.competition_id
                          LEFT JOIN game_type ON game_type.id = competition.game_type_id WHERE event.status = 1 and game_type.id = {} and event_date >= '{}'
                          ORDER BY event.id ASC""".format(obj.id, now))
        desc = cursor.description

        for row in cursor.fetchall():
            raw = dict(zip([col[0] for col in desc], row))

            if raw.get('json_odds'):
                json_odds = json.loads(raw.get('json_odds'))['odds']

                participant_home_logo = formaturl(raw.get('participant_home_logo'))
                participant_away_logo = formaturl(raw.get('participant_away_logo'))

                odds = {
                    'event_id' : raw.get('event_id'),
                    'event_name' : raw.get('event_name'),
                    'event_date' : raw.get('event_date').isoformat() + 'Z' if raw.get('event_date') else None,
                    'event_closed_date' : raw.get('event_closed_date').isoformat() + 'Z' if raw.get('event_closed_date') else None,
                    'competition_id' : raw.get('competition_id'),
                    'competition_name' : raw.get('competition_name'),
                    'competition_date' : raw.get('start_date').isoformat() +'Z' if raw.get('start_date') else None,
                    'game_type_id' : raw.get('game_type_id'),
                    'home' : raw.get('participant_home'),
                    'home_logo' : participant_home_logo,
                    'away' : raw.get('participant_away'),
                    'away_logo' : participant_away_logo
                }

                for j,i in enumerate(json_odds):
                    odds.update({i+'_odds' : "%.2f" % round(json_odds[i],2)})

                event_count =  event_count + 1
                event_data.append(odds)

        return {
            'id' : obj.id,
            'name' : obj.name,
            'short_name' : obj.short_name,
            'game_logo' : settings.S3_URL + str(obj.game_logo) if obj.game_logo else None,
            'events' : event_data,
            'event_count' : event_count
        }

class GameAdsSerializer(serializers.ModelSerializer):

    class Meta:
        model = GameAds
        fields = ('id','ads_image','ads_url')

    def to_representation(self, obj):
        return {
            'id' : obj.id,
            'image_url' : settings.S3_URL + str(obj.ads_image) if obj.ads_image else None,
            'link_url' : obj.ads_url
        }

class MemberSerializer(serializers.ModelSerializer):

    class Meta:
        model = PartnerAccount
        fields = ('id','member_code',)

    def to_representation(self, obj):
        balance = obj.balance_partner_account.all().values(
            'member','operator_id','currency').annotate(balances=Sum('balance')).order_by('member')

        bets = []

        member_bets = obj.account_bets.filter(status="confirmed").order_by('date_created')

        for bet in member_bets:
            bets.append({
                'bet_id' : bet.bet_id.hashid,
                'event_name' : bet.odds_id.event.name,
                'competition_name' : bet.odds_id.event.competition.name,
                'game_market_name' : bet.odds_id.game_market_name,
                'bet_selection' : bet.bet_selection_type,
                'odds' : bet.odds,
                'stake' : bet.bet_amount,
                'status' : bet.status
            })

        return {
            'member_balance' : balance[0]['balances'] if balance else float(0.0),
            'member_bets' : bets
        }

class GCTransactionSerializer(serializers.ModelSerializer):

    class Meta:
        model = Transaction
        fields = ('transaction_id','description', 'currency', 'amount', 'reference_no','date_created', 'date_last_edited')

    def to_representation(self, obj):
        data = {
            'transaction_type' : obj.transaction_type,
            'currency' : obj.currency,
            'amount' : obj.amount,
            'date_created' : obj.date_created
        }

        if obj.transaction_type == 'deposit' or obj.transaction_type == 'withdraw':
            data.update({'reference_no' : obj.reference_no})
        else:
            bet = BetPlacement.get(id=obj.reference_no)
            result = 'N/A'
            if bet.result:
                result = bet.winnings if bet.result == 'win' else -(bet.bet_amount)

                data.update({
                    'bet_id' : bet.id,
                    'reference_no' : bet.id,
                    'bet_selection': bet.bet_selection_type,
                    'odds' : round(bet.odds,2),
                    'handicap' : obj.odd.odds_handicap[bet.bet_selection_type] if obj.odd.odds_handicap else None,
                    'status' : bet.status,
                    'earnings' : result
                })
        return data

class PartnerFavouriteSerializer(serializers.ModelSerializer):

    class Meta:
        model = PartnerAccountFavourite
        fields = ('member','member_code','partner_id','odds_id')

    def create(self, validated_data):
        request = self.context['request']

        partner_account = validated_data.get('member')
        odds_id = validated_data.get('odds_id')
        member_favourite = partner_account.member_favourite.filter(odds_id=odds_id.id)

        favourite = {
            "member": partner_account,
            "member_code": validated_data.get('member_code'),
            "partner_id": partner_account.partner_account.id,
            "odds_id": odds_id
        }

        if member_favourite.count() > 0:
            member_favourite.delete()
        else:
            favourite = PartnerAccountFavourite.objects.create(**validated_data)

        return favourite
