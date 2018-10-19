from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from partner.models import *
from transaction.models import *
from cass.models import *
import json

class Command(BaseCommand):

    def handle(self, *args, **options):
        self.partner_account_audit()

    def partner_account_audit(self):
        self.stdout.write('=======Partner Account Audit=======')

        json_file = []

        for row in PartnerAccount.objects.filter(partner_account=1):
            transaction = row.transaction_partner_account.exclude(transaction_type__in=['unsettle'])

            member_win = BetPlacement.objects.filter(member_code=row.member_code, result='win').allow_filtering()
            member_loss = BetPlacement.objects.filter(member_code=row.member_code, result='win').allow_filtering()

            earnings = []
            deposit = []
            withdraw = []
            bets = []
            cancel = []

            for trn in transaction:
                if trn.transaction_type == 'deposit':
                    deposit.append(trn.amount)
                elif trn.transaction_type == 'withdraw':
                    withdraw.append(trn.amount)
                elif trn.transaction_type == 'win' or trn.transaction_type == 'draw':
                    earnings.append(trn.amount)
                elif trn.transaction_type == 'cancel':
                    bets.append(trn.amount)
                elif trn.transaction_type == 'bet':
                    bets.append(trn.amount)

            computed_amount = round((sum(earnings) + sum(deposit) + sum(cancel)) - (sum(withdraw) + sum(bets)),2)
            current_balance = round(row.wallet_balance,2)

            if computed_amount != current_balance:
                print('{}: [{}:{}]'.format(row.member_code, current_balance ,computed_amount))
                json_file.append({
                    'member_code' : row.member_code,
                    'computed_amount' : computed_amount,
                    'current_balance' : current_balance,
                    'total_deposit' : sum(deposit),
                    'total_withdrawal' : round((sum(withdraw) + sum(bets)),2),
                    'total_win_loss' : sum(member_win.values_list('bet_amount', flat=True))  + sum(member_loss.values_list('bet_amount', flat=True)),
                    'total_cancelled' : sum(cancel)
                })

        with open('partner_account_balance.json', 'w') as outfile:
            json.dump(json_file, outfile)

        self.stdout.write('=======Partner Account Audit=======')