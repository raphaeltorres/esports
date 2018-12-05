from django.core.management.base import BaseCommand, CommandError
from cass.models import *
from competition.models import *

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.settlement_status()

    def settlement_status(self):
        self.stdout.write('=======Settlement Status Update=======')

        settled_bets = BetPlacement.objects.filter(status='settled')
        odds_ids = []

        for row in settled_bets:
        	if row.odds_id not in odds_ids:
        		odds_ids.append(row.odds_id)


        for odds in odds_ids:
            Odds.objects.filter(pk__in=odds).update(settlement_status='settled')
            
        self.stdout.write('=======Settlement Status Success=======')