from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from cass.models import *

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.odds_update()

    def odds_update(self):
        self.stdout.write('=======Bets Update=======')

        for row in BetBack.objects.filter(partner_code='E8007'):
        	back = BetPlacement()
        	back.id = row.id
        	back.ip_address = row.ip_address
        	back.country = row.country
        	back.event_name= row.event_name
        	back.competition_name = row.competition_name
        	back.game_type_name = row.game_type_name
        	back.partner_name = row.partner_name
        	back.game_market_name = row.game_market_name
        	back.competition_short_name = row.competition_short_name
        	back.partner_code = row.partner_code
        	back.member_code = row.member_code
        	back.partner_id = row.partner_id
        	back.game_type_id= row.game_type_id
        	back.date_created = row.date_created
        	back.account_category_color_code = row.account_category_color_code
        	back.account_category_name = row.account_category_name
        	back.bet_amount = row.bet_amount
        	back.bet_selection_type = row.bet_selection_type
        	back.created_at = row.created_at
        	back.currency = row.currency
        	back.event_id = row.event_id
        	back.exchange_rate = row.exchange_rate
        	back.handicap = row.handicap
        	back.member_remarks = row.member_remarks
        	back.member_status = row.member_status
        	back.odds = row.odds
        	back.odds_id = row.odds_id
        	back.odds_style = row.odds_style
        	back.other_odds = row.other_odds
        	back.partner_account = row.partner_account
        	back.result = row.result
        	back.settlement_date_created = row.settlement_date_created
        	back.status = row.status
        	back.winnings = row.winnings
        	back.save()
        	print(row.id)

        self.stdout.write('=======Bets Success=======')