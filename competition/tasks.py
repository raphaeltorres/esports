from __future__ import absolute_import, unicode_literals
from celery.task import Task
from celery.registry import tasks
from datetime import datetime,tzinfo,timedelta
from django.apps import apps
from django.db import close_old_connections
from django.conf import settings
from django.utils import timezone
import requests , datetime, pytz, logging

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

class EventResultTask(Task):

	def _model(self, model_name):
		return apps.get_model('competition', model_name)

	def socket_notification(self, ids):
		odds =  self._model('Odds').objects.filter(id__in=ids)

		url = settings.SOCKET_URL
		game_client =  {'room' : 'gameclient', 'event': 'gameclient-socket', 'data' : [] }
		trading = {'room' : 'odds', 'event': 'update','data' : [] }

		if odds:
			for row in odds:
			
				gc_data = {
					'handicap' : row.handicap,
					'market_option' : row.market_option,
					'odds_id' : row.id,
					'status' : row.status,
					'max_bet_amount' : row.max_bet_amount
				}

				trading_data ={
					'handicap' : row.bet_type.allow_handicap,
					'status' : row.status,
					'market_option' : row.market_option,
					'handicap_value' : row.handicap,
					'odds_id' : row.id
				}

				for i,j in enumerate(row.odds):
					gc_data.update({j : row.odds[j] })
					trading_data.update({j : row.odds[j] })
				
				game_client['data'].append(gc_data)
				trading['data'].append(trading_data)

			game_client_socket = requests.post(url, json=game_client)
			trading_socket = requests.post(url, json=trading)
			now = timezone.now()

			for_log = """
					=================================
					event_id: {}
					datetime: {}
					socket_response: 
					{}
					=================================
					""".format(odds.first().event.id, trading_socket.json(), now.strftime("%Y%m%d%H%M%S"))
			
			datenow = now.strftime("%Y-%m-%d")
			logging.basicConfig(filename='{}/logs/in_play_{}.log'.format(settings.BASE_DIR,datenow),level=logging.INFO, format='%(asctime)s %(message)s')
			logging.info(for_log)
			
			print(game_client_socket.json())
			print(trading_socket.json())

	def run(self, *args, **kwargs):
		events = self._model('Event').objects.filter(status=True,in_play_trigger=False).exclude(resultprocessing_event__settlement_status='Processed')
		now = timezone.now().strftime("%Y%m%d%H%M%S")

		for row in events:
			event_date = row.event_date.strftime("%Y%m%d%H%M%S")
			if (event_date < now):
				resulting = []
				closed = []

				event_odds = row.odds_event.exclude(status='resulting')

				match_market = [rw.id for rw in event_odds.filter(market_option='match')]
				for odds in event_odds.exclude(market_option='match'):
					if (sum(odds.total_bets_home) > 0 or sum(odds.total_bets_away) > 0 or sum(odds.total_bets_draw) > 0) or odds.bet_type.id == 1:
						resulting.append(odds.id)
					else:
						closed.append(odds.id)
				
				event_odds.filter(id__in=[*resulting, *match_market]).update(status='resulting',in_play_trigger=True)
				event_odds.filter(id__in=closed).update(status='closed',in_play_trigger=True)
				row.in_play_trigger=True
				row.save()
				self.socket_notification([*resulting, *match_market, *closed])

		# for in_play_true in events.filter(in_play=True):
		# 	event_date = in_play_true.event_date.strftime("%Y%m%d%H%M%S")
		# 	if (event_date < now):
				
		# 		pause = [odds.id for odds in in_play_true.odds_event.filter(status='open')]
		# 		# match_market = [rw.id for rw in  in_play_true.odds_event.filter(market_option='match')]

		# 		in_play_true.odds_event.filter(id__in=pause).update(status='pause', in_play_trigger=True)
		# 		# in_play_true.odds_event.filter(id__in=match_market).update(status='resulting', in_play_trigger=True)
		# 		in_play_true.in_play_trigger=True
		# 		in_play_true.save()
		# 		self.socket_notification(pause)

class EventTask(Task):
	def run(self, *args, **kwargs):
		print('asdadsasa')
				
class CompetitionTask(Task):

	def run(self, *args, **kwargs):
		print('asdadsasa')