from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from cass.models import *
from competition.models import *
from datetime import datetime
from django.db import connection

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.scoreline_analysis()

    def scoreline_analysis(self):
        self.stdout.write('=======Bet Result Type Patch=======')

        odds_ids = []
        market_option = {}

        with connection.cursor() as cursor:
            sql = """SELECT * FROM competition_odds"""
            cursor.execute(sql)
            desc = cursor.description
            data = cursor.fetchall()
        
        for row in data:
            raw = dict(zip([col[0] for col in desc], row))
            odds_id = raw.get('id')
            market_opt = raw.get('market_option')

            print(odds_id)
            if odds_id not in odds_ids:
                odds_ids.append(odds_id)

            if market_opt not in market_option:
                market_option[market_opt] = []
            market_option[market_opt].append(odds_id)

        # with connection.cursor() as cursor:
        #     sql = """SELECT * FROM competition_odds"""
        #     cursor.execute(sql)
        #     desc = cursor.description
        #     data = cursor.fetchall()
    
        #     for row in data:
        #         raw = dict(zip([col[0] for col in desc], row))
        #         odds_id = raw.get('id')
        #         market_opt = raw.get('market_option')

        #         if market_opt not in market_option:
        #             market_option[market_opt] = []
        #         market_option[market_opt].append(odds_id)

        for bt in BetPlacement.objects.all().limit(None):
            if bt.odds_id in odds_ids:
                bt.bet_result_type = 'P'
            else:
                bt.bet_result_type = 'S'
    
            if bt.odds_id in market_option['match']:
                bt.market_option = 'match'
            
            elif bt.odds_id in market_option['map']:
                bt.market_option = 'map'
            
            elif bt.odds_id in market_option['round']:
                bt.market_option = 'round'
                
        self.stdout.write('=======Bet Result Type Patch Success=======')