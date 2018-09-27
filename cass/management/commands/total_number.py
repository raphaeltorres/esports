from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from cass.models import *

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.total_number_update()

    def total_number_update(self):
        self.stdout.write('=======Bets Update=======')

        for row in BetPlacement.objects.filter(status='confirmed').allow_filtering():
            total_number = BetsTotalNumber.objects.filter(odds_id=row.odds_id, bet_selection_type=row.bet_selection_type).allow_filtering()
            print('odds_id: {}, bet_selection: {}'.format(row.odds_id, row.bet_selection_type))
            if not total_number:
                bet_total_number = BetsTotalNumber()
                bet_total_number.odds_id = row.odds_id
                bet_total_number.bet_selection_type = row.bet_selection_type
                bet_total_number.total_bets = row.bet_amount
                bet_total_number.numbers_bets = 1
                bet_total_number.save()
            else:
                obj = total_number.first()
                obj.update_totals(row.bet_amount)
        self.stdout.write('=======Bets Success=======')