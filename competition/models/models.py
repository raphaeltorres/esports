from datetime import datetime, timedelta, tzinfo
import json
import logging
import math
import pytz
import requests
import traceback

from cassandra.cluster import Cluster
from cassandra.query import SimpleStatement
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, models, transaction
from django.dispatch import receiver
from django.utils import timezone
from django_model_changes import ChangesMixin
from django_mysql.models import JSONField

from bet.models import BetType
from competition.tasks import *
from esports.utils import *
from game.models import GameProfile, GameSettings
from role.models import *

from .base import BaseSourcedDataModel
from esports.lib import marketrules


LOGGER = logging.getLogger(__name__)


TEAM_PLAYER_OPTIONS = (
    ('Team', 'Team'),
    ('Player', 'Player')
)

GROUND_TYPE_OPTION = (
    ('Neutral', 'Neutral'),
    ('Home', 'Home'),
    ('Away', 'Away')
)

SETTLEMENT_STATUS_OPTION = (
    ('Opened', 'Opened'),
    ('Processed', 'Processed')
)

RESULT_STATUS_OPTION = (
    ('R', 'Resulted'),
    ('NR', 'Not Resulted')
)

ODDS_STATUS_OPTION = (
    ('new', 'new'),
    ('open', 'open'),
    ('pause', 'pause'),
    ('closed', 'closed'),
    ('keep', 'keep'),
    ('resulting', 'resulting')
)

SETTLEMENT_ODDS_OPTION = (
    ('unsettled', 'unsettled'),
    ('settled', 'settled')
)

MARKET_OPTIONS = (
    ('match', 'match'),
    ('map', 'map'),
    ('round', 'round ')
)

INTERVAL_OPTION = (
    ('NA', 'NA'),
    ('0.25', 0.25),
    ('0.50', 0.50),
    ('0.75', 0.75),
    ('1.00', 1.00)
)

CATEGORY_OPTIONS = (
    ('WS', 'With Spread'),
    ('WO', 'Without Spread')
)

RESULT_TYPE_OPTIONS = (
    ('S', 'ScoreLine'),
    ('P', 'Proprosition')
)

ODDS_SCHEMA = {
    'home': {'type': 'number', 'required': False, 'max': 100},
    'away': {'type': 'number', 'required': False, 'max': 100},
    'draw': {'type': 'number', 'required': False, 'max': 100},
    'odd':  {'type': 'number', 'required': False, 'max': 100},
    'even': {'type': 'number', 'required': False, 'max': 100},
    'over': {'type': 'number', 'required': False, 'max': 100},
    'under': {'type': 'number', 'required': False, 'max': 100},
    'yes': {'type': 'number', 'required': False, 'max': 100},
    'no': {'type': 'number', 'required': False, 'max': 100}
}


class Competition(ChangesMixin, BaseSourcedDataModel):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
    short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the competition")
    game_type = models.ForeignKey('game.GameType', db_index=True, on_delete=models.CASCADE, related_name="competition_game_type", help_text="Competition Game type")
    game_profile = models.ForeignKey('game.GameProfile', null=True, db_index=True, on_delete=models.CASCADE, related_name="competition_game_profile", help_text="Competition Game profile")
    market_profile = models.ForeignKey('market.MarketProfileSetting', null=True, blank=True, on_delete=models.CASCADE, related_name="competition_market_profile", help_text="Competition Game profile")
    status = models.BooleanField(default=True, help_text="Active / Inactive status.")
    combo_bet = models.BooleanField(default=False, help_text="Active / Inactive status.")
    order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
    start_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Start date of the competition")
    end_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="End date of the competition")
    live_stream = models.TextField(null=True, blank=True, help_text="Live streaming of the event.")
    competition_logo = models.ImageField(upload_to="images/competition/" ,null=True, blank=True, help_text="Logo of the competition.")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
    date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

    class Meta:
        db_table = "competition"
        get_latest_by = 'date_created'
        ordering = ['date_created']
        unique_together = (('source', 'source_id'),)

    def __str__(self):
        return '{}'.format(self.name)

class Participant(ChangesMixin, BaseSourcedDataModel):
    id = models.AutoField(primary_key=True)
    game_type = models.ForeignKey('game.GameType', db_index=True, on_delete=models.CASCADE, related_name="participant_game_type", help_text="Game that the participant will be competing.")
    name = models.CharField(max_length=255, help_text="Name of participant. ex: Ground Zero")
    short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the participant")
    participant_type = models.CharField(max_length=10, db_index=True, choices=TEAM_PLAYER_OPTIONS, help_text="Team or Player")
    participant_logo = models.URLField(max_length=200, null=True, blank=True, help_text="Logo of the participants.")
    status = models.BooleanField(default=True, help_text="Active / Inactive status.")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
    date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")

    class Meta:
        db_table = "participant"
        get_latest_by = 'date_created'
        ordering = ['date_created']
        unique_together = (
            ('source', 'source_id'),
            ('game_type', 'name', 'source', 'source_id')
        )

    def __str__(self):
        return '[{}] {}'.format(self.game_type.name, self.name)

class Zone(tzinfo):
    def __init__(self,offset,isdst,name):
        self.offset = offset
        self.isdst = isdst
        self.name = name
    def utcoffset(self, dt):
        return timedelta(hours=self.offset) + self.dst(dt)
    def dst(self, dt):
            return timedelta(hours=1) if self.isdst else timedelta(0)
    def tzname(self,dt):
         return self.name

class Event(ChangesMixin, BaseSourcedDataModel):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, help_text="Name of competition. ex: ESL AUSTRALIA & NZ CHAMPIONSHIP SEASON 6")
    competition = models.ForeignKey(Competition, db_index=True, on_delete=models.CASCADE, help_text="Event competition")
    home_participant = models.ForeignKey(Participant, db_index=True, on_delete=models.CASCADE, related_name="event_participant_home", help_text="Participant who will be playing as home.")
    away_participant = models.ForeignKey(Participant, db_index=True, on_delete=models.CASCADE, related_name="event_participant_away", help_text="Participant who will be playing as away.")
    description = models.CharField(max_length=50, null=True, blank=True, help_text="Description for the event")
    in_play = models.BooleanField(default=True)
    in_play_trigger = models.BooleanField(default=False, help_text="Trigger for in_play.")
    auto_pause = models.BooleanField(default=True)
    event_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date of the event")
    event_closed_date = models.DateTimeField(auto_now=False, auto_now_add=False, null=True, blank=True, help_text="Date closed of the event")
    live_stream = models.TextField(null=True, blank=True, help_text="Live streaming of the event.")
    ground_type = models.CharField(max_length=10, db_index=True, choices=GROUND_TYPE_OPTION, help_text="Team or Player")
    scoreline = models.CharField(max_length=10, null=True, blank=True, help_text="Event Scoreline", default="0:0")
    order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
    status = models.BooleanField(default=True, help_text="Active / Inactive status.")
    max_bet = models.FloatField(default=10000, null=True, blank=True, help_text="Event max bet.")
    max_payout = models.FloatField(default=10000, null=True, blank=True, help_text="Event max payout.")
    date_created = models.DateTimeField(auto_now=False, auto_now_add=True, help_text="Date the record was created")
    date_last_edited = models.DateTimeField(auto_now=True, auto_now_add=False, null=True, blank=True, help_text="Date the record was last edited.")
    game_profile = models.ForeignKey(
        GameProfile,
        on_delete=models.CASCADE,
        related_name='events',
        null=True,
        blank=True
    )

    class Meta:
        db_table = "event"
        get_latest_by = 'date_created'
        ordering = ['date_created']
        unique_together = (('source', 'source_id'),)

    def __str__(self):
        return '{} {} vs {}'.format(self.id, self.home_participant.name, self.away_participant.name)

    def frange(self, x, y, jump):
        while x < y:
            yield x
            x += jump

    def millify(self,n):
        n = float(n)
        millnames = ['','K',' M','B','T']
        millidx = max(0,min(len(millnames)-1,int(math.floor(0 if n == 0 else math.log10(abs(n))/3))))
        return '{:.02f}{}'.format(n/10**(3*millidx),millnames[millidx])

    def event_odds(self, market_option=[]):
        h = ['home', 'odd', 'over', 'yes']
        a = ['away', 'even', 'under', 'no']
        d = ['draw']

        cursor = connection.cursor()
        cursor.execute("SELECT * FROM competition_odds where event_id={} and market_option IN ('{}')".format(self.id, "','".join(market_option)))
        desc = cursor.description
        odds_data = []

        for row in cursor.fetchall():
            raw = dict(zip([col[0] for col in desc], row))

            bet = BetType.objects.get(pk=raw.get('bet_type_id'))
            bet_selection_type = bet.bet_selection_type.filter(selected=True)

            handicap = False
            interval = raw.get('interval')
            handicap_from = raw.get('handicap_from')
            handicap_to = raw.get('handicap_to')

            if interval !='NA' and (handicap_from != 0 and handicap_to != 0):

                try:
                    hf = float(handicap_from)
                    ht = float(handicap_to)
                    interval = float(interval)

                    handcap = list(self.frange(hf, ht, interval))
                    if handcap[-1] < ht:
                        handcap.append(ht)

                    handicap = [x for x in handcap if not x.is_integer()]
                except:
                    pass

            market_data = {
                'odds_id' : raw.get('id'),
                'market_option' : raw.get('market_option'),
                'game_market_name' : raw.get('game_market_name') if raw.get('game_market_name') else raw.get('market_type_name'),
                'market_name' : raw.get('market_type_name'),
                'status' : raw.get('status'),
                'lock_bets':raw.get('lock_bets'),
                'market_type_name' : raw.get('market_type_name'),
                'market_type_short_name' : raw.get('market_type_short_name'),
                'handicap_from' : raw.get('handicap_from'),
                'handicap_to' : raw.get('handicap_to'),
                'handicap_value' : raw.get('handicap'),
                'interval' : raw.get('interval'),
                'base_spread' : raw.get('base_spread'),
                'handicap' : False if not handicap else handicap,
                'order_number' : self.order_number
            }

            odds_selection = []

            for st in bet_selection_type:
                selection_type_name = st.bet_selection_type_details.name.lower()
                odds_selection.append(selection_type_name)

                if selection_type_name in h:
                    total_bets = json.loads(raw.get('total_bets_home'))

                if selection_type_name in a:
                    total_bets = json.loads(raw.get('total_bets_away'))

                if selection_type_name in d:
                    total_bets = json.loads(raw.get('total_bets_draw'))

                try:
                    odds = json.loads(raw.get('odds'))
                    if selection_type_name in odds:
                        market_data.update({
                            selection_type_name : "%.2f" % round(odds[selection_type_name], 2),
                            'total_bets_{}'.format(selection_type_name): self.millify(sum(total_bets)),
                            'number_bets_{}'.format(selection_type_name): len(total_bets)
                        })
                except:
                    market_data.update({
                        'total_bets_draw' : self.millify(sum(total_bets)),
                        'total_bets_draw' : len(total_bets)
                    })

                if selection_type_name == 'home':
                    market_data.update({
                        'total_bets_draw': 0,
                        'number_bets_draw': 0
                })
            market_data.update({'selection' : reversed(sorted(odds_selection)) if bet.short_name.lower() != 'ou' else sorted(odds_selection)})
            odds_data.append(market_data)

        return odds_data

class Odds(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    event = models.ForeignKey(Event, db_index=True, on_delete=models.CASCADE, related_name="odds_event", help_text="Event of the odds")
    game_market_profile = models.ForeignKey('game.GameProfileMarket', db_index=True, null=True, blank=True, on_delete=models.CASCADE, related_name="game_market_profile_odds", help_text="Market of the odds")
    market_type_name = models.CharField(max_length=255, null=True, blank=True, help_text="Market type name.")
    market_type_short_name = models.CharField(max_length=50, null=True, blank=True, help_text="Short name for the market type")
    bet_type = models.ForeignKey('bet.BetType', db_index=True, null=True, blank=True, on_delete=models.CASCADE, related_name="odds_bet_type", help_text="Bet type of the market")
    handicap_from = models.CharField(max_length=5, default=0, db_index=True, help_text="Range handicap from.")
    handicap_to = models.CharField(max_length=5, default=0, db_index=True, help_text="Range handicap to")
    interval = models.CharField(max_length=10, db_index=True, default='NA', choices=INTERVAL_OPTION, help_text="Settlement rule for the bet.")
    game_market_name = models.CharField(max_length=50, null=True, blank=True, help_text="Description of the game profile or profile code.")
    market_option = models.CharField(max_length=10, db_index=True, null=True, blank=True, choices=MARKET_OPTIONS, help_text="Type of market for game profile")
    order_number = models.IntegerField(default=0, null=True, blank=True, help_text="Order number")
    total_bets_home = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
    total_bets_away = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
    total_bets_draw = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
    lock_bets = models.BooleanField(default=True, help_text="Pause and Play event odds.")
    accumulative_home_amount = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, default=0.00)
    accumulative_away_amount = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True, default=0.00)
    odds = JSONField(default=dict, help_text="Set odds for Home/ Away/ Draw.")
    market_link = JSONField(default=dict, help_text="Set grouping for cross market link.")
    handicap = models.CharField(max_length=5, db_index=True, null=True, blank=True, help_text="Range handicap from.")
    bet_selection_won = models.CharField(max_length=10, null=True, blank=True, help_text="Bet selection won.")
    status = models.CharField(default='new', max_length=20, db_index=True, choices=ODDS_STATUS_OPTION, help_text="Status for odds (open, pause, close, keep)")
    settlement_status = models.CharField(default=None, max_length=20, null=True, blank=True, choices=SETTLEMENT_ODDS_OPTION, help_text="Status for odds (open, pause, close, keep)")
    in_play_trigger = models.BooleanField(default=False, help_text="Trigger for in_play.")

    #Optimization
    bet_type_name = models.CharField(max_length=255, db_index=True, null=True, blank=True, help_text="Bet type name for the game")
    bet_category = models.CharField(max_length=2, db_index=True, null=True, blank=True, choices=CATEGORY_OPTIONS, help_text="W=with spread, WO= without spread")
    bet_result_type = models.CharField(default='S',max_length=1, db_index=True, choices=RESULT_TYPE_OPTIONS, help_text="Bet result type.")
    bet_type_selection = JSONField(default=list, help_text="Set odds for Home/ Away/ Draw.", null=True, blank=True)
    base_spread = models.FloatField(default=18.0, null=True, blank=True, help_text="Base Spread")
    manual_base_spread = models.BooleanField(default=False, help_text="Manual Base Spread")
    max_bet_weightage = models.FloatField(default=1.0, null=True, blank=True, help_text="Max Bet Weightage")

    game_type_id = models.IntegerField(null=True, blank=True)
    game_type_name = models.CharField(max_length=255, null=True, blank=True, help_text="Name of participant. ex: Ground Zero")
    market_profile_name = models.CharField(max_length=255, null=True, blank=True, help_text="Market Profile Name")
    market_profile_id = models.IntegerField(null=True, blank=True, help_text="Market Profile Id")
    participant_home_name = models.CharField(max_length=255, null=True, blank=True, help_text="Name of participant. ex: Ground Zero")
    participant_away_name = models.CharField(max_length=255, null=True, blank=True, help_text="Name of participant. ex: Ground Zero")
    competition_stream_url = models.CharField(max_length=255, null=True, blank=True, help_text="Competition stream url")

    def __str__(self):
        return 'ODDS:{} {} vs {}'.format(self.id, self.event.home_participant.name, self.event.away_participant.name)

    def millify(self,n):
        n = float(n)
        millnames = ['','K',' M','B','T']
        millidx = max(0,min(len(millnames)-1,int(math.floor(0 if n == 0 else math.log10(abs(n))/3))))
        return '{:.02f}{}'.format(n/10**(3*millidx),millnames[millidx])

    def euro_odds(self, odds):
        euro_odds = math.floor((1+(1/abs(odds)))*100)/100 if odds < 0 else math.floor((1+odds)*100)/100
        return euro_odds

    def allowed_bet_amount(self, odds_id, selection, multiplier):
        max_bet = self.event.max_bet
        max_payout = self.event.max_payout
        odds = self.odds.get(selection)

        # Calculate based on max payout, what is the max allowed bet amount
        euro_odds = self.euro_odds(odds)
        allowed_bet_amount = round(max_payout / (euro_odds-1), 2)
        allowed_bet_amount = allowed_bet_amount if allowed_bet_amount < max_bet else max_bet

        return round(allowed_bet_amount * multiplier,2)

    @property
    def max_bet_amount(self):
        max_bet = self.event.max_bet

        if self.market_option == 'match':
            # Gets max bet weightage from bet type
            max_bet_weightage = self.bet_type.max_bet_weightage
        else:
            # If market option is map or round, get max bet weightage from general settings
            general_settings = {}
            gs = GameSettings.objects.all()

            for x in gs:
                general_settings.update({x.setting_key: self.convert_to_float_2f(x.setting_value)})

            bet_type_name = self.bet_type_name
            if not bet_type_name:
                bet_type_name = self.bet_type.short_name

            gen_max_bet_weightage = 'map_round_{}'.format(bet_type_name).lower()
            max_bet_weightage = general_settings.get(gen_max_bet_weightage) if general_settings.get(gen_max_bet_weightage) else 0

        max_bet_amount = max_bet * max_bet_weightage
        return max_bet_amount

    @property
    def odds_update(self):
        self.bet_type_name = self.bet_type.short_name
        self.bet_category = self.bet_type.category
        self.bet_result_type = self.bet_type.result_type
        self.bet_type_selection = [row.bet_selection_type_details.name.lower() for row in self.bet_type.bet_selection_type.filter(selected=True)]
        # self.base_spread = self.bet_type.base_spread
        # self.max_bet_weightage = self.bet_type.max_bet_weightage
        return self.save()

    @property
    def odds_handicap(self):
        if self.bet_type.allow_handicap and self.handicap is not None:
            odds_handicap = {}

            h = ['home', 'odd', 'over', 'yes']
            a = ['away', 'even', 'under', 'no']
            d = ['draw']

            for j, i in enumerate(self.odds):
                if i in h:
                    odds_handicap.update({i : str(float(self.handicap)) if float(self.handicap) > 0 else str(float(self.handicap)) })
                elif i in a:
                    odds_handicap.update({i : str(-float(self.handicap)) if float(self.handicap) > 0 else abs(float(self.handicap)) })

            return odds_handicap
        return False

    @property
    def odds_socket(self):
        url = settings.SOCKET_URL
        gameclient = {
            'room' : 'gameclient',
            'event': 'gameclient-socket'
        }

        gameclient_data = {
                'handicap' : self.handicap,
                'market_option' : self.market_option,
                'odds_id' : self.id,
                'status' : self.status,
                'max_bet_amount' : self.max_bet_amount
        }

        fe_data = {
            'handicap' : self.bet_type.allow_handicap,
            'status' : self.status,
            'market_option' : self.market_option,
            'handicap_value' : self.handicap,
            'odds_id' : self.id,
            'base_spread': self.base_spread,
            'manual_base_spread': self.manual_base_spread,
        }

        h = ['home', 'odd', 'over', 'yes']
        a = ['away', 'even', 'under', 'no']
        d = ['draw']

        # cass_host = settings.DATABASES['cassandra']['HOST']
        # cluster = Cluster([cass_host])
        # session = cluster.connect('esports')

        # for rw in self.odds:
        #   query = """SELECT count(bet_amount) as number_bets, sum(bet_amount) as total_bets_number FROM bets
        #              WHERE odds_id = {} and bet_selection_type='{}' and status >= 'cancelled'
        #              ALLOW FILTERING""".format(self.id, rw)
        #   statement = SimpleStatement(query, fetch_size=10)

        #   total_bets_number = {
        #       'total_bets' : 0,
        #       'number_bets' : 0
        #   }

        #   for row in session.execute(statement):
        #       if row.total_bets_number:
        #           total_bets_number.update({
        #               'total_bets' : row.total_bets_number,
        #               'number_bets' : row.number_bets
        #           })

        #   fe_data.update({
        #       rw : self.odds[rw],
        #       'number_bets_{}'.format(rw): total_bets_number['number_bets'],
        #       'total_bets_{}'.format(rw): self.millify(total_bets_number['total_bets'])
        #   })

        for rw in self.odds:
            if rw in h:
                total_bets = self.total_bets_home
            if rw in a:
                total_bets = self.total_bets_away
            if rw in d:
                total_bets = self.total_bets_draw

            fe_data.update({
                rw : self.odds[rw],
                'number_bets_{}'.format(rw): len(total_bets),
                'total_bets_{}'.format(rw): self.millify(sum(total_bets))
            })

        frontend = {
            'room' : 'odds',
            'event': 'update',
            'data' : [fe_data]
        }

        for i,j in enumerate(self.odds):
            gameclient_data.update({j : self.odds[j] })

        gameclient['data'] = [gameclient_data]
        odds = requests.post(url, json=gameclient)
        odds_push = requests.post(url, json=frontend)

        return fe_data

    @transaction.atomic
    def apply_market_rules(self, obj):
        odds_id = obj.odds_id

        market_lock = Odds.objects.select_for_update().get(id=odds_id.id)
        odds_id = market_lock

        odds = self.convert_to_float_3f(obj.odds)
        bet_amount = self.convert_to_float_2f(obj.bet_amount)
        bet_selection_type = obj.bet_selection_type

        general_settings = {}
        gs = GameSettings.objects.all()
        for x in gs:
            general_settings.update({x.setting_key: self.convert_to_float_2f(x.setting_value)})

        if not odds_id:
            LOGGER.warning('Got an invalid odds_id: %s', odds_id)
            return {'errors': 'The odds_id field is required.'}

        if not odds:
            LOGGER.warning('Got an invalid odds: %s', odds)
            return {'errors': 'The odds field is required.'}

        if not bet_selection_type:
            LOGGER.warning(
                'Got an invalid bet_selection_type: %s', bet_selection_type
            )
            return {'errors': 'The bet_selection_type field is required.'}

        if bet_selection_type not in [k for k in odds_id.odds]:
            LOGGER.warning(
                'Got an invalid bet_selection_type: %s, not in selection',
                bet_selection_type
            )
            return {"errors": "Invalid bet_selection_type."}

        # If market option is map or round, get max bet weightage from general settings
        if odds_id.market_option == 'round' or odds_id.market_option == 'map':
            gen_max_bet_weightage = 'map_round_{}'.format(odds_id.bet_type_name).lower()
            max_bet_weightage = general_settings.get(gen_max_bet_weightage)
        else:
            # Gets max bet weightage from bet type
            max_bet_weightage = odds_id.bet_type.max_bet_weightage
            # print("max_bet_weightage match: {}".format(max_bet_weightage))

        if not max_bet_weightage:
            max_bet_weightage = odds_id.bet_type.max_bet_weightage
            # print("market_option: {}".format(odds_id.market_option))
            # return {'errors': 'Max Bet Weightage for {} is not set.'.format(odds_id.bet_type_name.upper())}

        if odds_id.manual_base_spread:
            # Get base spread from odds. if empty, get from bet type
            base_spread = odds_id.base_spread if odds_id.base_spread else odds_id.bet_type.base_spread
        else:
            base_spread = float(base_spread_range(odds_id.odds))

        max_bet_jump = general_settings.get('max_bet_jump', None)
        auto_pause_percent_trigger = general_settings.get('auto_pause_percent_trigger', None)
        max_bet_amount = odds_id.event.max_bet
        max_payout = odds_id.event.max_payout * max_bet_weightage
        max_bet = max_bet_amount * max_bet_weightage # Max bet per bet type
        spread = base_spread
        jump_trigger = round(max_bet / 10)
        jump_maxbet = round(spread * max_bet_jump)

        # Calculate based on max payout, what is the max allowed bet amount
        euro_odds = self.euro_odds(odds)
        allowed_bet_amount = round(max_payout / (euro_odds-1), 2)


        # If allowed_bet_amount is smaller than max_bet_amount set from event max bet, then the new max_bet_amount is allowed_bet_amount
        # if allowed_bet_amount < max_bet_amount:
        #     LOGGER.info("""
        #             ALLOWED_BET_AMOUNT: {}
        #             MAX_BET_AMOUNT: {}
        #         """.format(allowed_bet_amount, max_bet_amount))
        #     max_bet_amount = allowed_bet_amount

        if not max_bet_amount:
            LOGGER.warning(
                'Got an invalid max_bet_amount 1: %s', max_bet_amount
            )
            return {'errors': 'Max bet amount not found. Please check the settings'}

        if not max_bet_amount:
            LOGGER.warning(
                'Got an invalid max_bet_amount 2: %s', max_bet_amount
            )
            return {'errors': 'Max payout not found. Please check the settings'}

        if not auto_pause_percent_trigger:
            LOGGER.warning(
                'Got an invalid auto_pause_percent_trigger: %s',
                auto_pause_percent_trigger
            )
            return {'errors': 'Auto Pause Percent Trigger not found. Check the general settings'}

        if bet_amount > max_bet:
            LOGGER.info("""
                    最高下注金额是
                    BET_AMOUNT: {}
                    MAX_BET: {}
                """.format(bet_amount, max_bet))
            # return {'errors': 'Max bet amount is {}'.format(max_bet)}
            LOGGER.warning(
                'Got bet_amount > max_bet: %s, %s',
                bet_amount, max_bet
            )
            return {'errors': '最高下注金额是 {}'.format(max_bet)}

        # Check bet amount how many times it triggers
        trigger_times = int(bet_amount / jump_trigger)

        if bet_amount > max_bet_amount:
            print("trace1")
            # return {'errors': 'Maximum bet amount is {}'.format(max_bet_amount)}
            LOGGER.warnng(
                'Got bet_amount > max_bet_amount: %s, %s',
                bet_amount, max_bet_amount
            )
            return {'errors': '最高下注金额是 {}'.format(max_bet_amount)}
            # jump_point = jump_maxbet

        if bet_amount >= jump_trigger:
            print("trace2")
            jump_point = trigger_times
        else:
            print("trace3")
            jump_point = round(bet_amount / jump_trigger)

        auto_pause_amount_trigger = (auto_pause_percent_trigger / 100) * max_bet


        bet_amount_pause = obj.partner_account_data.bet_amount_pause
        if bet_amount_pause:
            if bet_amount >= float(bet_amount_pause):
                odds_id.status = 'pause'

        if bet_amount >= auto_pause_amount_trigger:
            odds_id.status = 'pause'

        if bet_amount >= auto_pause_amount_trigger and bet_amount > max_bet:
            odds_id.status = 'pause'
            jump_point = 1
            if bet_amount >= jump_trigger:
                jump_point = trigger_times
            if bet_amount >= max_bet:
                jump_point = jump_maxbet
            print("trace4")

        if bet_amount >= auto_pause_amount_trigger and bet_amount == max_bet:
            print("trace5")
            odds_id.status = 'pause'
            jump_point = jump_maxbet

        # print("=================================")
        # print("max_bet_amount: {}".format(max_bet_amount))
        # print("max_bet: {}".format(max_bet))
        # print("max_bet_jump: {}".format(max_bet_jump))
        # print("spread: {}".format(spread))
        # print("max_bet_weightage: {}".format(max_bet_weightage))
        # print("max_payout: {}".format(max_payoutf))
        # print("euro_odds: {}".format(euro_odds))
        # print("allowed_bet_amount: {}".format(allowed_bet_amount))
        # print("auto_pause_amount_trigger: {}".format(auto_pause_amount_trigger))
        # print("auto_pause_percent_trigger: {}".format(auto_pause_percent_trigger))
        # print("trigger_times: {}".format(trigger_times))
        # print("jump_point: {}".format(jump_point))
        # print("jump_trigger: {}".format(jump_trigger))
        # print("market_option: {}".format(odds_id.market_option))
        # print("bet_type_name: {}".format(odds_id.bet_type_name))
        # print("=================================")

        datenow = datetime.datetime.now().strftime("%Y-%m-%d")

        for_log = """
        =================================
        -MARKET RULES-
        DATE: {}

        REQUEST:
        odds_id: {}
        bet_amount: {}
        odds: {}

        RESPONSE:
        max_bet_amount: {}
        max_bet: {}
        max_bet_weightage: {}
        max_payout: {}
        euro_odds: {}
        allowed_bet_amount: {}
        auto_pause_amount_trigger: {}
        auto_pause_percent_trigger: {}
        trigger_times: {}
        jump_point: {}
        jump_trigger: {}
        market_option: {}
        bet_type_name: {}
        =================================
        """.format(
                datenow,
                odds_id,
                bet_amount,
                odds,
                max_bet_amount,
                max_bet,
                max_bet_weightage,
                max_payout,
                euro_odds,
                allowed_bet_amount,
                auto_pause_amount_trigger,
                auto_pause_percent_trigger,
                trigger_times,
                jump_point,
                jump_trigger,
                odds_id.market_option,
                odds_id.bet_type_name
            )
        # print(datenow)

        # logging.basicConfig(filename='{}/logs/market_rules_{}.log'.format(settings.BASE_DIR,datenow),level=logging.INFO, format='%(asctime)s %(message)s')
        # logging.info(for_log)
        LOGGER.info(for_log)

        # new_odds = odds - (jump_point/100)
        if 'draw' in odds_id.odds:
            odds_id = self.update_odds_draw(odds_id, odds, bet_selection_type, jump_point, spread)
        else:
            odds_id = self.update_odds(odds_id, odds, bet_selection_type, jump_point, spread)

        home = ['home', 'over', 'odd', 'yes']
        away = ['away', 'under', 'even', 'no']
        draw = ['draw']

        if bet_selection_type in home:
            participant_type = 'home'
            odds_id.total_bets_home.append(bet_amount)

        elif bet_selection_type in away:
            participant_type = 'away'
            odds_id.total_bets_away.append(bet_amount)

        elif bet_selection_type in draw:
            participant_type = 'draw'
            odds_id.total_bets_draw.append(bet_amount)

        try:
            # after all the calculations, save the odds_id
            if market_lock.odds[bet_selection_type] != odds:
                # shouldn't happen now but lets log it just in case
                LOGGER.warning(
                    'Got a different odds for %s: %s vs %s, %s',
                    market_lock.id, market_lock.odds[bet_selection_type], odds,
                    ''.join(traceback.format_stack())
                )
                errors = marketrules.validate_odds(obj, market_lock)
                # return errors
        except Exception as e:
            LOGGER.exception('An error occured while validating odds')
            raise e

        odds_id.save()

        return odds_id

    def update_odds(self, obj, odds, bet_selection_type, jump_point, spread):

        home = ['home', 'over', 'odd', 'yes']
        away = ['away', 'under', 'even', 'no']

        manual_base_spread = obj.manual_base_spread

        if bet_selection_type in home:
            second_bst = away[home.index(bet_selection_type)]

        if bet_selection_type in away:
            second_bst = home[away.index(bet_selection_type)]

        new_odds1 = round(obj.odds[bet_selection_type] - (jump_point/100), 2)
        print(obj.odds)
        print(new_odds1)
        if new_odds1 < 0:
            jp = (jump_point/100) - round((obj.odds[bet_selection_type]) - (-1),2)

            if round((obj.odds[bet_selection_type]) - (-1),2) < (jump_point/100):
                new_odds1 = 1 - jp
            else:
                new_odds1 = round(obj.odds[bet_selection_type] - (jump_point/100), 2)

            # new_odds1 = -(new_odds1+(jump_point/100))

        # print("ODDS: {}".format(odds))
        # new_odds2 = self.convert_to_float_2f(obj.odds[second_bst] + (jump_point/100))

        # if manual_base_spread == false: get range for base spreads
        if not manual_base_spread:
            manual_basespread = base_spread_range(obj.odds)
            obj.base_spread = manual_basespread
            b = float(manual_basespread) / 100
        else:
            b = float(spread) / 100

        h = new_odds1
        new_odds2 = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)

        if new_odds2 < 0:
            if new_odds2 <= -1.00:
                new_odds2 = new_odds2 * new_odds2

        # when odds 0.01 and goes below, it should be fixed at 0.00. That's the lowest it can go. Market will auto close
        # print("(b-(1-h)): {}".format((b-(1-h))))
        # if new_odds1 < 0:
        #   new_odds1 = 0
        #   new_odds2 = 0

        obj.odds[bet_selection_type] = new_odds1
        obj.odds[second_bst] = new_odds2

        if not manual_base_spread:
            manual_basespread = base_spread_range(obj.odds)
            obj.base_spread = manual_basespread

            if odds < 0:
                h = new_odds2
                b = float(manual_basespread) / 100
                new_odds2 = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)
                obj.odds[bet_selection_type] = new_odds2
            else:
                h = new_odds1
                b = float(manual_basespread) / 100
                new_odds2 = round( -1-(b-(1-h)) if (b-(1-h)) < 0 else 1-(b-(1-h)), 2)
                obj.odds[second_bst] = new_odds2

        return obj


    def update_odds_draw(self, obj, odds, bet_selection_type, jump_point, spread):
        '''
        Rules:
            - when bet at home, home will drop, away will goes up
            - when bet at away, away will drop, home will goes up
            - when bet at draw, the odds with the least between home and away will goes up, draw will goes down, the other selection stay
        '''

        home = ['home', 'over', 'odd', 'yes']
        away = ['away', 'under', 'even', 'no']


        if bet_selection_type in home:
            second_bst = away[home.index(bet_selection_type)]

        if bet_selection_type in away:
            second_bst = home[away.index(bet_selection_type)]

        if bet_selection_type == 'draw':
            min_key = min(obj.odds, key=obj.odds.get)
            second_bst = min_key

        new_odds1 = round(obj.odds[bet_selection_type] - (jump_point/100), 2)
        new_odds2 = self.convert_to_float_2f(obj.odds[second_bst] + (jump_point/100))

        # when odds 0.01 and goes below, it should be fixed at 0.00. That's the lowest it can go. Market will auto close
        # if new_odds1 < 0:
        #   new_odds1 = 0
        #   new_odds2 = 0

        obj.odds[bet_selection_type] = new_odds1
        obj.odds[second_bst] = new_odds2
        return obj


    def convert_to_float_2f(self, value):
        return float(math.floor(value* 10 ** 2) / 10 ** 2)


    def convert_to_float_3f(self, value):
        return float(math.floor(value* 10 ** 3) / 10 ** 3)

@receiver(models.signals.post_save, sender=BetType)
def bet_odds_update(sender, instance, created, *args, **kwargs):
    if not created:
        odds = Odds.objects.filter(bet_type=instance)
        bet_selection_type = instance.bet_selection_type.filter(selected=True)

        odds.update(
            bet_type_name=instance.short_name,
            bet_category=instance.category,
            bet_result_type=instance.result_type,
            bet_type_selection=[sel.bet_selection_type_details.name.lower() for sel in bet_selection_type],
            # base_spread=instance.base_spread,
            max_bet_weightage=instance.max_bet_weightage)

@receiver(models.signals.post_save, sender=Odds)
def odds_post_save(sender, instance, created, *args, **kwargs):
    if created:
        odds = Odds.objects.filter(id=instance.id)
        bet_selection_type = instance.bet_type.bet_selection_type.filter(selected=True)

        odds.update(
                bet_type_name=instance.bet_type.short_name,
                bet_category=instance.bet_type.category,
                bet_result_type=instance.bet_type.result_type,
                bet_type_selection=[sel.bet_selection_type_details.name.lower() for sel in bet_selection_type],
                # base_spread=instance.base_spread,
                max_bet_weightage=instance.bet_type.max_bet_weightage)

    if not created:
        if 'status' in instance.changes() or 'handicap' in instance.changes():
            odds_socket = instance.odds_socket
            print(odds_socket)

class ResultProcessing(ChangesMixin, models.Model):
    id = models.AutoField(primary_key=True)
    # odds = models.ForeignKey(Odds, null=True, blank=True, on_delete=models.CASCADE, related_name="resultprocessing_odds", help_text="Odds for the result processing")
    event = models.ForeignKey(Event, db_index=True, unique=True, null=True, blank=True, on_delete=models.CASCADE, related_name="resultprocessing_event", help_text="Event for the result processing")
    result = JSONField(default=list, help_text="Set result processing", null=True, blank=True)
    result_status = models.CharField(default='NR', max_length=10, db_index=True, choices=RESULT_STATUS_OPTION, help_text="Result Status: Resulted/Not Resulted")
    settlement_status = models.CharField(default='Opened', max_length=10, db_index=True, choices=SETTLEMENT_STATUS_OPTION, help_text="Settlement Status: Opened/Processed")

    def __str__(self):
        return '{} vs {}'.format(self.event.home_participant.name, self.event.away_participant.name)

@receiver(models.signals.post_save, sender=ResultProcessing)
def update_scoreline(sender, instance, created, *args, **kwargs):
    if not created:
        odds_event = instance.event.odds_event.filter(market_option='match', bet_type__short_name='WIN').first()

        if odds_event:
            odds_search = next((item for item in instance.result if item["odds_id"] == odds_event.id), False)
            if odds_search:
                instance.event.scoreline = odds_search['value']
                instance.event.save()


