from __future__ import absolute_import, unicode_literals
from celery.task import Task
from celery.registry import tasks
from datetime import datetime,tzinfo,timedelta
from django.apps import apps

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
		return apps.get_model('competition', model_name)

	def run(self, ids, *args, **kwargs):
		events = self._model('Event').objects.filter(id__in=ids)
		GMT = Zone(8,False,'GMT')
		now = datetime.now(GMT).strftime("%Y%m%d%H%M%S")

		for row in events.filter(in_play_trigger=False):
			event_date = row.event_date.strftime("%Y%m%d%H%M%S")

			if not row.in_play_trigger:
				if (event_date < now):
					in_play_status = 'pause' if row.in_play else 'closed'
					print(in_play_status)
					row.odds_event.all().update(status=in_play_status)
					row.in_play_trigger = True
					row.save()

		for res in events.filter(in_play_trigger=True, odds_event__status__in=['closed']).distinct():
			event_closed_date = res.event_closed_date.strftime("%Y%m%d%H%M%S")

			for odds_event in res.odds_event.all():
				odds_event.status = 'resulting'
				odds_event.save()
				socket = odds_event.odds_socket