from typing import Optional

from django.db.models.functions import Lower
from rest_framework import serializers
from competition.models import Odds, ResultProcessing, Event
from game.models import GameSettings
from partner.models import PartnerAccount
from bet.models import BetSelectionTypeDetail
from cass.models import BetPlacement, BetsTotalNumber, ComboBets
from competition.models import Odds
from django.core.exceptions import ObjectDoesNotExist
from esports.geoip import EsportsGeoIP
from partner.serializer import BetOddsSerializer
from datetime import datetime,tzinfo,timedelta
from cass.models import CassAuditLogs, CassAuditChanges
from math import floor
import math, datetime
from collections import Counter
from django.db import transaction
from django.utils import timezone
from django.db import connection
from esports.utils import *
import ipaddress
import operator
import functools
from esports.lib import market_link
from transaction.models import Transaction, Balance

from datetime import datetime
import logging
LOGGER = logging.getLogger(__name__)

BET_OPTION_STATUS = (
    ('confirmed','confirmed'),
    ('cancelled','cancelled'),
    ('settled','settled')
)

class ComboBetsSerializer(serializers.BaseSerializer):
    status = serializers.ChoiceField(required=True, choices=BET_OPTION_STATUS)

    def to_internal_value(self, data):
        errors = {}
        status = data.get('status', False)

        if not status:
            errors.update({'status': ['This is a requied field.']})

        if errors:
            raise serializers.ValidationError({'errors' : errors})

        return data

    def update(self, instance, validated_data):
        errors = {}
        status = validated_data.get('status', False)

        if instance.status == 'confirmed':
            now = timezone.now()
            instance.status = validated_data.get('status', instance.status)
            instance.settlement_date_created = now
            instance.cancel_date = now

            bets = BetPlacement.objects.filter(combo_bet_id=instance.id).allow_filtering()
            partner_account_id =dict(bets.first())['partner_account']
            partner_account = PartnerAccount.objects.get(pk=partner_account_id)

            for bt in bets:
                bt.result = None
                bt.status = 'cancelled'
                bt.settlement_date_created = now
                bt.cancel_date = now
                bt.save()

            instance.cancel_combo_bet(partner_account)

        request = self.context['request']
        audit = CassAuditLogs.esport_audit_logs(str(instance.id), 'Cancel', 'Bets', ' Cancel Bets', validated_data, request.user.username)

        if errors:
            raise serializers.ValidationError({'errors' : errors})

        instance.save()
        return instance

    def to_representation(self, obj):
        return {
            'id' : obj['id']
        }

class BetsSerializer(serializers.BaseSerializer):
    status = serializers.ChoiceField(required=True, choices=BET_OPTION_STATUS)

    def to_internal_value(self, data):
        errors = {}
        status = data.get('status', False)
        cancel_reason = data.get('cancel_reason', False)

        if not status:
            errors.update({'status': ['This is a requied field.']})

        if status == 'cancelled':
            if not cancel_reason:
                errors.update({'cancel_reason': ['This is a required field for cancelled status.']})

        if errors:
            raise serializers.ValidationError({'errors' : errors})

        return data

    def update(self, instance, validated_data):
        errors = {}
        status = validated_data.get('status', False)
        cancel_reason = validated_data.get('cancel_reason', False)

        if status == 'cancelled':
            instance.cancel_reason = cancel_reason if cancel_reason else instance.cancel_reason
            instance.save()

        if instance.status == 'confirmed':
            now = timezone.now()
            odds = Odds.objects.get(pk=instance.odds_id)
            instance.status = validated_data.get('status', instance.status)
            instance.cancel_date = now
            instance.save()

            if not instance.combo_status:
                instance.return_balance(odds)

                total_bet_number = BetsTotalNumber.objects.filter(odds_id=instance.odds_id, bet_selection_type=instance.bet_selection_type).allow_filtering()
                tbn = total_bet_number.first()
                tbn.deduct_totals(instance.bet_amount)

            if instance.combo_status:
                combo_bet_id = instance.combo_bet_id
                combo = ComboBets.objects.get(id=combo_bet_id)
                combo_bets = instance.objects.filter(combo_bet_id=combo_bet_id)
                combo_status = list(combo_bets.values_list('status', flat=True))
                combo_counter = Counter(combo_status)
                combo_odds = 1

                for row in combo_bets:
                    if row.status == 'cancelled':
                        combo_odds *= 1
                    else:
                        combo_odds *= round(row.other_odds,2)

                combo.combo_odds = math.floor(combo_odds*100)/100
                combo.winnings = combo.combo_amount * combo.combo_odds

                if 'cancelled' in combo_counter:
                    if combo_counter['cancelled'] == len(combo_status):
                        instance.return_balance(odds)
                        combo.result = None
                        combo.status = 'cancelled'
                        combo.settlement_date_created = now
                        combo.cancel_date = now

                combo_bets_result = [cb_status.result for cb_status in combo_bets if cb_status.status != 'cancelled']

                if 'win' in combo_bets_result and 'loss' not in combo_bets_result and None not in combo_bets_result:
                    combo.status = 'settled'
                    combo.result = 'win'
                    combo.settlement_date_created = now

                    with transaction.atomic():
                        partner_account = PartnerAccount.objects.select_for_update().get(pk=instance.partner_account)
                        queryset = Transaction.objects.filter(reference_no=combo_bet_id,transaction_type=combo.result)

                        if not queryset.exists():
                            combo_trans = Transaction(
                                operator_id=partner_account.partner_account.id,
                                member=partner_account,
                                transaction_type=combo.result,
                                description='Combo Bet Winnings',
                                currency='RMB',
                                amount=round(combo.winnings,2),
                                reference_no=combo_bet_id
                            )
                            combo_trans.save()

                            balance = Balance(
                                transaction_id=combo_trans,
                                member=partner_account,
                                operator_id=partner_account.partner_account.id,
                                currency='RMB',
                                balance=combo_trans.amount)
                            balance.save()

                combo.save()

            request = self.context['request']
            audit = CassAuditLogs.esport_audit_logs(str(instance.id), 'Cancel', 'Bets', ' Cancel Bets', validated_data, request.user.username)

        if errors:
            raise serializers.ValidationError({'errors' : errors})

        return instance

    def to_representation(self, obj):
        date_created = "{}Z".format(obj['date_created']) if obj['date_created'] else obj['date_created']
        settlement_date_created = "{}Z".format(obj['settlement_date_created']) if obj['settlement_date_created'] else obj['settlement_date_created']

        return {
            'id' : obj['id'],
            'bet_selection_type' : obj['bet_selection_type'],
            'ip_address' : obj['ip_address'],
            'country' : obj['country'],
            'bet_amount' : obj['bet_amount'],
            'odds' : obj['odds'],
            'other_odds' : obj['other_odds'],
            'odds_style' : obj['odds_style'],
            'event_name' : obj['event_name'],
            'competition_name' : obj['competition_name'],
            'game_type_name' : obj['game_type_name'],
            'partner_name' : obj['partner_name'],
            'game_market_name' : obj['game_market_name'],
            'partner_code' : obj['partner_code'],
            'member_code' : obj['member_code'],
            'member_remarks' : obj['member_remarks'],
            'account_category_name' : obj['account_category_name'],
            'account_category_color_code' : obj['account_category_color_code'],
            'result' : obj['result'],
            'currency' : obj['currency'],
            'winnings' : round(obj['winnings'],2),
            'partner_account' : obj['partner_account'],
            'odds_id' : obj['odds_id'],
            'partner_id' : obj['partner_id'],
            'game_type_id' : obj['game_type_id'],
            'event_id' : obj['event_id'],
            'member_status' : obj['member_status'],
            'status' : obj['status'],
            'settlement_date_created' : settlement_date_created,
            'date_created' : date_created
        }


class PlaceBetSerializer(serializers.BaseSerializer):
    partner_id = serializers.PrimaryKeyRelatedField(required=True, queryset=PartnerAccount.objects.all())
    odd_id = serializers.PrimaryKeyRelatedField(required=True, queryset=Odds.objects.all())
    bet_amount = serializers.FloatField(required=True)
    ip_address = serializers.IPAddressField(required=True)
    status = serializers.ChoiceField(required=False, choices=BET_OPTION_STATUS, default='confirmed')
    bet_selection_type = serializers.CharField(required=True, max_length=50)

    def check_limit(self, obj, **kwargs):
        event_max_bet = obj.event.max_bet
        max_payout = obj.event.max_payout
        event_id = obj.event.id
        odds = kwargs.get('odd')
        bet_amount = kwargs.get('bet_amount')
        partner_account = kwargs.get('partner_account') if kwargs.get('partner_account') else None
        category_multiplier = partner_account.category.multiplier if partner_account else None
        limit_amount_per_event = partner_account.limit_amount_per_event if partner_account else None

        market_option = obj.market_option
        bet_type_name = obj.bet_type.short_name

        # Get general settings to get weightage per market type
        general_settings = {}
        gs = GameSettings.objects.all()
        for x in gs:
            general_settings.update({x.setting_key: float(math.floor(x.setting_value* 10 ** 2) / 10 ** 2)})
            # general_settings.update({x.setting_key: self.convert_to_float_2f(x.setting_value)})

        # If market option is map or round, get max bet weightage from general settings
        if market_option == 'round' or market_option == 'map':
            gen_max_bet_weightage = 'map_round_{}'.format(bet_type_name).lower()
            max_bet_weightage = general_settings.get(gen_max_bet_weightage)
        else:
            try:
                # Gets max bet weightage from bet type
                max_bet_weightage = obj.bet_type.max_bet_weightage
            except Exception as e:
                raise serializers.ValidationError(e)


        if not max_bet_weightage:
            max_bet_weightage = obj.bet_type.max_bet_weightage
            # raise serializers.ValidationError({'errors': 'Max Bet Weightage for {} is not set.'.format(bet_type_name.upper())})

        market_max_bet = event_max_bet * max_bet_weightage
        # max_payout = max_payout * max_bet_weightage

        # Calculate based on max payout, what is the max allowed bet amount
        euro_odds = math.floor((1+(1/abs(odds)))*100)/100 if odds < 0 else math.floor((1+odds)*100)/100
        allowed_bet_amount = round(max_payout / (euro_odds-1), 2)
        allowed_bet_amount = allowed_bet_amount if allowed_bet_amount < event_max_bet else event_max_bet

        # calculate member stake limit
        member_stake_limit = allowed_bet_amount * category_multiplier

        # calculate member market limit
        member_market_limit = market_max_bet * 5 * category_multiplier

        # calculate member event limit
        member_event_limit = event_max_bet * 5 * category_multiplier

        # get member total bet amount on this event
        current_total_event_bet = BetPlacement.objects.filter(event_id=event_id,partner_account=partner_account.id).allow_filtering().values_list('bet_amount',flat=True)
        current_total_event_bet = sum(current_total_event_bet)

        # get member total bet amount on this market
        current_total_market_bet = BetPlacement.objects.filter(odds_id=obj.id,partner_account=partner_account.id).allow_filtering().values_list('bet_amount',flat=True)
        current_total_market_bet = sum(current_total_market_bet)
        # current_total_market_bet = sum(obj.total_bets_home) + sum(obj.total_bets_away) + sum(obj.total_bets_draw)

        remaining_market_amount = float(member_market_limit) - float(current_total_market_bet)
        remaining_event_amount = int(float(member_event_limit) - float(current_total_event_bet))

        if limit_amount_per_event:
            if current_total_event_bet+bet_amount >= limit_amount_per_event:
                raise serializers.ValidationError({'errors': '已超过下注金额'})

        # print("==========================================================")
        # print("max_payout: {}".format(max_payout))
        # print("event_max_bet: {}".format(event_max_bet))
        # print("allowed_bet_amount: {}".format(allowed_bet_amount))
        # print("current_total_event_bet: {}".format(current_total_event_bet))
        # print("member_event_limit: {}".format(member_event_limit))
        # print("\n\r")
        # print("remaining_event_amount: {}".format(remaining_event_amount))
        # print("remaining_market_amount: {}".format(remaining_market_amount))
        # print("member_stake_limit: {}".format(member_stake_limit))
        # print("\n\r")
        # print("member_market_limit: {}".format(member_market_limit))
        # print("current_total_market_bet: {}".format(current_total_market_bet))
        # print("==========================================================")

        datenow = datetime.datetime.now().strftime("%Y-%m-%d")

        for_log = """
        =================================
        -CHECK LIMIT-
        DATE: {datenow}
        bet_amount: {bet_amount}
        allowed_bet_amount: {allowed_bet_amount}
        category_multiplier: {category_multiplier}
        event_max_bet: {event_max_bet}
        max_bet_weightage: {max_bet_weightage}

        Formula: 
            - member_stake_limit = allowed_bet_amount * category_multiplier
        member_stake_limit: {member_stake_limit}

        Formula: 
            - remaining_market_amount = member_market_limit - current_total_market_bet
            - member_market_limit = market_max_bet * 5 * category_multiplier
            - market_max_bet = event_max_bet * max_bet_weightage

        remaining_market_amount: {remaining_market_amount}

        Formula:
            - remaining_event_amount = member_event_limit - current_total_event_bet
            - member_event_limit = event_max_bet * 5 * category_multiplier
        remaining_event_amount: {remaining_event_amount}
        =================================
        """.format(
            datenow, bet_amount, allowed_bet_amount, category_multiplier, event_max_bet, max_bet_weightage,
            member_stake_limit, remaining_market_amount, remaining_event_amount)
        LOGGER.info(for_log)

        # check if member exceed remaining event amount
        # if it doesn't exceed limit
        if bet_amount <= remaining_event_amount:

            # check if member exceed remaining market amount
            if bet_amount <= remaining_market_amount:

                # check if it is within the stake limit
                if bet_amount <= member_stake_limit:
                    # print("\n\r")
                    # print(">>>>>START check limit")
                    # print("max_payout: {}".format(obj.event.max_payout))
                    # print("kwargs: {}".format(kwargs))
                    # print("partner_account: {}".format(category_multiplier))
                    # print(">>>>>END check limit")
                    print("\n\r")
                else:
                    # return error [Member can only bet member_stake_limit] and member_stake_limit
                    # raise serializers.ValidationError({'errors': 'Member can only bet {}.'.format(member_stake_limit)})
                    raise serializers.ValidationError({'errors': '只能下注 {}'.format(member_stake_limit)})
            else:
                # exceed remaining market amount
                # return error [Member has reached limit for this market] and remaining_market_amount
                # raise serializers.ValidationError({'errors': 'Member has reached limit for this market of {}.'.format(remaining_market_amount)})
                raise serializers.ValidationError({'errors': '已达到盘口限制 {}.'.format(remaining_market_amount)})
        else:
            # exceed event limit
            # return error [Member has reach limit for this event] and remaining_event_amount
            # raise serializers.ValidationError({'errors': 'Member has reach limit for this event of {}.'.format(remaining_event_amount)})
            raise serializers.ValidationError({'errors': '已达到比赛限制 {}.'.format(remaining_event_amount)})

    def to_internal_value(self, data):
        odds_id = data.get('odds_id', False)
        partner_account_id = data.get('partner_account', False)
        bet_amount = data.get('bet_amount', False)
        odd = data.get('odds', False)
        bet_selection_type = data.get('bet_selection_type', False)
        combo_bet_id = data.get('combo_id', False)

        self._validate_bet_selection_type(bet_selection_type)

        errors = {}

        # if ip_address:
        #   try:
        #       ip = ipaddress.ip_address(ip_address)
        #   except ValueError:
        #       errors.update({'ip_address': ['无法确认IP地址. 请尝试刷新.'] })
        # else:
        #   errors.update({'ip_address': ['无法确认IP地址. 请尝试刷新.'] })

        if partner_account_id:

            try:
                with transaction.atomic():
                    partner_account = PartnerAccount.objects.select_for_update().get(pk=partner_account_id)
                    wallet_balance = partner_account.wallet_balance

                    if not combo_bet_id:
                        if not partner_account.status:
                            errors.update({'partner_account': ['户口已被暂停']})

                        if wallet_balance >= 0 and wallet_balance < bet_amount:
                            errors.update({'partner_account': ['钱包余额不足']})

                        if wallet_balance <= 0 and wallet_balance < bet_amount:
                            errors.update({'partner_account': ['钱包余额不足']})

                    data['partner_account_data'] = partner_account
            except ObjectDoesNotExist:
                errors.update({'partner_account': ['Invalid pk {} - object doesnt exist.'.format(partner_account_id)] })
        else:
            errors.update({'partner_account': ['This field is required.'] })

        if odds_id:
            try:
                with transaction.atomic():
                    odds = Odds.objects.select_for_update().get(pk=odds_id)
                    data['odds_data'] = odds
                    print('partner_account: {}'.format(partner_account))

                    if partner_account_id:
                        max_ticket_count = partner_account.max_ticket_count
                        if max_ticket_count:
                            event_count = BetPlacement.objects.filter(event_id=odds.event.id,partner_account=partner_account_id).allow_filtering()
                            if max_ticket_count <= event_count.count():
                                errors.update({'max_ticket_count': ['已達到最大票數'] })

                    self.check_limit(odds, odd=odd, partner_account=partner_account, bet_amount=bet_amount)

                    if odds.status != 'open':
                        # errors.update({'status': ['Bet market status is {}.'.format(odds.status)] })
                        if odds.status == 'pause':
                            bet_market_status = '暂停'
                        elif odds.status == 'closed':
                            bet_market_status = '关闭'
                        elif odds.status == 'resulting':
                            bet_market_status = '结算中'
                        else:
                            bet_market_status = odds.status

                        errors.update({'status': ['盘口目前 {}.'.format(bet_market_status)] })

                    if bet_selection_type not in odds.odds:
                        errors.update({'bet_selection_type': ['Invalid bet selection type.'] })

                    if odd and not errors and bet_selection_type:
                        if odd != odds.odds[bet_selection_type]:
                            new_odds = odds.odds[bet_selection_type]
                            errors.update({
                                    'malay_odds' : odds.odds[bet_selection_type],
                                    'new_odds': [round((1+(1/abs(new_odds)))*100/100,2) if new_odds < 0 else round(((1+new_odds)*100)/100,2)]
                                })
            except ObjectDoesNotExist:
                errors.update({'odds_id': ['Invalid pk {} - object doesnt exist.'.format(partner_account_id)] })
        else:
            errors.update({'odds_id': ['This field is required.'] })

        if not odd:
            errors.update({'odds': ['This field is required.'] })

        if (
                bet_amount or
                (self.context.get('version', 1) == 2 and bet_amount == 0)
        ):
            # if odds:
            #   max_bet = odds.event.max_bet
            #   max_payout = odds.event.max_payout
            #   euro_odds = math.floor((1+(1/abs(odd)))*100)/100 if odd < 0 else math.floor((1+odd)*100)/100
            #   allowed_max_bet_based_on_max_payout = max_payout / (euro_odds - 1)
            #   if allowed_max_bet_based_on_max_payout < max_bet:

            min_bet_requied = GameSettings.objects.filter(setting_key='min_bet_amount').first()
            if bet_amount < min_bet_requied.setting_value:
                # errors.update({'bet_amount': ['Mininum bet should be {}'.format(min_bet_requied.setting_value)] })
                errors.update({'bet_amount': ['最低下注金额是 {}'.format(min_bet_requied.setting_value)] })
        else:
            errors.update({'bet_amount': ['This field is required.'] })

        if not bet_selection_type:
            errors.update({'bet_selection_type': ['This field is required.'] })


        if errors:
            raise serializers.ValidationError(errors)

        return data

    def _validate_bet_selection_type(self, value: Optional[str]) -> str:
        if not value:
            raise serializers.ValidationError('Invalid bet_selection_type')
        if not BetSelectionTypeDetail.objects.filter(name__iexact=value).exists():
            raise serializers.ValidationError(
                'Invalid bet_selection_type: {0}'.format(value)
            )
        return value

    def create(self, validated_data):
        request = self.context['request']

        odds_data = validated_data.get('odds_data')
        partner_account_data = validated_data.get('partner_account_data')
        exchange_rate = partner_account_data.partner_account.exchange_rate
        combo_id = validated_data.get('combo_id', False)

        od = validated_data.get('odds')
        bst = validated_data.get('bet_selection_type')

        bets = BetPlacement()
        bets.odds_id = validated_data.get('odds_data')
        bets.partner_account = validated_data.get('partner_account')
        bets.bet_selection_type = validated_data.get('bet_selection_type')
        bets.bet_result_type = odds_data.bet_result_type
        bets.ip_address = get_client_ip(request)
        bets.odds = validated_data.get('odds')
        bets.bet_amount = validated_data.get('bet_amount') * exchange_rate
        bets.other_odds = bets.euro_odds
        bets.winnings = round(float(bets.bet_amount * bets.euro_odds),2)
        bets.currency = 'RMB'
        bets.exchange_rate = exchange_rate
        bets.combo_bet_id = combo_id if combo_id else None

        bets.event_id = odds_data.event.id
        bets.event_datetime = odds_data.event.event_date
        bets.ticket_type = "live" if timezone.now() >= odds_data.event.event_date else "db"

        bets.event_name = odds_data.event.name
        bets.competition_name = odds_data.event.competition.name
        bets.game_type_name = odds_data.event.competition.game_type.name
        bets.partner_name = partner_account_data.partner_account.name
        bets.partner_code = partner_account_data.partner_account.partner_code
        bets.member_code = partner_account_data.member_code
        bets.member_remarks = partner_account_data.remarks
        bets.member_status = 'true'
        bets.status = 'confirmed'

        bets.partner_id = partner_account_data.partner_account.id
        bets.game_type_id = odds_data.event.competition.game_type.id
        bets.event_id = odds_data.event.id
        bets.game_market_name = odds_data.game_market_name
        bets.competition_short_name = odds_data.event.competition.short_name
        bets.partner_account_data = partner_account_data

        bets.virtual = partner_account_data.partner_account.virtual

        bets.partner_account = partner_account_data.id
        bets.market_option = odds_data.market_option
        bets.date_created = timezone.now()
        bets.generate_id()

        try:
            bets.account_category_name = partner_account_data.category.category_name
            bets.account_category_color_code = partner_account_data.category.color_code
        except:
            bets.account_category_name = None
            bets.account_category_name = None

        geoip = EsportsGeoIP.geobytes(bets.ip_address)

        if geoip['geobytesinternet']:
            bets.country = geoip['geobytesinternet']
            validated_data['country'] = bets.country
        else:
            bets.country = 'NA'
            validated_data['country'] = bets.country

        if not bets.odds_id.bet_type_name:
            bet_type_name = bets.odds_id.bet_type.short_name
            bets.odds_id.bet_type_name = bet_type_name

        # check odds again if it's updated before applying market rules
        o = Odds.objects.get(pk=bets.odds_id.id)
        bets.odds_id = o

        if bets.virtual:
            market_rules = bets.odds_id
        else:

            market_rules = odds_data.apply_market_rules(bets)

            # For Cross Market Link
            odds_for_link = {bets.bet_selection_type:bets.odds}
            market_link.crossmarket(bets.odds_id, odds_for_link)

            if isinstance(market_rules,dict):
                if 'errors' in market_rules:
                    raise serializers.ValidationError(market_rules)

        bets.odds_id = validated_data.get('odds_id')

        allow_handicap = odds_data.bet_type.allow_handicap
        handicap_value = float(odds_data.handicap) if odds_data.handicap is not 'NA' and odds_data.handicap is not None else False

        if allow_handicap and handicap_value:
            if bets.bet_selection_type == 'home' or bets.bet_selection_type == 'away':
                handicap_odds = str(odds_data.odds_handicap[bets.bet_selection_type]) if odds_data.odds_handicap else None
                bets.handicap = handicap_odds
            else:
                bets.handicap = odds_data.handicap
        else:
            bets.handicap = None

        bets.combo_status = True if combo_id else False
        bets.combo_bet_status = 1 if combo_id else 0
        bets.date_created = datetime.datetime.now()

        validated_data['bets'] = bets
        validated_data['odd_data'] = market_rules

        if not combo_id:
            bets.deduct_wallet(partner_account_data, odds_data)

            total_bet_number = BetsTotalNumber.objects.filter(odds_id=bets.odds_id, bet_selection_type=bets.bet_selection_type).allow_filtering()

            if not total_bet_number:
                bet_total_number = BetsTotalNumber()
                bet_total_number.odds_id = bets.odds_id
                bet_total_number.bet_selection_type = bets.bet_selection_type
                bet_total_number.total_bets = bets.bet_amount
                bet_total_number.numbers_bets = 1
                bet_total_number.save()
            else:
                obj = total_bet_number.first()
                obj.update_totals(bets.bet_amount)

        bets.save()

        if 0 in market_rules.odds.values() or sum(1 for row in market_rules.odds.values() if row < 0) == 2:
            market_rules.status = 'closed'
            market_rules.save()

        if market_rules.odds[bets.bet_selection_type] != bets.odds:
            market_rules.odds_socket

        return validated_data

    def to_representation(self, obj):
        odds_data = obj['odd_data']
        bet_selection_type = obj['bet_selection_type']
        partner_account = obj['partner_account_data']

        serializer = BetOddsSerializer(odds_data)
        srl = serializer.data

        handicap = srl.pop('handicap_value')
        srl.update({'handicap_value' : obj['bets'].handicap })
        srl.update({'bet_handicap_value' : handicap })

        data = {
            'bet_id' : str(obj['bets'].id),
            'odds_id' : obj['bets'].odds_id,
            'bet_datetime' : str(obj['bets'].date_created.isoformat() + 'Z'),
            'bet_type_name' : odds_data.bet_type_name,
            'member_code' : partner_account.member_code,
            'game_type_name' : obj['bets'].game_type_name,
            'event_name' : obj['bets'].event_name,
            'competition_name' : obj['bets'].competition_name,
            'competition_id' : odds_data.event.competition.id,
            'game_type_id' : obj['bets'].game_type_id,
            'market_name' : odds_data.game_market_name if odds_data.game_market_name else odds_data.market_type_name,
            'selection' : obj['bets'].bet_selection_type,
            'ip_address' : obj['bets'].ip_address,
            'odds_value' : obj['bets'].odds,
            'euro_odds' : obj['bets'].other_odds,
            'bet_amount' : obj['bets'].bet_amount,
            'status' : obj['bets'].status,
            'account_category' : obj['bets'].account_category_name,
            'account_color' : obj['bets'].account_category_color_code,
            'account_remarks' : partner_account.remarks,
            'partner_code' : partner_account.partner_account.partner_code,
            'potential_winning' : round(obj['bets'].winnings,2),
            'country' : obj['country'],
            'event_datetime' : str(odds_data.event.event_date.isoformat() + 'Z'),
            'event_id' : odds_data.event.id,
            'partner_account_date_created': partner_account.date_created.isoformat() + 'Z',
            'odds' : srl
        }
        return data

class CancelBetsSerializer(serializers.BaseSerializer):
    id = serializers.CharField(source="bet_id")

    def to_representation(self, obj):
        data = []
        event_ids = []
        events = []
        odds_id = []
        partner_account = []
        counter = 1

        combo_bets = {}

        for cb in obj:
            combo_bet_id = str(cb['combo_bet_id'])
            if cb['combo_status']:
                if combo_bet_id not in combo_bets:
                    combo_bets[combo_bet_id] = []
                combo_bets[combo_bet_id].append(cb)

        for rw in obj:
            if rw['event_id'] not in events:
                event_ids.append(rw['event_id'])
            if rw['odds_id'] not in odds_id:
                odds_id.append(rw['odds_id'])
            if rw['partner_account'] not in partner_account:
                partner_account.append(rw['partner_account'])

        ids = ','.join(map(str, event_ids))
        if ids:
            sql = """SELECT ev.id,co.id as competition_id,gt.id as game_type_id,ev.name,event_date
                     FROM event ev, competition co, game_type gt
                     WHERE co.id = ev.competition_id AND gt.id = co.game_type_id AND ev.id IN ({})""" .format(ids)
            event = connection.cursor()
            event.execute(sql)
            event_desc = event.description

            for ev in event.fetchall():
                raw = dict(zip([col[0] for col in event_desc], ev))
                event_data = {
                    'event_id' : raw.get('id'),
                    'event_name' : raw.get('name'),
                    'event_date' : raw.get('event_date'),
                    'competition_id' : raw.get('competition_id'),
                    'game_type_id' : raw.get('game_type_id')
                }

                events.append(event_data)


            odds = connection.cursor()
            query = """SELECT * FROM competition_odds where id IN ({})""".format(','.join(map(str, odds_id)))
            odds.execute(query)
            odds_desc = odds.description

            odds_data = []

            for od in odds.fetchall():
                od_raw = dict(zip([col[0] for col in odds_desc], od))

                od_data = {
                    'odds_id' : od_raw.get('id'),
                    'bet_type_name' : od_raw.get('bet_type_name')
                }

                odds_data.append(od_data)

            # Partner Account
            pa = connection.cursor()
            partner_account = [pa for pa in partner_account if pa]
            pa_query = """SELECT * FROM partner_account where id IN ({})""".format(','.join(map(str, partner_account)))
            pa.execute(pa_query)
            pa_desc = pa.description

            pa_data = []

            for pa_row in pa.fetchall():
                pa_raw = dict(zip([col[0] for col in pa_desc], pa_row))

                pdata = {
                    'partner_account' : pa_raw.get('id'),
                    'partner_account_date_created' : pa_raw.get('date_created')
                }

                pa_data.append(pdata)

            for row in obj:
                winnings = math.floor(round(float(row['bet_amount'] * row['other_odds']),2)*100)/100
                event_search = next((item for item in events if item["event_id"] == row['event_id']), False)
                odds_search = next((item for item in odds_data if item["odds_id"] == row['odds_id']), False)
                partner_account_search = next((item for item in pa_data if item["partner_account"] == row['partner_account']), False)

                result = 'pending settlement'
                if row['result']:
                    result = row['result']

                if not row['settlement_date_created'] and row['status'] == 'cancelled':

                    event =  Event.objects.get(pk=row['event_id'])
                    result_process = event.resultprocessing_event.first()

                    if result_process:
                        if result_process.settlement_status.lower() == 'processed':
                            result = 'settled'

                combo_odds = None
                combo_amount = None

                if row['combo_status']:
                    combo_odds = round(row['combo_odds'],2)
                    combo_amount = row['combo_amount']
                    winnings = combo_odds * combo_amount

                data.append({
                    'id' : counter,
                    'bet_id' : row['id'],
                    'partner' : row['partner_name'],
                    'member_code' : row['member_code'],
                    'ip_address' : row['ip_address'],
                    'event_name' : row['event_name'],
                    'competition_id' : event_search['competition_id'],
                    'competition_name' :row['competition_name'],
                    'game_type_name' : row['game_type_name'],
                    'game_type_id' : event_search['game_type_id'],
                    'stake_f' : '{} {}'.format(row['bet_amount'], row['currency']),
                    'stake_l' : '{} {}'.format(row['bet_amount'], row['currency']),
                    'earnings_f' : '{} {}'.format(round(winnings,2), row['currency']),
                    'earnings_l' : '{} {}'.format(round(winnings,2), row['currency']),
                    'datetime' : str(row['date_created'].isoformat() + 'Z'),
                    'result' : result,
                    'game_market_name' : row['game_market_name'],
                    'competition_short_name' : row['competition_short_name'],
                    'bet_selection' : row['bet_selection_type'],
                    'bet_type_name' : odds_search['bet_type_name'],
                    'country' : row['country'],
                    'handicap_value': row['handicap'],
                    'odds' :  round(row['odds'],2),
                    'euro_odds' : round(row['other_odds'],2),
                    'status' : row['status'],
                    'event_id' : row['event_id'],
                    'partner_code' : row['partner_code'],
                    'account_category' : row['account_category_name'],
                    'account_color' : row['account_category_color_code'],
                    'event_datetime' : str(event_search['event_date'].isoformat() + 'Z'),
                    'partner_account_date_created' : str(partner_account_search['partner_account_date_created'].isoformat() + 'Z') if partner_account_search else None,
                    'cancel_datetime' : str(row['cancel_date'].isoformat() + 'Z') if row['cancel_date'] else None,
                    'combo_id' : row['combo_bet_id'],
                    'cancel_reason' : row['cancel_reason'],
                    'combo_odds' : combo_odds,
                    'combo_amount' : combo_amount,
                    'combo' : row['combo_status']
                })

                counter = counter + 1

        return data
