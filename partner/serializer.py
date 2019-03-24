import requests, re
from math import floor
from django.core.exceptions import ObjectDoesNotExist
from django.db.models.functions import Lower
from rest_framework import serializers
from .models import *
from role.models import *
from competition.models import Odds

from bet.models import BetSelectionTypeDetail
from competition.models import ResultProcessing, Odds
from esports.geoip import EsportsGeoIP
from cass.models import BetPlacement, ComboBets, BetsTotalNumber, CassAuditLogs, CassAuditChanges
from datetime import datetime,tzinfo,timedelta

import logging, datetime
from django.conf import settings
from django.utils import timezone
from django.db import transaction
from esports.utils import socket_notification


LOGGER = logging.getLogger(__name__)


class MemberAccountSerializer(serializers.ModelSerializer):

    class Meta:
        model = PartnerAccount
        fields = ('id','partner_account','category','remarks','member_code','status','account_bets','token')

    def create(self, validated_data):
        partner_account = PartnerAccount.objects.create(**validated_data)

        return partner_account

    def to_representation(self, obj):
        return { 'token' : obj.token }

class PartnerTokenSerializer(serializers.ModelSerializer):

    class Meta:
        model = PartnerToken
        fields = ('id', 'partner_account', 'token', 'date_created')

class PartnerAccountSettingSerializer(serializers.ModelSerializer):
    max_stake = serializers.FloatField(required=False, default=0)
    max_bet_event = serializers.FloatField(required=False, default=0)
    max_stake_combo = serializers.FloatField(required=False, default=0)
    max_bet_combo_event = serializers.FloatField(required=False, default=0)
    percentage = serializers.FloatField(required=False, default=0)

    class Meta:
        model = PartnerAccountSetting
        fields = ('id', 'partner_account', 'currency', 'max_stake', 'max_bet_event', 'max_stake_combo', 'max_bet_combo_event', 'company_bet_factor', 'percentage', 'status')

    def to_representation(self, obj):
        return {
            'partner_account_id' : obj.partner_account.id,
            'balance' : obj.partner_account.wallet_balance,
            'currency' : obj.currency.currency_code,
            'max_stake' : obj.max_stake,
            'max_bet_event' : obj.max_bet_event,
            'max_stake_combo' : obj.max_stake_combo,
            'max_bet_combo_event' : obj.max_bet_combo_event,
            'company_bet_factor' : obj.company_bet_factor,
            'percentage' : obj.percentage,
            'status' : obj.status
        }

class AccountCategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = AccountCategory
        fields = ('id','category_name','color_code', 'multiplier')

    def create(self, validated_data):
        category = AccountCategory.objects.create(**validated_data)

        audit = AuditLogs.esport_audit_logs(category.category_name, 'Create', 'AccountCategory', 'AccountCategory', validated_data)

        return category

    def update(self, instance, validated_data):
        instance.category_name = validated_data.get('category_name', instance.category_name)
        instance.color_code = validated_data.get('color_code', instance.color_code)
        instance.multiplier = validated_data.get('multiplier', instance.multiplier)

        audit = AuditLogs.esport_audit_logs(instance.category_name, 'Update', 'AccountCategory', 'AccountCategory', validated_data)

        if instance.changes():
            changes = instance.changes()
            for row in changes:
                field_name = row
                old_value = changes[row][0]
                new_value = changes[row][1]
                AuditChanges.data_changes(audit, field_name, old_value, new_value)

        instance.save()
        return instance

class MarketSettlementSerializer(serializers.ModelSerializer):
    status = serializers.CharField(required=True)

    class Meta:
        model = Odds
        fields = ('id','status')

    def validate(self, data):
        result_process = self.instance.event.resultprocessing_event.all().first()

        if not result_process:
            raise serializers.ValidationError({'event' : 'Event is not yet processed.'})

        return data

    def update(self, instance, validated_data):
        status = validated_data.get('status', False)
        odds_id = [instance.id]
        combo_bets_id = []

        instance.settlement_status = None
        instance.save()

        if status:
            request = self.context['request']
            audit = CassAuditLogs.esport_audit_logs(instance.id, 'UnSettle', 'Odds', 'Odds', validated_data, request.user.username)

            if instance.changes():
                changes = instance.changes()
                for row in changes:
                    field_name = row
                    old_value = changes[row][0]
                    new_value = changes[row][1]
                    CassAuditChanges.data_changes(audit.id, field_name, str(old_value), str(new_value))

            result_process = instance.event.resultprocessing_event.all().first()
            market_option = instance.market_option
            bet_type = instance.bet_type.short_name

            if market_option == 'map' and bet_type.lower() == 'win':
                map_market_name = instance.game_market_name
                map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
                map_markets = instance.event.odds_event.filter(market_option='map').exclude(bet_type__name='Winner')
                map_markets = map_markets.filter(**{'game_market_name__contains' : ''.join(map_number)}).exclude(bet_type__result_type='P')

                for markets in map_markets:
                    markets.settlement_status = None
                    markets.save()

                    market_settled_bets = BetPlacement.objects.filter(odds_id=markets.id, status="settled").allow_filtering()
                    odds_id.append(markets.id)
                    for msb in market_settled_bets:
                        if msb.combo_status:
                            combo_bets_id.append(msb.combo_bet_id)
                            msb_combo_bet = ComboBets.objects.get(id=msb.combo_bet_id)
                            msb_combo_bet.status = 'confirmed'
                            msb_combo_bet.result = None
                            msb_combo_bet.settlement_date_created = None
                            msb_combo_bet.save()
                        msb.status = 'confirmed'
                        msb.result = None
                        msb.settlement_date_created = None
                        msb.save()

            settled_bets = BetPlacement.objects.filter(odds_id=instance.id, status="settled").allow_filtering()
            for row in settled_bets:
                if row.combo_status:
                    combo_bets_id.append(row.combo_bet_id)
                    combo_bet = ComboBets.objects.get(id=row.combo_bet_id)
                    combo_bet.status = 'confirmed'
                    combo_bet.result = None
                    combo_bet.settlement_date_created = None
                    combo_bet.save()
                row.status = 'confirmed'
                row.result = None
                row.settlement_date_created = None
                row.save()

            with transaction.atomic():
                if result_process:
                    result_process.settlement_status = 'Opened'
                    result_process.save()

                trans = Transaction.objects.filter(odd__in=odds_id, transaction_type__in=['win','draw'])
                combo_trans = Transaction.objects.filter(reference_no__in=combo_bets_id, transaction_type__in=['win','draw'])
                all_transaction = [*trans, *combo_trans]

                trans_deleted = TransactionDeleted.objects.bulk_create([
                        TransactionDeleted(
                            odd=row.odd,
                            bet=row.bet,
                            internal_ref_no=row.internal_ref_no,
                            transaction_type=row.transaction_type,
                            operator_id=row.operator_id,
                            member=row.member,
                            description=row.description,
                            currency=row.currency,
                            amount=row.amount,
                            reference_no=row.reference_no,
                            status=row.status,
                            date_created=row.date_created,
                            date_last_edited=row.date_last_edited,
                            unsettle_datetime=timezone.now()) for row in all_transaction])
                trans.delete()
                combo_trans.delete()

        return instance

    def to_representation(self, obj):
        return {
            'id' : obj.id,
            'message' : 'Market has been unsettled.'
        }

class BetSettlementSerializer(serializers.ModelSerializer):

    class Meta:
        model = ResultProcessing
        fields = ('id','event', 'result', 'result_status', 'settlement_status')

    def update(self, instance, validated_data):

        if instance.settlement_status == 'Opened':
            bulk_balance = []
            balance = []

            now = datetime.datetime.now()

            result_data = [rw for rw in instance.result if rw.get('value') != '']

            for row in result_data:
                result = row.get('value')

                odd = Odds.objects.get(pk=row.get('odds_id'))
                bet_odds = BetPlacement.objects.filter(odds_id=row.get('odds_id'))
                cancelled_bet = bet_odds.filter(status='cancelled').allow_filtering()

                #Result processing. Each market add a status to identify if the market has been settled.
                odd.settlement_status = 'settled'
                odd.save()

                for cn in cancelled_bet:
                    cn.settlement_date_created = now
                    cn.save()

                selection = [sel.bet_selection_type_details.name.lower() for sel in odd.bet_type.bet_selection_type.filter(selected=True)]
                allow_handicap = odd.bet_type.allow_handicap
                handicap_value = float(odd.handicap) if odd.handicap is not 'NA' and odd.handicap is not None else False

                for bt in bet_odds.filter(status='confirmed').allow_filtering():
                    if odd.bet_selection_won:
                        if allow_handicap and handicap_value and row.get('result_type').lower() == 'scoreline':
                            home, away = result.split(':', 1)
                            home = float(home)
                            away = float(away)
                            winner = ''

                            if odd.bet_selection_won == 'draw':
                                bt.result = 'draw'
                            else:

                                if 'over' in selection:
                                    if (home+away) > bt.handicap:
                                        winner = selection[0]
                                    elif (home+away) < bt.handicap:
                                        winner = selection[1]

                                if 'home' in selection:
                                    if bt.bet_selection_type == 'home':
                                        if bt.handicap > 0:
                                            home = float(home) + bt.handicap
                                        elif bt.handicap < 0:
                                            home = float(home) - abs(bt.handicap)

                                    if bt.bet_selection_type == 'away':
                                        if bt.handicap > 0:
                                            away = float(away) + bt.handicap
                                        elif bt.handicap < 0:
                                            away = float(away) - abs(bt.handicap)

                                    if home > away:
                                        winner = selection[0]
                                    elif home < away:
                                        winner = selection[1]
                                    else:
                                        winner = "draw"

                                if bt.bet_selection_type == winner:
                                    bt.result = 'win'
                                else:
                                    bt.result = 'loss'
                        elif odd.bet_type_name.lower() != '1x2':
                            if bt.bet_selection_type == odd.bet_selection_won and odd.bet_selection_won != 'draw':
                                bt.result = 'win'
                            elif odd.bet_selection_won == 'draw':
                                bt.result = 'draw'
                            else:
                                bt.result = 'loss'
                        elif odd.bet_type_name.lower() == '1x2':
                            if bt.bet_selection_type == odd.bet_selection_won:
                                bt.result = 'win'
                            else:
                                bt.result = 'loss'

                        if bt.result == 'win' or bt.result == 'draw':
                            partner_account = PartnerAccount.objects.get(pk=bt.partner_account)

                            if bt.result == 'win':
                                description = 'Winnings'
                                amount = round(bt.winnings,2)
                            elif bt.result == 'draw':
                                description = 'Draw'
                                amount = bt.bet_amount

                            transaction_exist = Transaction.objects.filter(reference_no=bt.id, transaction_type__in=['win','draw'])

                            if transaction_exist.count() == 0 and not bt.combo_status:
                                trans = Transaction(
                                            operator_id=partner_account.partner_account.id,
                                            member=partner_account,
                                            transaction_type=bt.result,
                                            description=description,
                                            currency='RMB',
                                            amount=amount,
                                            reference_no=bt.id,
                                            odd=odd)
                                # TODO bandaid fix make sure to properly fix
                                # see same lines just after several lines
                                bt.status = 'settled'
                                bt.settlement_date_created = now
                                bt.save()
                                self._create_transaction(trans)

                        bt.status = 'settled'
                        bt.settlement_date_created = now
                        bt.save()

                        if bt.combo_status:
                            combo_bet = ComboBets.objects.get(id=bt.combo_bet_id)
                            if bt.result == 'draw':
                                combo_bet.refresh_combo()
                                combo_bet.save()

                            combo_dict = dict(combo_bet)
                            combo_transaction = BetPlacement.objects.filter(combo_bet_id=bt.combo_bet_id).allow_filtering()
                            combo_bets_result = [cb_status.result for cb_status in combo_transaction if cb_status.status != 'cancelled']


                            if combo_dict['status'] == 'confirmed':
                                if 'win' in combo_bets_result and 'loss' not in combo_bets_result and None not in combo_bets_result:
                                    combo_bet.status = 'settled'
                                    combo_bet.result = 'win'
                                    combo_bet.settlement_date_created = now

                                    combo_trans = Transaction(
                                                        operator_id=partner_account.partner_account.id,
                                                        member=partner_account,
                                                        transaction_type=bt.result,
                                                        description='Combo Bet Winnings',
                                                        currency='RMB',
                                                        amount=round(combo_dict['winnings'],2),
                                                        reference_no=combo_dict['id'])
                                    # TODO bandaid fix, dupe call just below
                                    combo_bet.save()
                                    self._create_transaction(combo_trans)
                                elif 'loss' in combo_bets_result:
                                    combo_bets = BetPlacement.objects.filter(combo_bet_id=bt.combo_bet_id).allow_filtering()
                                    combo_bet.status = 'settled'
                                    combo_bet.result = 'loss'
                                    combo_bet.settlement_date_created = now
                                combo_bet.save()

            instance.settlement_status = validated_data.get('settlement_status', 'Processed')

            request = self.context['request']
            audit = CassAuditLogs.esport_audit_logs(instance.event.id, 'Settle', 'Bets', 'Bets', validated_data, request.user.username)

            if instance.changes():
                changes = instance.changes()
                for row in changes:
                    field_name = row
                    old_value = changes[row][0]
                    new_value = changes[row][1]
                    CassAuditChanges.data_changes(audit.id, field_name, str(old_value), str(new_value))

            instance.save()

        return instance

    def _create_transaction(self, transaction_record) -> None:
        with transaction.atomic():
            partner_account = (
                PartnerAccount.objects
                .select_for_update()
                .get(pk=transaction_record.member_id)
            )

            queryset = Transaction.objects.filter(
                reference_no=transaction_record.reference_no,
                transaction_type=transaction_record.transaction_type
            )
            if queryset.exists():
                LOGGER.warning(
                    'Duplicate transaction, %s ',
                    transaction_record.reference_no
                )
                return

            transaction_record.save()

            tr_balance = Balance(
                transaction_id=transaction_record,
                member=partner_account,
                operator_id=partner_account.partner_account.id,
                currency='RMB',
                balance=transaction_record.amount
            )
            tr_balance.save()


class CancelledBetsSerializer(serializers.ModelSerializer):

    class Meta:
        model = Bets
        fields = ('partner_account','odds_id', 'bet_selection_type', 'ip_address', 'odds','bet_amount','status')

    def to_representation(self, obj):

        try:
            settlement = obj.bet_settlement.result
        except ObjectDoesNotExist:
            settlement = 'pending settlement'

        return {
            'id' : obj.bet_id.id,
            'bet_id' : obj.bet_id.hashid,
            'partner' : obj.partner_account.partner_account.name,
            'member_code' : obj.partner_account.member_code,
            'ip_address' : obj.ip_address,
            'event_name' : obj.odds_id.event.name,
            'competition_name' : obj.odds_id.event.competition.name,
            'game_type_name' : obj.odds_id.event.competition.game_type.name,
            'stake-f' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
            'stake-l' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
            'earnings-f' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
            'earnings-l' : '{} {}'.format(obj.bet_amount, obj.partner_account.partner_account.currency),
            'datetime' : obj.date_created
        }


class BetOddsSerializer(serializers.ModelSerializer):

    class Meta:
        model = Odds
        fields = ('id',)

    def to_representation(self, obj):
        odds_data = {
            'handicap' : obj.bet_type.allow_handicap,
            'status' : obj.status,
            'market_option' : obj.market_option,
            'handicap_value' : obj.handicap,
            'odds_id' : obj.id,
            'base_spread': obj.base_spread,
            'manual_base_spread': obj.manual_base_spread
        }

        h = ['home', 'odd', 'over', 'yes']
        a = ['away', 'even', 'under', 'no']
        d = ['draw']

        for rw in obj.odds:
            bets = BetPlacement.objects.filter(odds_id=obj.id, status="confirmed").allow_filtering()
            total_bets = list(bets.filter(bet_selection_type=rw).values_list('bet_amount', flat=True).allow_filtering())

            odds_data.update({
                rw : obj.odds[rw],
                'number_bets_{}'.format(rw): len(total_bets),
                'total_bets_{}'.format(rw): obj.millify(sum(total_bets))
            })

        return odds_data

class BetSerializer(serializers.ModelSerializer):
    odds_id = serializers.PrimaryKeyRelatedField(required=True, queryset=Odds.objects.all())
    odds = serializers.FloatField(required=True)
    bet_amount = serializers.FloatField(required=True)
    status = serializers.ChoiceField(required=False, choices=BET_OPTION_STATUS, default='confirmed')
    bet_selection_type = serializers.CharField(max_length=50)

    class Meta:
        model = Bets
        fields = ('partner_account','odds_id', 'bet_selection_type', 'ip_address', 'odds','bet_amount','status')

    def validate_bet_selection_type(self, value: str) -> str:
        value = value.lower()
        if not BetSelectionTypeDetail.objects.\
            filter(name__iexact=value).exists():
            raise serializers.ValidationError('Invalid bet_selection_type')

        return value

    def validate(self, data):
        request = self.context['request']

        if request.method == 'POST':
            odds_id = data.get('odds_id', False)
            partner_account = data.get('partner_account', False)
            bet_amount = data.get('bet_amount', False)
            odds = data.get('odds', False)
            wallet_balance = partner_account.balance_partner_account

            try:
                stake = 0
                event_id = odds_id.event.id

                partner_account_setting = partner_account.partner_account_setting

                if odds > 0:
                    stake = float(bet_amount) + (float(bet_amount) * float(odds))

                if odds < 0:
                    stake = round(float(bet_amount) + abs(float(bet_amount) / float(odds)),2)

                if partner_account_setting.status:
                    event_odds = partner_account.account_bets.filter(odds_id__event=event_id).values_list('bet_amount', flat=True)
                    max_bet_event = sum(event_odds)

                    #Maximum bet per stake validation
                    if stake > partner_account_setting.max_stake:
                        raise serializers.ValidationError({'max_stake' : 'Maximum bet per stake have been reached.'})

                    if max_bet_event > partner_account_setting.max_bet_event:
                        raise serializers.ValidationError({'max_bet_event' : 'Maximum bet event have been reached.'})

            except ObjectDoesNotExist:
                pass

            if wallet_balance.first() is not None:
                balance = sum(wallet_balance.values_list('balance',flat=True))

                if balance < 0:
                    raise serializers.ValidationError({'partner_account' : 'Insufficient balance.'})

            else:
                raise serializers.ValidationError({'partner_account' : 'Insufficient balance.'})

            if odds_id:
                if odds_id.status == 'new' or odds_id.status == 'pause':
                    raise serializers.ValidationError({'status' : 'Bet market is not yet open.'})
                elif odds_id.status == 'closed':
                    raise serializers.ValidationError({'status' : 'Bet market is already closed.'})

        if request.method == 'PUT' or request.method == 'PATCH':
            status = data.get('status', False)
            path_info = request.META['PATH_INFO']
            bet_id = path_info.split('/',)[-1]
            bet = Bets.objects.get(bet_id=bet_id)

            if bet.status == 'settled':
                raise serializers.ValidationError({'status' : 'This bet has been settled.'})
            elif bet.status == 'cancelled':
                raise serializers.ValidationError({'status' : 'This bet has been cancelled.'})

        return data

    def create(self, validated_data):
        bets = Bets()
        bets.odds_id = validated_data.get('odds_id')
        bets.partner_account = validated_data.get('partner_account')
        bets.bet_selection_type = validated_data.get('bet_selection_type')
        bets.ip_address = validated_data.get('ip_address')
        bets.odds = validated_data.get('odds')
        bets.bet_amount = validated_data.get('bet_amount')
        bets.status = validated_data.get('status')

        odds_id = validated_data.get('odds_id')
        market_rules = odds_id.apply_market_rules(bets)

        if market_rules:
            if 'errors' in market_rules:
                raise serializers.ValidationError(market_rules)


        geoip = EsportsGeoIP.geobytes(bets.ip_address)
        if geoip['geobytesinternet']:
            country = geoip['geobytesinternet']
        else:
            country = 'NA'

        new_odds = Odds.objects.get(pk=odds_id.id)

        if odds_id.odds != new_odds.odds:
            odds_socket = new_odds.odds_socket

        return Bets.objects.create(
                        odds_id=validated_data.get('odds_id'),
                        partner_account=validated_data.get('partner_account'),
                        bet_selection_type=validated_data.get('bet_selection_type'),
                        ip_address=validated_data.get('ip_address'),
                        odds=validated_data.get('odds'),
                        bet_amount=validated_data.get('bet_amount'),
                        status=validated_data.get('status'),
                        country=country)

    def to_representation(self, obj):

        try:
            account_category = obj.partner_account.category.category_name
            account_color = obj.partner_account.category.color_code
        except:
            account_category = None
            account_color = None

        odds = Odds.objects.get(pk=obj.odds_id.id)
        serializer = BetOddsSerializer(odds)

        handicap_value = serializer.data.pop('handicap_value')
        handicap_odds = str(obj.odds_id.odds_handicap[obj.bet_selection_type]) if obj.odds_id.odds_handicap else None
        srl = serializer.data

        srl.pop('handicap_value')
        srl.update({'handicap_value' : handicap_odds })

        return {
            'bet_id' : obj.bet_id.hashid,
            'odds_id' : obj.odds_id.id,
            'bet_datetime' : obj.date_created,
            'member_code' : obj.partner_account.member_code,
            'game_type_name' : obj.odds_id.event.competition.game_type.name,
            'event_name' : obj.odds_id.event.name,
            'competition_name' : obj.odds_id.event.competition.name,
            'market_name' : obj.odds_id.market_type_name if obj.odds_id.market_type_name else obj.odds_id.game_market_name,
            'selection' : obj.bet_selection_type,
            'ip_address' : obj.ip_address,
            'odds_value' : floor(float(obj.odds)*100)/100,
            'bet_amount' : obj.bet_amount,
            'status' : obj.status,
            'account_category' : account_category,
            'account_color' : account_color,
            'account_remarks' : obj.partner_account.remarks,
            'partner_code' : obj.partner_account.partner_account.partner_code,
            'potential_winning' : floor(float(obj.potential_winning)),
            'handicap_value' : handicap_odds,
            'country' : obj.country,
            'odds' : srl
        }

class PartnerSerializer(serializers.ModelSerializer):

    class Meta:
        model = Partner
        fields = ('id','name', 'partner_code', 'url', 'currency', 'royalty_settings',
                  'status', 'callback', 'auth_token', 'exchange_rate', 'virtual')

    def create(self, validated_data):
        partner = Partner.objects.create(**validated_data)
        audit = AuditLogs.esport_audit_logs(partner.name, 'Create', 'Partner', 'Partner', validated_data)
        return partner

    def update(self, instance, validated_data):
        instance.name = validated_data.get('name', instance.name)
        instance.partner_code = validated_data.get('partner_code', instance.partner_code)
        instance.currency = validated_data.get('currency', instance.currency)
        instance.royalty_settings = validated_data.get('royalty_settings', instance.royalty_settings)
        instance.status = validated_data.get('status', instance.status)
        instance.callback = validated_data.get('callback', instance.callback)
        instance.exchange_rate = validated_data.get('exchange_rate', instance.exchange_rate)
        instance.virtual = validated_data.get('virtual', instance.virtual)

        audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'Partner', 'Partner', validated_data)

        if instance.changes():
            changes = instance.changes()
            for row in changes:
                field_name = row
                old_value = changes[row][0]
                new_value = changes[row][1]
                AuditChanges.data_changes(audit, field_name, old_value, new_value)

        instance.save()

        return instance

class PartnerAccountSerializer(serializers.ModelSerializer):
    account_bets = BetSerializer(required=False, many=True)
    category = serializers.PrimaryKeyRelatedField(required=False, queryset=AccountCategory.objects.all())
    max_ticket_count = serializers.IntegerField(required=False, allow_null=True)
    limit_amount_per_event = serializers.FloatField(required=False, allow_null=True)

    class Meta:
        model = PartnerAccount
        fields = ('id','partner_account','category','remarks','member_code','status','account_bets','token','max_ticket_count', 'bet_amount_pause','limit_amount_per_event')

    def to_representation(self, obj):

        transaction = obj.transaction_partner_account.filter(transaction_type__in=['deposit', 'withdraw']).last()
        last_action = None
        last_action_datetime = None

        if transaction:
            last_action = transaction.transaction_type
            last_action_datetime = transaction.date_created

        try:
            account_category = obj.category.category_name
            account_color = obj.category.color_code
        except:
            account_category = None
            account_color = None

        return {
            'id' : obj.id,
            'partner_account' : obj.partner_account.name,
            'category' : obj.category.category_name if obj.category else None,
            'remarks' : obj.remarks,
            'member_code' : obj.member_code,
            'date_created' : obj.date_created,
            'status' : obj.status,
            'account_color' : account_color,
            'token' : obj.token,
            'wallet_balance' : obj.wallet_balance,
            'max_ticket_count' : obj.max_ticket_count,
            'bet_amount_pause' : obj.bet_amount_pause,
            'limit_amount_per_event' : obj.limit_amount_per_event,
            'last_action' : last_action,
            'last_action_datetime' : last_action_datetime
        }


    def create(self, validated_data):
        account_bets = validated_data.pop('account_bets', False)
        partner_account = PartnerAccount.objects.create(**validated_data)

        try:
            account_category = AccountCategory.objects.get(pk=1)
        except ObjectDoesNotExist:
            account_category = None

        validated_data['category'] = account_category.id
        validated_data['partner_account'] = partner_account.id
        audit = AuditLogs.esport_audit_logs(partner_account.member_code, 'Create', 'PartnerAccount', 'PartnerAccount', validated_data)

        PartnerToken.objects.create(**{'partner_account' : partner_account})

        return partner_account

    def update(self, instance, validated_data):
        instance.partner_account = validated_data.get('partner_account', instance.partner_account)
        instance.member_code = validated_data.get('member_code', instance.member_code)
        instance.category = validated_data.get('category', instance.category)
        instance.remarks = validated_data.get('remarks', instance.remarks)
        instance.status = validated_data.get('status', instance.status)
        instance.max_ticket_count = validated_data.get('max_ticket_count', instance.max_ticket_count)
        instance.bet_amount_pause = validated_data.get('bet_amount_pause', instance.bet_amount_pause)
        instance.limit_amount_per_event = validated_data.get('limit_amount_per_event', instance.limit_amount_per_event)

        validated_data['partner_account'] = instance.partner_account.id
        validated_data['category'] = instance.category.id if instance.category else None

        audit = AuditLogs.esport_audit_logs(instance.partner_account.name, 'Update', 'PartnerAccount', 'PartnerAccount', validated_data)
        if instance.changes():
            changes = instance.changes()
            for row in changes:
                field_name = row
                old_value = changes[row][0]
                new_value = changes[row][1]
                AuditChanges.data_changes(audit, field_name, old_value, new_value)

        instance.save()

        return instance

class NotificationsSerializer(serializers.ModelSerializer):

    class Meta:
        model = Notifications
        fields = ('id','content','notification_datetime')

class MemberOnlineSerializer(serializers.ModelSerializer):

    class Meta:
        model = Partner
        fields = ('id',)

    def to_representation(self, obj):
        return {
            'partner_account' : obj.name,
            'mobile_count' : obj.mobile_count,
            'wap_count' : obj.wap_count,
            'web_count' : obj.web_count
        }

class PartnerMemberLogSerializer(serializers.ModelSerializer):
    channel = serializers.ChoiceField(required=False, choices=CHANNEL_OPTION, default='web')

    class Meta:
        model = PartnerMemberLog
        fields = ('id','token','member_code','partner_id','channel','log_type','log_datetime')

    def create(self, validated_data):
        with transaction.atomic():
            partner_member_log = PartnerMemberLog.objects.create(**validated_data)
            partner = Partner.objects.select_for_update().filter(pk=partner_member_log.partner_id)

            log_type =  partner_member_log.log_type.lower()
            channel = '{}_count'.format(partner_member_log.channel)
            channel_count = getattr(partner.first(), channel)

            if log_type == 'in':
                partner.update(**{ channel : channel_count + 1})
            elif log_type == 'out':
                if channel_count != 0:
                    partner.update(**{ channel : channel_count - 1})

        return partner_member_log
