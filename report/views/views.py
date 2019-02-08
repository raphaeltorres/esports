from datetime import datetime, tzinfo, timedelta
from functools import reduce

from cassandra.util import datetime_from_uuid1, uuid_from_time
from django.contrib.auth import authenticate
from django.db import connection
from django.http import Http404
from django.shortcuts import render
from rest_framework import mixins, filters, status, viewsets
from rest_framework.decorators import detail_route, list_route
from rest_framework.exceptions import ParseError
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from cass.models import BetPlacement, ComboBets
from partner.models import Bets, Partner
from report.filters import WagerReportFilter, WagerEnquiryFilter
from report.serializers import WagerReportSerializer, WagerEnquirySerializer
from report.serializers.query_params import WagerEnquiryQueryParamSerializer


class InstantBet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    model = Partner
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = WagerReportSerializer
    queryset = Partner.objects.all()


class WagerReportViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    model = Partner
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = WagerReportSerializer
    queryset = Partner.objects.all()
    filter_class = WagerReportFilter

    def list(self, request):
        from_date = request.query_params.get('from_date')
        to_date = request.query_params.get('to_date')
        qstatus = request.query_params.get('status')
        event_id = request.query_params.get('event_id')
        ticket_type = request.query_params.get('ticket_type')
        partner_id = request.query_params.get('partner_id')

        if from_date and to_date:
            start_date = datetime.strptime('{} 00:00:00'.format(from_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(to_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            bets = BetPlacement.objects.filter(settlement_date_created__gte=start_date, settlement_date_created__lte=end_date).allow_filtering().limit(None)
        else:
            bets = BetPlacement.objects.all().limit(None)


        if event_id:
            try:
                int(event_id)
                bets = bets.filter(event_id=event_id).allow_filtering().limit(None)
            except ValueError:
                raise ParseError('Event id is invalid.')

        if qstatus:
            if qstatus == 'settled':
                bets = bets.filter(status__in=['settled']).allow_filtering().limit(None)
            elif qstatus == 'unsettle':
                bets = bets.filter(status__in=['confirmed']).allow_filtering().limit(None)

        if ticket_type:
            if ticket_type in ['live', 'db']:
                bets = bets.filter(ticket_type=ticket_type).allow_filtering().limit(None)

        # TODO: this should be modified to allow moving inside
        # Partner.objects.all() loop so we don't need to load into
        # memory all bets which can slow down this
        # method if there are huge number of them.
        partner_account_bet_list = {}
        combo_partner_account_bet_list = {}

        for bet in bets:
            pa_id = bet['partner_account']
            if not bet.combo_status:
                if pa_id not in partner_account_bet_list:
                    partner_account_bet_list[pa_id] = []
                partner_account_bet_list[pa_id].append(bet)
            elif bet.combo_status:
                if pa_id not in combo_partner_account_bet_list:
                    combo_partner_account_bet_list[pa_id] = []
                combo_partner_account_bet_list[pa_id].append(bet)

        cursor = connection.cursor()
        sql = "SELECT id,partner_account_id FROM partner_account WHERE status = 1"
        cursor.execute(sql)
        desc = cursor.description

        partner = []
        partner_accounts_map = {}

        # TODO: this should be modified to allow moving inside
        # Partner.objects.all() loop so we don't need to load into
        # memory all active partner_accounts which can slow down this
        # method if there are huge number of them.
        for rw in cursor.fetchall():
            raw = dict(zip([col[0] for col in desc], rw))

            partner_account_id = raw.get('partner_account_id')
            if partner_account_id not in partner_accounts_map:
                partner_accounts_map[partner_account_id] = []

            partner_account = partner_accounts_map[partner_account_id]
            partner_account.append({
                'id': raw.get('id'),
                'partner_account_id': partner_account_id
            })

        partners = Partner.objects.filter(pk=partner_id) if partner_id else Partner.objects.all()

        for row in partners:
            confirmed_amount = []
            cancelled_amount = []
            company_win_loss = []

            partner_cancel_amount = 0
            partner_confirmed_amount = 0
            partner_total_cancel = 0
            partner_total_confirmed = 0
            company_win_loss = 0

            if row.id in partner_accounts_map:
                for pa in partner_accounts_map[row.id]:

                    if pa['id'] in partner_account_bet_list:
                        summary = self._get_partner_account_bets_summary(
                            partner_account_bet_list[pa['id']]
                        )

                        partner_cancel_amount += summary['cancel_amount']
                        partner_confirmed_amount += summary['confirmed_amount']
                        partner_total_cancel += summary['cancel_count']
                        partner_total_confirmed += summary['confirmed_count']
                        company_win_loss += (
                            (
                                summary['win_amount'] + summary['draw_amount']
                            )
                            - summary['confirmed_amount']
                        )

                    if pa['id'] in combo_partner_account_bet_list:
                        combo_bets = []
                        for rw in combo_partner_account_bet_list[pa['id']]:
                            if str(rw.combo_bet_id) not in combo_bets:
                                combo_bets.append(str(rw.combo_bet_id))

                        for cb in combo_bets:
                            combo = ComboBets.objects.get(id=cb)
                            if combo.settlement_date_created:
                                combo = ComboBets.objects.get(id=cb)
                                if combo.status == 'confirmed' or combo.status == 'settled':
                                    partner_confirmed_amount += combo.combo_amount
                                    partner_total_confirmed += 1
                                elif combo.status == 'cancelled':
                                    partner_cancel_amount +=combo.combo_amount
                                    partner_total_cancel += 1

                                if combo.result:
                                    settlement = combo.result
                                    if combo.result == 'win':
                                        company_win_loss += (round(combo.winnings,2) - combo.combo_amount)
                                    else:
                                        company_win_loss += (-combo.combo_amount)

            partner.append({
                'id' : row.id,
                'partner_code' : row.partner_code,
                'confirm_amount' : partner_confirmed_amount,
                'cancel_amount' : partner_cancel_amount,
                'confirm_wager' : partner_total_confirmed,
                'cancel_wager' : partner_total_cancel,
                'company_win_loss' : company_win_loss
            })

        return Response(partner, status=status.HTTP_200_OK)

    @staticmethod
    def _get_partner_account_bets_summary(bets):
        summary = {
            'cancel_amount': 0,
            'confirmed_amount': 0,
            'cancel_count': 0,
            'confirmed_count': 0,
            'win_amount': 0,
            'draw_amount': 0
        }

        for bet in bets:
            if bet['status'] == 'cancelled':  # TODO: constants!
                summary['cancel_amount'] += bet.bet_amount
                summary['cancel_count'] += 1
            elif bet['status'] in ['confirmed', 'settled']:
                summary['confirmed_amount'] += bet.bet_amount
                summary['confirmed_count'] += 1

            if bet['result'] == 'win':
                summary['win_amount'] += round(bet.winnings, 2)
            elif bet['result'] == 'draw':
                summary['draw_amount'] += bet.bet_amount

        return summary


class WagerEnquiryViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated, IsAdminUser,]
    queryset = BetPlacement.objects.all()

    def list(self, request):
        response = {}

        q_serializer = WagerEnquiryQueryParamSerializer(
            data=request.query_params
        )
        q_serializer.is_valid(raise_exception=True)
        validated_data = q_serializer.validated_data

        from_date = validated_data.get('from_date')
        to_date = validated_data.get('to_date')
        partner_id = validated_data.get('partner_id')
        member_code = validated_data.get('member_code')
        bet_id = validated_data.get('bet_id')
        game_type_id = validated_data.get('game_type_id')
        wager_no = validated_data.get('wager_no')
        event_id = validated_data.get('event_id', False)
        enquiry_status = validated_data.get('status')
        ticket_type = validated_data.get('ticket_type')

        queryset = BetPlacement.objects.all()
        combo_bets = ComboBets.objects.all()

        if wager_no:
            wager_queryset = queryset.filter(id=wager_no)

            if not wager_queryset:
                queryset = queryset.filter(combo_bet_id=wager_no)
            else:
                queryset = wager_queryset

        if bet_id:
            queryset = queryset.filter(id=bet_id)

        if ticket_type:
            if ticket_type in ['live', 'db']:
                queryset = queryset.filter(ticket_type=ticket_type).allow_filtering()

        start_date = None
        end_date = None
        if from_date and to_date:
            start_date = datetime.strptime('{} 00:00:00'.format(from_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.strptime('{} 23:59:59'.format(to_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)

            if 'wager-report-transaction' in request.build_absolute_uri():
                queryset = queryset.filter(settlement_date_created__gte=start_date, settlement_date_created__lte=end_date).allow_filtering()
            else:
                queryset = queryset.filter(date_created__gte=start_date, date_created__lte=end_date).allow_filtering()

        if partner_id:
            queryset = queryset.filter(partner_id=partner_id).allow_filtering()

        if game_type_id:
            queryset = queryset.filter(game_type_id=game_type_id).allow_filtering()

        if member_code:
            tolower = member_code.lower()
            toupper = member_code.upper()

            mcode = queryset.filter(member_code=tolower).allow_filtering()
            if not mcode:
                queryset = queryset.filter(member_code=toupper).allow_filtering()
            else:
                queryset = mcode

        if event_id:
            try:
                int(event_id)
                queryset = queryset.filter(event_id=event_id).allow_filtering()
            except ValueError:
                raise ParseError('Event id is invalid.')

        if enquiry_status:
            if enquiry_status == 'unsettled':
                queryset = queryset.filter(status='confirmed').allow_filtering()
            if enquiry_status == 'settled':
                queryset = queryset.filter(status='settled').allow_filtering()

        bet_data = []
        combo_data = []
        combo_bets = {}
        event_ids = []
        odds_ids = []

        for row in queryset.limit(None):
            if row.event_id not in event_ids:
                event_ids.append(row.event_id)

            if row.odds_id not in odds_ids:
                odds_ids.append(row.odds_id)

            if not row.combo_status:
                data = {**dict(row), **{'event_ids' : event_ids, 'odds_ids' : odds_ids}}
                bet_data.append(data)
            elif row.combo_status:
                combo_bet_id = str(row.combo_bet_id)
                if combo_bet_id not in combo_bets:
                    combo_bets[combo_bet_id] = []
                combo_bets[combo_bet_id].append(row)

        for cb in combo_bets:
            combo = ComboBets.objects.get(id=cb)
            if ticket_type and ticket_type != combo.ticket_type:
                continue

            if 'wager-report-transaction' not in request.build_absolute_uri():
                for rw in combo_bets[cb]:
                    combo_dict = dict(rw)
                    combo_bet = dict(combo)
                    combo_bet.pop('id')
                    combo_bet.pop('status')
                    combo_bet.pop('cancel_date')
                    combo_bet.pop('result')
                    combo_bet.pop('settlement_date_created')
                    combo_bet.pop('date_created')
                    combo_bet.pop('partner_account', None)
                    combo_data.append({**combo_dict, **combo_bet, **{'event_ids' : event_ids, 'odds_ids' : odds_ids}})
            else:
                cb_settlement_date = combo.settlement_date_created
                if cb_settlement_date and (
                    cb_settlement_date < start_date
                    or cb_settlement_date > end_date
                ):
                    continue

                combo_bet = dict(combo)
                combo_bt_first = None

                if combo_bet['result']:
                    combo_bt_first = next(
                        (
                            bet for bet in combo_bets[cb]
                            if bet.result == combo_bet['result']
                        ),
                        None
                    )
                    if not combo_bt_first:
                        combo_bt_first = BetPlacement.objects.filter(
                            combo_bet_id=cb,
                            result=combo_bet['result']
                        ).allow_filtering().limit(1).first()
                elif combo_bet['status'] == 'cancelled':
                    combo_bt_first = next(
                        (
                            bet for bet in combo_bets[cb]
                            if bet.status == 'cancelled'
                        ),
                        None
                    )
                    if not combo_bt_first:
                        combo_bt_first = BetPlacement.objects.filter(
                            combo_bet_id=cb,
                            status='cancelled'
                        ).allow_filtering().limit(1).first()
                else:
                    combo_bt_first = (
                        combo_bets[cb][0]
                        if combo_bets[cb] else None
                    )

                if not combo_bt_first:
                    continue
                combo_dict = dict(combo_bt_first)
                if combo_bt_first.event_id not in event_ids:
                    event_ids.append(combo_bt_first.event_id)
                if combo_bt_first.odds_id not in odds_ids:
                    event_ids.append(combo_bt_first.odds_id)
                combo_data.append({**combo_dict, **combo_bet, **{'event_ids' : event_ids, 'odds_ids' : odds_ids}})

        serializer = WagerEnquirySerializer([*bet_data, *combo_data], context={'request': request})
        data = serializer.data
        if type(data) == list:
            def key_creator(item):
                dt = item.pop('datetime_timestamp', 0)
                val = '{}{}'.format(item.get('event_id'), int(dt))
                return int(val)

            data.sort(key=key_creator)
        return Response(data, status=status.HTTP_200_OK)
