from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from cass.models import *
from competition.models import *
from datetime import datetime

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.total_number_update()

    def total_number_update(self):
        self.stdout.write('=======Ticket Type Patch=======')
        event_ids = [row.event_id for row in BetPlacement.objects.all().limit(None)]
        events = Event.objects.filter(pk__in=list(set(event_ids)))

        event = []

        for ev in events:
            event.append({
                'event_id' : ev.id,
                'event_date' : ev.event_date
            })

        for row in BetPlacement.objects.all().limit(None):
            event_search = next((item for item in event if item["event_id"] == row.event_id), False)
            event_date = event_search['event_date'].strftime('%Y%m%d%H%M%S')
            bet_date = row.date_created
            bet_date = bet_date.strftime('%Y%m%d%H%M%S')

            ticket_type = "live" if bet_date <= event_date else "db"

            row.ticket_type = ticket_type
            row.event_datetime = event_search['event_date']
            row.save()

            print('{}-{}-{}'.format(ticket_type, row.event_id, event_date))

        self.stdout.write('=======Ticket Type Patch Success=======')