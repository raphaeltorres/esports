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
from report.serializers.wager_enquiry import WagerEnquirySerializer
from report.serializers.query_params import WagerEnquiryQueryParamSerializer

class WagerEnquiryV2ViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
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
        combo_bet_ids = []
        combo_bet_data = {}
        event_ids = []
        odds_ids = []

        for row in queryset.limit(None):
            if row.event_id not in event_ids:
                event_ids.append(row.event_id)

            if row.odds_id not in odds_ids:
                odds_ids.append(row.odds_id)

            if not row.combo_status:
                data = {**dict(row), **{'event_ids' : event_ids, 'odds_ids' : odds_ids}}
                bet_data.append(dict(row))
            elif row.combo_status:
                combo_bet_id = str(row.combo_bet_id)

                if combo_bet_id not in combo_bet_ids:
                    combo_bet_ids.append(combo_bet_id)

                if combo_bet_id not in combo_bets:
                    combo_bets[combo_bet_id] = []
                combo_bets[combo_bet_id].append(row)

        if combo_bet_ids:
            cbs = ComboBets.objects.filter(id__in=combo_bet_ids)
            for combo in cbs:
                cb_id = str(combo.id)
                if cb_id not in combo_bet_data:
                    combo_bet_data[cb_id] = []
                combo_bet_data[cb_id].append(combo)

            for cb in combo_bets:
                combo = next(iter(combo_bet_data[cb]))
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
                        combo_data.append({**combo_dict, **combo_bet, **{'event_ids' : event_ids, 'odds_ids' : odds_ids}})
                else:
                    combo_bet = dict(combo)
                    combo_bt = queryset.filter(combo_bet_id=cb).allow_filtering()

                    if combo_bet['status'] == 'cancelled':
                        combo_bt = queryset.filter(combo_bet_id=cb, status='cancelled').allow_filtering()

                    if combo_bet['result']:
                        combo_bt = queryset.filter(combo_bet_id=cb,result=combo_bet['result']).allow_filtering()

                    combo_bt_first = combo_bt.first()
                    if not combo_bt_first:
                        continue
                    combo_dict = dict(combo_bt_first)
                    combo_data.append({**combo_dict, **combo_bet, **{'event_ids' : event_ids, 'odds_ids' : odds_ids}})

        serializer = WagerEnquirySerializer([*bet_data, *combo_data], context={'request': request})

        return Response(serializer.data, status=status.HTTP_200_OK)
