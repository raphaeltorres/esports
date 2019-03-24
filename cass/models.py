from typing import Optional
import datetime
import json
import math
import re
import time
import uuid

from django.utils import timezone
from cassandra.cqlengine import columns
from django_cassandra_engine.models import DjangoCassandraModel
from cassandra.util import datetime_from_uuid1, uuid_from_time
from cassandra.util import uuid_from_time, datetime_from_uuid1
from django.db import transaction
from django.db.models.options import Options
from django_currentuser.db.models import CurrentUserField

from cass.utils import generate_bet_id
from partner.models import PartnerAccount
from transaction.models import *
from .exceptions import InsufficientWalletBalance

BET_OPTION_STATUS = (
    ('confirmed','confirmed'),
    ('cancelled','cancelled'),
    ('settled','settled')
)


class CassAuditLogs(DjangoCassandraModel):
    __table_name__ = 'audit_logs'

    id = columns.UUID(primary_key=True, default=uuid.uuid4)
    activity = columns.Text(required=True, max_length=200)
    activity_type = columns.Text(required=False, max_length=50)
    activity_data = columns.Text(required=False)
    user = columns.Text(required=False)
    date_created = columns.DateTime(default=datetime.datetime.now(), primary_key=True, index=True, clustering_order="DESC")

    class Meta:
        get_pk_field = 'id'

    def esport_audit_logs(name, action, activity, activity_type, activity_data, username):
        audit = CassAuditLogs()
        audit.activity = '{} {} {}'.format(action, activity, name)
        audit.activity_type = activity_type
        audit.activity_data = json.dumps(activity_data)
        audit.user = username
        audit.date_created = datetime.datetime.now()
        audit.save()

        return audit

class CassAuditChanges(DjangoCassandraModel):
    __table_name__ = 'audit_changes'

    id = columns.UUID(primary_key=True, default=uuid.uuid4)
    audit_id = columns.UUID(required=True, primary_key=True, index=True, clustering_order="ASC")
    field_name = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
    old_value = columns.Text(required=False)
    new_value = columns.Text(required=False)
    date_created = columns.DateTime(default=datetime.datetime.now(), primary_key=True, index=True, clustering_order="DESC")

    class Meta:
        get_pk_field = 'id'

    def data_changes(audit_id, field_name, old_value, new_value):
        audit_changes = CassAuditChanges(
            audit_id=audit_id,
            field_name=field_name,
            old_value=str(old_value),
            new_value=str(new_value))

        audit_changes.save()

        return audit_changes

class BetBack(DjangoCassandraModel):
    __table_name__ = 'bets_back'

    id = columns.UUID(primary_key=True, default=uuid.uuid4)
    bet_selection_type = columns.Text(required=True)
    ip_address = columns.Text(required=True, primary_key=True, clustering_order="ASC")
    country = columns.Text(required=True, max_length=2, primary_key=True, clustering_order="ASC")
    bet_amount = columns.Float(required=True)
    odds = columns.Float(required=True)

    other_odds = columns.Float(required=False)
    exchange_rate = columns.Float(required=False, default=1)
    odds_style = columns.Text(required=False, default="euro")

    event_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
    competition_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
    game_type_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
    partner_name = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
    game_market_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
    competition_short_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")

    partner_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
    member_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
    member_remarks = columns.Text(required=False)
    account_category_name = columns.Text(required=False)
    account_category_color_code = columns.Text(required=False)

    result = columns.Text(required=False)
    currency = columns.Text(required=False, default="RMB")
    winnings = columns.Float(required=True)

    partner_account = columns.Integer(index=True)
    odds_id = columns.Integer(required=True, index=True)
    partner_id = columns.Integer(primary_key=True, index=True)
    game_type_id = columns.Integer(primary_key=True, index=True)
    event_id = columns.Integer(required=True, index=True)

    member_status = columns.Text(required=False)
    handicap = columns.Float(required=False)
    status = columns.Text(required=True, index=True)
    settlement_date_created = columns.DateTime()
    date_created  = columns.DateTime(default=datetime.datetime.now(), primary_key=True, index=True, clustering_order="DESC")
    created_at = columns.TimeUUID(default=uuid_from_time(time.time()+28800))

    class Meta:
        get_pk_field = 'id'


class BetsTotalNumber(DjangoCassandraModel):
    __table_name__ = 'bets_total_number'

    id = columns.UUID(primary_key=True, default=uuid.uuid4)
    odds_id = columns.Integer(required=True, index=True)
    bet_selection_type = columns.Text(required=True)
    total_bets = columns.Float(required=False, default=0)
    numbers_bets = columns.Float(required=False, default=0)

    class Meta:
        get_pk_field = 'id'

    def update_totals(self, bet_amount):
        self.total_bets = self.total_bets + bet_amount
        self.numbers_bets = self.numbers_bets + 1
        self.save()

    def deduct_totals(self, bet_amount):
        self.total_bets = self.total_bets - bet_amount
        self.numbers_bets = self.numbers_bets - 1
        self.save()


class BetPlacement(DjangoCassandraModel):
    __table_name__ = 'bets'

    id = columns.Text(primary_key=True)
    bet_selection_type = columns.Text(required=True)
    bet_amount = columns.Float(required=True)
    bet_result_type = columns.Text(required=False)
    ip_address = columns.Text(required=True, primary_key=True, clustering_order="ASC")
    country = columns.Text(required=True, max_length=2, primary_key=True, clustering_order="ASC")
    odds = columns.Float(required=True)

    other_odds = columns.Float(required=False)
    exchange_rate = columns.Float(required=False, default=1)
    odds_style = columns.Text(required=False, default="euro")

    event_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
    competition_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
    game_type_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
    partner_name = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
    game_market_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")
    competition_short_name = columns.Text(required=False, primary_key=True, index=True, clustering_order="ASC")

    event_id = columns.Integer(required=True, index=True)
    event_datetime = columns.DateTime()
    ticket_type = columns.Text(required=False)

    partner_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
    member_code = columns.Text(required=True, primary_key=True, index=True, clustering_order="ASC")
    member_remarks = columns.Text(required=False)
    account_category_name = columns.Text(required=False)
    account_category_color_code = columns.Text(required=False)

    result = columns.Text(required=False)
    currency = columns.Text(required=False, default="RMB")
    winnings = columns.Float(required=True)

    partner_account = columns.Integer(index=True)
    odds_id = columns.Integer(required=True, index=True)
    partner_id = columns.Integer(primary_key=True, index=True)
    game_type_id = columns.Integer(primary_key=True, index=True)
    event_id = columns.Integer(required=True, index=True)
    combo_bet_id = columns.Text(required=False, index=True)

    member_status = columns.Text(required=False)
    handicap = columns.Float(required=False)
    status = columns.Text(required=True, index=True)
    virtual = columns.Boolean(required=False, index=False, default=False)
    combo_status = columns.Boolean(required=False, index=True, default=False)
    combo_bet_status = columns.Integer(required=False, default=0)
    cancel_date = columns.DateTime()
    cancel_reason = columns.Text(required=False)
    market_option = columns.Text(required=False)
    settlement_date_created = columns.DateTime()
    date_created = columns.DateTime(
        default=timezone.now, primary_key=True,
        index=True, clustering_order="DESC"
    )
    created_at = columns.TimeUUID(default=uuid_from_time(time.time()+28800))

    __original_status = None

    class Meta:
        get_pk_field = 'id'

    @property
    def euro_odds(self):
        euro = (1+(math.floor(1/abs(self.odds)*100)/100)) if self.odds < 0 else (1+self.odds)
        return euro

    @property
    def potential_winning(self, other_odds):
        potential_winning = 0

        potential_winning = math.floor(float(self.bet_amount) * float(self.other_odds))*100/100

        return potential_winning

    @property
    def result_status(self) -> Optional[str]:
        if self.status == 'settled':
            return self.result.upper() if self.result else None
        elif self.status == 'cancelled':
            return self.status.upper()
        return None

    @property
    def earnings(self) -> Optional[float]:
        return (
            None
            if not self.result
            else (
                round(self.winnings, 2)
                if self.result == 'win'
                else (self.bet_amount*-1)
            )
        )


    def return_balance(self, odds):
        with transaction.atomic():
            partner_account = PartnerAccount.objects.select_for_update().get(pk=self.partner_account)
            cancel_transaction_exist = Transaction.objects.filter(reference_no=self.id, transaction_type='cancel')

            if cancel_transaction_exist.count() == 0:

                trans = Transaction.objects.create(**{
                    'operator_id' : partner_account.partner_account.id,
                    'member' : partner_account,
                    'transaction_type' : 'cancel',
                    'description' : 'Cancel Bet',
                    'currency' : 'RMB',
                    'amount' : self.bet_amount,
                    'reference_no' : self.id,
                    'odd' : odds
                })

                balance = Balance.objects.create(**{
                    "transaction_id": trans,
                    "member": partner_account,
                    "operator_id": partner_account.partner_account.id,
                    "currency": 'RMB',
                    "balance": self.bet_amount})

            print('return cancelled bets')

    def deduct_wallet(self, partner_account, odds):
        with transaction.atomic():
            account = PartnerAccount.objects.select_for_update().get(
                id=partner_account.id
            )

            wallet_balance = account.wallet_balance
            if wallet_balance < self.bet_amount:
                raise InsufficientWalletBalance(
                    "partner_account_id #{0} is betting more than "
                    "it's balance. Bet={1}, Balance={2}".format(
                        account.id,
                        self.bet_amount,
                        wallet_balance
                    )
                )

            trans = Transaction.objects.create(**{
                'operator_id' : partner_account.partner_account.id,
                'member' : partner_account,
                'transaction_type' : 'bet',
                'description' : 'Bet placement',
                'currency' : 'RMB',
                'amount' : self.bet_amount,
                'reference_no' : self.id,
                'odd' : odds
            })

            balance = Balance.objects.create(** {
                "transaction_id": trans,
                "member": partner_account,
                "operator_id": partner_account.partner_account.id,
                "currency": 'RMB',
                "balance": self.bet_amount * -1})

            print('deduct_post_save')

    def __init__(self, *args, **kwargs):
        super(BetPlacement, self).__init__(*args, **kwargs)
        self.__original_status = self.status

    def save(self, *args, **kwargs):
        if not self.date_created:
            self.date_created = timezone.now()
        if not self.id:
            self.generate_id()

        super().save(*args, **kwargs)
        self.__original_status = self.status

    def generate_id(self) -> None:
        new_id = None
        while not new_id:
            new_id = generate_bet_id(self.partner_account, self.date_created)
            new_id = (
                new_id
                if BetPlacement.objects.filter(id=new_id).count() == 0
                else None
            )
        self.id = new_id


class ComboBets(DjangoCassandraModel):
    __table_name__ = 'combo_bets'

    id = columns.Text(primary_key=True)
    combo_odds = columns.Float(required=False)
    combo_amount = columns.Float(required=False)

    result = columns.Text(required=False)
    currency = columns.Text(required=False, default="RMB")
    winnings = columns.Float(required=False)

    status = columns.Text(required=True, index=True, default=False)
    cancel_date = columns.DateTime()
    settlement_date_created = columns.DateTime()
    date_created = columns.DateTime(
        default=timezone.now, primary_key=True,
        index=True, clustering_order="DESC"
    )
    created_at = columns.TimeUUID(default=uuid_from_time(time.time()+28800))

    partner_account = columns.Integer(required=False, index=True)

    @property
    def ticket_type(self) -> str:
        if BetPlacement.objects.filter(
            combo_bet_id=self.id, ticket_type='live'
        ).allow_filtering().count():
            return 'live'
        return 'db'

    class Meta:
        get_pk_field = 'id'

    def save(self, *args, **kwargs) -> None:
        if not self.date_created:
            self.date_created = timezone.now()
        if not self.id:
            self.generate_id(self.partner_account, self.date_created)
        super().save(*args, **kwargs)

    def generate_id(self) -> None:
        self.id = generate_bet_id(self.partner_account, self.date_created)

    def cancel_combo_bet(self, partner_account):
        with transaction.atomic():
            trans = Transaction.objects.create(**{
                'operator_id' : partner_account.partner_account.id,
                'member' : partner_account,
                'transaction_type' : 'cancel',
                'description' : 'Cancel Bet',
                'currency' : 'RMB',
                'amount' : self.combo_amount,
                'reference_no' : self.id,
            })

            balance = Balance.objects.create(**{
                "transaction_id": trans,
                "member": partner_account,
                "operator_id": partner_account.partner_account.id,
                "currency": 'RMB',
                "balance": self.combo_amount})

        print('return cancelled bets')

    def deduct_wallet(self, partner_account_id):
        with transaction.atomic():
            account = PartnerAccount.objects.select_for_update().get(
                id=partner_account_id
            )

            wallet_balance = account.wallet_balance
            if wallet_balance < self.combo_amount:
                raise InsufficientWalletBalance(
                    "partner_account_id #{0} is betting more than "
                    "it's balance. Bet={1}, Balance={2}".format(
                        account.id,
                        self.combo_amount,
                        wallet_balance
                    )
                )

            trans = Transaction.objects.create(**{
                'operator_id' : account.partner_account.id,
                'member' : account,
                'transaction_type' : 'bet',
                'description' : 'Combo bet placement',
                'currency' : 'RMB',
                'amount' : self.combo_amount,
                'reference_no' : self.id
            })

            balance = Balance.objects.create(** {
                "transaction_id": trans,
                "member": account,
                "operator_id": account.partner_account.id,
                "currency": 'RMB',
                "balance": self.combo_amount * -1})

    def refresh_combo(self) -> None:
        queryset = BetPlacement.objects.filter(combo_bet_id=self.id)
        queryset = queryset.allow_filtering().values_list(
            'status', 'result', 'other_odds'
        )

        combo_odds = 1
        for values in queryset:
            if values[0] == 'cancelled':
                continue
            if values[1] == 'draw':
                continue
            combo_odds *= round(values[2], 2)

        self.combo_odds = math.floor(combo_odds*100)/100
        self.winnings = self.combo_amount * self.combo_odds
