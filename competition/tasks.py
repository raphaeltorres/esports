from __future__ import absolute_import, unicode_literals
from celery.task import Task
from celery.registry import tasks
from datetime import datetime,tzinfo,timedelta
from django.apps import apps
from django.db import close_old_connections
from django.utils import timezone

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

class EventTask(Task):

	def _model(self, model_name):
		close_old_connections()
		return apps.get_model('competition', model_name)

	def run(self, event_id=None, *args, **kwargs):
		# events = self._model('Event').objects.filter(id__in=ids)
		events = self._model('Event').objects.all()
		# now = datetime.now().strftime("%Y%m%d%H%M%S")
		now = timezone.now().strftime("%Y%m%d%H%M%S")

		for row in events.filter(in_play_trigger=False):
			event_date = row.event_date.strftime("%Y%m%d%H%M%S")
			if not row.in_play_trigger:
				if (event_date < now):
					in_play_status = 'pause' if row.in_play else 'closed'
					for odds_event in row.odds_event.all():
						odds_event.status = in_play_status
						odds_event.save()
						socket = odds_event.odds_socket
					row.in_play_trigger = True
					row.save()

		# for res in events.filter(in_play_trigger=True, odds_event__status__in=['closed'], event_closed_date__lte=datetime.now()).distinct():
		for res in events.filter(in_play_trigger=True, odds_event__status__in=['closed'], event_closed_date__lte=timezone.now()).distinct():
			for odds_event in res.odds_event.all():
				odds_event.status = 'resulting'
				odds_event.save()
				socket = odds_event.odds_socket

class EventResultTask(Task):

	def _model(self, model_name):
		return apps.get_model('competition', model_name)

	def socket_notification(self, obj):
		url = 'https://socket.r4espt.com:7001/joinPush'
		game_client =  {
			'room' : 'gameclient', 
			'event': 'gameclient-socket'
		}

		trading = {
			'room' : 'odds', 
			'event': 'update'
		} 

	def run(self, *args, **kwargs):
		events = self._model('Event').objects.filter(in_play_trigger=False).exclude(resultprocessing_event__settlement_status='Processed')
		now = timezone.now().strftime("%Y%m%d%H%M%S")

		for row in events.filter(in_play=False):
			event_date = row.event_date.strftime("%Y%m%d%H%M%S")
			if (event_date < now):
				for odds in row.odds_event.exclude(status='resutling'):
					if (sum(odds.total_bets_home) > 0 or sum(odds.total_bets_away) > 0 or sum(odds.total_bets_draw) > 0) or odds.bet_type.id == 1:
						odds.status = 'resulting'
						odds.in_play_trigger = True
						odds.save()
					else:
						odds.status = 'closed'
						odds.in_play_trigger = True
						odds.save()
				row.in_play_trigger=True
				row.save()

		for in_play_true in events.filter(in_play=True):
			event_date = in_play_true.event_date.strftime("%Y%m%d%H%M%S")
			if (event_date < now):
				for odds in in_play_true.odds_event.exclude(status='resutling'):
					odds.status = 'pause'
					odds.in_play_trigger = True
					odds.save()
				in_play_true.in_play_trigger=True
				in_play_true.save()

class CompetitionTask(Task):

	def run(self, *args, **kwargs):
		print('asdadsasa')