from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from cass.models import *

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.odds_update()

    def odds_update(self):
        self.stdout.write('=======Bets Update=======')

        for row in bets = BetPlacement.objects.filter(partner_code='E8007'):
            print(row.id)
            
        self.stdout.write('=======Bets Success=======')