from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from competition.models import *

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.settlement_status()

    def settlement_status(self):
        self.stdout.write('=======Settlement Status Update=======')

        cursor = connection.cursor()
        cursor.execute("SELECT * FROM competition_resultprocessing WHERE settlement_status = 'Processed'")
        desc = cursor.description
        for row in cursor.fetchall():
            raw = dict(zip([col[0] for col in desc], row))
            event_id = raw.get('event_id')
            Odds.objects.filter(event=event_id).exclude(bet_selection_won__isnull=True).update(settlement_status='settled')
            Odds.objects.filter(event=event_id,bet_selection_won__isnull=True).update(settlement_status=None)
            print('Event : {} has been settled.'.format(event_id))

        self.stdout.write('=======Settlement Status Success=======')