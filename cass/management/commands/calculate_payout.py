from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from cass.models import *

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.fix_wrong_payout()

    def fix_wrong_payout(self):
        self.stdout.write('=======Calculate Payout Update=======')

        for row in BetPlacement.objects.all():
            odds = round(row.odds,2)
            euro_odds = round(row.euro_odds,2)

            winnings = round(float(row.bet_amount * euro_odds),2)
            print(winnings, euro_odds, row.bet_amount)
            row.winnings = winnings
            row.other_odds = euro_odds
            row.save()

        self.stdout.write('=======Calculate Payout Success=======')