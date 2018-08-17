from __future__ import absolute_import, unicode_literals
from celery.task import Task
from celery.registry import tasks
from datetime import datetime,tzinfo,timedelta
from django.apps import apps

class EventTask(Task):

	def _model(self, model_name):
		return apps.get_model('competition', model_name)

	def run(self, *args, **kwargs):
		# events = self._model('Event').objects.filter(id__in=ids)
		events = self._model('Event').objects.all()
		now = datetime.now().strftime("%Y%m%d%H%M%S")

		for row in events.filter(in_play_trigger=False):
			event_date = row.event_date.strftime("%Y%m%d%H%M%S")

			if not row.in_play_trigger:
				if (event_date < now):
					in_play_status = 'pause' if row.in_play else 'closed'
					for odds_event in res.odds_event.all():
						odds_event.status = in_play_status
						odds_event.save()
						socket = odds_event.odds_socket

		for res in events.filter(in_play_trigger=True, odds_event__status__in=['closed']).distinct():
			event_closed_date = res.event_closed_date.strftime("%Y%m%d%H%M%S")
			if (event_closed_date < now):
				# res.odds_event.all().update(status='resulting')
				for odds_event in res.odds_event.all():
					odds_event.status = 'resulting'
					odds_event.save()
					socket = odds_event.odds_socket

class CompetitionTask(Task):

	def run(self, *args, **kwargs):
		print('asdadsasa')