from .serializer import *
from .models import *
import requests, json
from datetime import datetime, tzinfo, timedelta
from django.shortcuts import render
from django.contrib.auth import authenticate
from django.http import Http404
from django.core.exceptions import ObjectDoesNotExist
from rest_framework.parsers import JSONParser
from rest_framework import filters
from rest_framework import viewsets, mixins, filters, status
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.decorators import detail_route, list_route
from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from partner.filters import PartnerAccountFilter, CancelBetsFilter
from report.serializers import WagerEnquirySerializer
from competition.models import ResultProcessing
from esports.authentication import *
from cass.models import *
from cassandra.cluster import Cluster
from django.conf import settings
from rest_framework.permissions import AllowAny
from django.db import connection
from django.db.models import Max, Min, Count, Sum
from django.core.paginator import Paginator, InvalidPage
from django.utils.http import urlencode
import re
from math import ceil
import logging


LOGGER = logging.getLogger(__name__)


class GameTokenViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    List all partners, create and update partner.
    """
    model = Partner
    authentication_classes = (GameTokenAuthentication, )
    serializer_class = PartnerSerializer
    queryset = Partner.objects.all()

    def list(self, request):
        response = {
            'operator_id' : request.user.id,
            'callback' : str(request.user.callback)
        }
        return Response(response, status=status.HTTP_200_OK)

class TokenValidateViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    List all partners, create and update partner.
    """
    model = Partner
    authentication_classes = (NoAuthentication, )
    serializer_class = PartnerSerializer
    queryset = Partner.objects.all()

    def retrieve(self, request, pk):
        UUID_PATTERN = re.compile(r'^[\da-f]{8}-([\da-f]{4}-){3}[\da-f]{12}$', re.IGNORECASE)

        if UUID_PATTERN.match(pk):
            try:
                partner = Partner.objects.get(auth_token=pk)
                return Response({'token' : pk}, status=status.HTTP_200_OK)
            except ObjectDoesNotExist:
                response = {'errors' : 'Token is invalid.'}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)
        response = {'errors' : 'Token is invalid.'}
        return Response(response, status=status.HTTP_400_BAD_REQUEST)

class PartnerViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all partners, create and update partner.
    """
    model = Partner
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = PartnerSerializer
    queryset = Partner.objects.all()

class PartnerAccountV2ViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all partners account, create and update accounts.
    """
    model = PartnerAccount
    permission_classes = [IsAuthenticated, IsAdminUser,]
    filter_class = PartnerAccountFilter
    serializer_class = PartnerAccountSerializer
    queryset = PartnerAccount.objects.filter(status=True)

    def dictfetchall(self, cursor):
        columns = [col[0] for col in cursor.description]
        return [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    def retrieve(self, request, pk):
        self.queryset = PartnerAccount.objects.filter(pk=pk,status=True)
        if self.queryset.count() == 0:
            raise Http404
        partner_account = self.list(request, True)
        return Response(next(iter(partner_account)), status=status.HTTP_200_OK)

    def list(self, request, callback=False):
        partner_account = []
        queryset = self.queryset

        from timeit import default_timer as start_timer
        start = start_timer()

        wallet_balance_sorting = request.query_params.get('wallet_balance_sorting', '')
        member_code = request.query_params.get('member_code')
        partner_id = request.query_params.get('partner_id')
        category_id = request.query_params.get('category_id')
        from_balance = request.query_params.get('from_balance')
        to_balance = request.query_params.get('to_balance')
        page = request.query_params.get('page', 1)
        joined_date = request.query_params.get('joined_date')

        size = 50
        start_page = 0
        next_page = None
        previous_page = None

        if wallet_balance_sorting:
            if wallet_balance_sorting.upper() == 'ASC':
                wallet_balance_sorting = 'ORDER BY wallet_balance ASC'
            elif wallet_balance_sorting.upper() == 'DESC':
                wallet_balance_sorting = 'ORDER BY wallet_balance DESC'

        if member_code:
            queryset = queryset.filter(member_code=member_code)

        if partner_id:
            queryset = queryset.filter(partner_account__id=partner_id)

        if category_id:
            queryset = queryset.filter(category__id=category_id)

        if joined_date:
            try:
                start_date = datetime.datetime.strptime(joined_date, '%Y-%m-%d') - timedelta(hours=8)
                end_date = start_date + timedelta(hours=23, minutes=59, seconds=59)
                queryset = queryset.filter(date_created__range=[start_date, end_date])
            except ValueError:
                raise ParseError('Invalid joined_date parameter.')

        total = queryset.aggregate(total_wallet_balance=Sum('balance_partner_account__balance'))

        if from_balance and to_balance:
            try:
                queryset = queryset.values('id').annotate(
                                total_wallet_balance=Sum('balance_partner_account__balance')
                            ).filter(total_wallet_balance__range=[int(from_balance), int(to_balance)])
                total['total_wallet_balance'] = sum(queryset.values_list('total_wallet_balance', flat=True))
            except ValueError:
                raise ParseError('from_balance/to_balance is invalid.')

        count = queryset.count()
        start_page = 0 if int(page) == 1 else int(size) * int(page) - int(size)

        ids_queryset = (
                queryset
                .values_list('id', flat=True)
                [start_page:start_page+size]
        )
        ids = ','.join(map(str, ids_queryset))

        LOGGER.debug(
            'Time here 1: %s , %s',
            start_timer()-start, ids_queryset.count()
        )
        start = start_timer()

        if ids:
            with connection.cursor() as cursor:
                sql = """
                    SELECT
                        *,
                        ifnull((ifnull(winnings,0)-total_stake),0) as winloss,
                        ifnull(round((((ifnull(winnings,0) - total_stake) / total_stake)*100),2),0) as margin
                    FROM (
                        SELECT
                            pa.id as id,
                            limit_amount_per_event,
                            category_name as category,
                            member_code,
                            pa.status,
                            color_code as account_color,
                            bet_amount_pause,
                            token,
                            p.name as partner_account,
                            remarks,
                            pa.date_created as join_date,
                            max_ticket_count,
                            wallet_balance,
                            l.last_action,
                            l.last_action_datetime,

                            ifnull(sum(CASE WHEN t.transaction_type = 'win' THEN t.amount ELSE 0 END),0) as winnings,
                            ifnull(count(distinct(CASE WHEN settlement_status IS NULL THEN reference_no END)),0) as total_pending_tickets,
                            ifnull(sum(CASE WHEN settlement_status = 'settled' AND transaction_type = 'bet' THEN amount END),0) as total_stake,
                            ifnull(count(CASE WHEN settlement_status = 'settled' AND transaction_type = 'bet' THEN amount END),0) as total_num_ticket
                        FROM
                            partner_account pa
                            LEFT OUTER JOIN (
                                    SELECT member_id, sum(balance) as wallet_balance FROM transaction_balance WHERE member_id IN ({0}) GROUP by member_id
                                ) as wa
                                ON pa.id =  wa.member_id
                            LEFT OUTER JOIN (
                                    SELECT t.member_id, t.date_created as last_action_datetime, t.transaction_type as last_action
                                    FROM transaction t,
                                        (
                                            SELECT
                                                member_id, max(date_created) as last_action_datetime
                                            FROM transaction
                                            WHERE transaction_type IN ('deposit', 'withdraw', 'bet')
                                                AND member_id IN ({0})
                                            GROUP BY member_id
                                        ) as temp
                                    WHERE t.member_id = temp.member_id
                                    AND t.member_id IN ({0})
                                    AND t.date_created = temp.last_action_datetime
                                ) l
                                ON pa.id = l.member_id
                            LEFT JOIN transaction t ON pa.id = t.member_id
                            LEFT JOIN competition_odds co ON t.odd_id = co.id,
                            account_category ac,
                            partner p
                        WHERE pa.category_id = ac.id
                        AND pa.partner_account_id = p.id
                        AND pa.id IN ({0})
                        GROUP BY pa.id, l.last_action
                        {1}
                    ) partner_aggregated_numbers
                """.format(ids, wallet_balance_sorting)

                parameters = {}
                for rq in request.query_params:
                    params = request.query_params.get(rq)
                    if rq != 'page':
                        parameters.update({
                            rq : params
                    })

                url_page = '&page=' if len(parameters) > 0 else '?page='
                url_params = urlencode(parameters)

                total_pages = ceil(count / size)
                full_url = request.build_absolute_uri()

                if count > size:
                    next_page = '{}{}{}'.format(full_url,url_page,int(page)+1) if int(page) == 1 else re.sub('page=[0-9]*$','page={}'.format(int(page)+1), full_url) if total_pages > int(page)+1 else None
                    previous_page = re.sub('page=[0-9]*$','page={}'.format(int(page)-1), full_url) if int(page) > 1 else None

                LOGGER.debug('Time here 2: %s', start_timer()-start)
                start = start_timer()

                cursor.execute(sql)
                desc = cursor.description
                res = [dict(zip([col[0] for col in desc], row)) for row in cursor.fetchall()]

                LOGGER.debug('Time here 3: %s', start_timer()-start)
                start = start_timer()

                for row in res:
                    wallet_balance = row.get('wallet_balance') if row.get('wallet_balance') else 0

                    pdata = {
                            'id' : row.get('id'),
                            'partner_account' : row.get('partner_account'),
                            'category' : row.get('category'),
                            'remarks' : row.get('remarks'),
                            'member_code' : row.get('member_code'),
                            'status' : True if row.get('status') == 1 else False,
                            'account_color' : row.get('account_color'),
                            'token' : row.get('token'),
                            'wallet_balance' : wallet_balance,
                            'max_ticket_count' : row.get('max_ticket_count'),
                            'total_num_ticket' : row.get('total_num_ticket'),
                            'total_pending_tickets' : row.get('total_pending_tickets'),
                            'total_stake' : row.get('total_stake'),
                            'winloss' : row.get('winloss'),
                            'margin' : row.get('margin'),
                            'bet_amount_pause' : row.get('bet_amount_pause'),
                            'limit_amount_per_event': row.get('limit_amount_per_event'),
                            'last_action' : row.get('last_action'),
                            'date_created' : row.get('join_date').isoformat() + 'Z',
                            'last_action_datetime' : row.get('last_action_datetime').isoformat() + 'Z' if row.get('last_action_datetime') else None
                    }

                    if from_balance and to_balance:
                        if int(from_balance) <= wallet_balance <= int(to_balance):
                            partner_account.append(pdata)
                        continue

                    partner_account.append(pdata)

                if callback:
                    return partner_account

        LOGGER.debug('Time here 4: %s', start_timer()-start)
        start = start_timer()
        data = {
            'count': count,
            'next_page': next_page,
            'total_wallet_balance' : total['total_wallet_balance'],
            'previous_page': previous_page,
            'results' : partner_account
        }

        return Response(data, status=status.HTTP_200_OK)

class PartnerAccountViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all partners account, create and update accounts.
    """
    model = PartnerAccount
    permission_classes = [IsAuthenticated, IsAdminUser,]
    filter_class = PartnerAccountFilter
    serializer_class = PartnerAccountSerializer
    queryset = PartnerAccount.objects.filter(status=True)

    def retrieve(self, request, pk):
        self.queryset = PartnerAccount.objects.filter(pk=pk,status=True)
        if self.queryset.count() == 0:
            raise Http404
        partner_account = self.list(request, True)
        return Response(next(iter(partner_account)), status=status.HTTP_200_OK)

    def list(self, request, callback=False):
        partner_account = []
        queryset = self.queryset

        member_code = request.query_params.get('member_code')
        partner_id = request.query_params.get('partner_id')
        category_id = request.query_params.get('category_id')
        from_balance = request.query_params.get('from_balance')
        to_balance = request.query_params.get('to_balance')

        if member_code:
            queryset = queryset.filter(member_code=member_code)

        if partner_id:
            queryset = queryset.filter(partner_account__id=partner_id)

        if category_id:
            queryset = queryset.filter(category__id=category_id)

        if from_balance and to_balance:
            try:
                int(from_balance)
                int(to_balance)
            except ValueError:
                raise ParseError('from_balance/to_balance is invalid.')

        ids = ','.join(map(str, queryset.values_list('id',flat=True)))
        if ids:
            cursor = connection.cursor()

            sql = """SELECT * ,
                        pa.id as partner_account_id,
                        pa.date_created as join_date,
                        (SELECT transaction_type FROM transaction WHERE member_id=pa.id AND transaction_type IN ('deposit', 'withdraw', 'bet')
                         ORDER BY transaction_id DESC LIMIT 1) as last_action,
                        (SELECT date_created FROM transaction WHERE member_id=pa.id AND transaction_type IN ('deposit', 'withdraw', 'bet')
                         ORDER BY transaction_id DESC LIMIT 1) as last_action_datetime,
                        (SELECT sum(balance)  FROM transaction_balance where member_id = pa.id
                         GROUP by member_id) as wallet_balance,
                        ifnull(pending_ticket,0) as total_pending_tickets,
                        ifnull(b.num_ticket+ifnull(pending_ticket,0),0) as total_num_ticket,
                        ifnull(b.bet_amount,0) as total_stake,
                        ifnull((ifnull(w.winnings,0)-b.bet_amount),0) as winloss,
                        ifnull(round((((ifnull(w.winnings,0)-b.bet_amount) / b.bet_amount)*100),2),0) as margin
                    FROM partner_account pa
                    LEFT JOIN partner pt ON pt.id = pa.partner_account_id
                    LEFT JOIN account_category ac ON ac.id = pa.category_id
                    LEFT JOIN (
                        SELECT member_id, count(reference_no) as pending_ticket
                        FROM (  SELECT member_id, reference_no
                                FROM transaction t, competition_odds co
                                WHERE t.odd_id = co.id AND settlement_status IS NULL
                                GROUP BY member_id, reference_no HAVING count(reference_no) = 1) p
                        GROUP BY member_id) p
                    ON pa.id = p.member_id
                    LEFT JOIN (
                        SELECT member_id, sum(amount) as bet_amount, count(*) as num_ticket
                        FROM transaction t, competition_odds co
                        WHERE t.odd_id = co.id AND settlement_status = 'settled' AND transaction_type = 'bet'
                        GROUP BY member_id) b
                    ON pa.id = b.member_id
                    LEFT JOIN (
                        SELECT member_id, sum(amount) as winnings
                        FROM transaction
                        WHERE transaction_type = 'win'
                        GROUP BY member_id) w
                    ON pa.id = w.member_id
                    WHERE pa.id IN ({})
                    ORDER BY pa.id ASC""".format(ids)
            cursor.execute(sql)
            desc = cursor.description

            for row in cursor.fetchall():
                raw = dict(zip([col[0] for col in desc], row))
                wallet_balance = raw.get('wallet_balance') if raw.get('wallet_balance') else 0

                data = {
                        'id' : raw.get('partner_account_id'),
                        'partner_account' : raw.get('name'),
                        'category' : raw.get('category_name'),
                        'remarks' : raw.get('remarks'),
                        'member_code' : raw.get('member_code'),
                        'status' : True if raw.get('status') == 1 else False,
                        'account_color' : raw.get('color_code'),
                        'token' : raw.get('token'),
                        'wallet_balance' : wallet_balance,
                        'max_ticket_count' : raw.get('max_ticket_count'),
                        'total_num_ticket' : raw.get('total_num_ticket'),
                        'total_pending_tickets' : raw.get('total_pending_tickets'),
                        'total_stake' : raw.get('total_stake'),
                        'winloss' : raw.get('winloss'),
                        'margin' : raw.get('margin'),
                        'bet_amount_pause' : raw.get('bet_amount_pause'),
                        'last_action' : raw.get('last_action'),
                        'date_created' : raw.get('join_date').isoformat() + 'Z',
                        'last_action_datetime' : raw.get('last_action_datetime').isoformat() + 'Z' if raw.get('last_action_datetime') else None
                }

                if from_balance and to_balance:
                    if int(from_balance) <= wallet_balance <= int(to_balance):
                        partner_account.append(data)
                    continue

                partner_account.append(data)


        if callback:
            return partner_account

        return Response(partner_account, status=status.HTTP_200_OK)

class MemberAccountViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    model = PartnerAccount
    authentication_classes = (NoAuthentication, )
    filter_class = PartnerAccountFilter
    serializer_class = MemberAccountSerializer
    queryset = PartnerAccount.objects.all()

    def list(self, request):
        request_params = request.query_params
        operator_id = request_params.get('operator_id', False)
        loginName = request_params.get('loginName', False)

        if operator_id and loginName:

            try:
                partner = Partner.objects.get(id=operator_id)
                partner_account = PartnerAccount.objects.filter(partner_account__id=operator_id,member_code=loginName).first()

                if partner_account:
                    partner_token = PartnerToken.objects.create(**{'partner_account' : partner_account})
                    serializer = MemberAccountSerializer(partner_account, many=False)
                else:
                    partner_account = PartnerAccount.objects.create(**{'partner_account' : partner, 'member_code' : loginName})
                    partner_token = PartnerToken.objects.create(**{'partner_account' : partner_account})
                    serializer = MemberAccountSerializer(partner_account, many=False)

                return Response(serializer.data, status=status.HTTP_200_OK)
            except ObjectDoesNotExist:
                response = {'errors' : 'operator_id is invalid.'}
                return Response(response, status=status.HTTP_400_BAD_REQUEST)
        else:
            response = {'errors' : 'operator_id and loginName parameters are required.'}
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

class AccountCategoryViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all partners account, create and update accounts.
    """
    model = AccountCategory
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = AccountCategorySerializer
    queryset = AccountCategory.objects.all()

class BetsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = Bets
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = BetSerializer
    queryset = Bets.objects.all()

    def create(self, request):
        headers = {'content-type': 'application/json'}
        url = 'http://13.251.99.15:7001/joinPush'

        response = {}

        bulk = isinstance(request.data, list)

        obj = []

        if bulk:
            errors = []
            for data in request.data:
                serializer = BetSerializer(data=data, context={'request': request})
                if serializer.is_valid():
                    serializer.save()
                    obj.append(serializer.data)
                else:
                    response['errors'] = serializer.errors
                    errors.append(serializer.errors)
                    #return error if data didn't passed the serialization.
                    return Response(response, status=status.HTTP_400_BAD_REQUEST)

            for row in obj:
                odds_data = {"room" : "odds", "event": "update", "data" : row.pop('odds') }
                bet_data = {"room": "bets", "event": "order", "data": row }

                bet_push = requests.post(url, json=bet_data)
                odds_push = requests.post(url, json=odds_data)

            return Response(obj, status=status.HTTP_201_CREATED)

        else:
            serializer = BetSerializer(data=request.data, context={'request': request})
            if serializer.is_valid():
                serializer.save()

                odds_data = {"room" : "odds", "event": "update", "data" : serializer.data.pop('odds') }
                bet_data = {"room": "bets", "event": "order", "data": serializer.data }
                bet_push = requests.post(url, json=bet_data)
                odds_push = requests.post(url, json=odds_data)

                return Response(serializer.data, status=status.HTTP_201_CREATED)
            response['errors'] = serializer.errors
            #return error if data didn't passed the serialization.
            return Response(response, status=status.HTTP_400_BAD_REQUEST)

class CancelledBetsViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Bets
    permission_classes = [IsAuthenticated, IsAdminUser,]
    filter_class = CancelBetsFilter
    serializer_class = WagerEnquirySerializer
    queryset = Bets.objects.filter(status="confirmed")

    def datevalidation(self, start_date, end_date):
        if not start_date and not end_date:
            raise ParseError('Date range is missing.')

        if not start_date:
            raise ParseError('Date from is missing.')

        if not end_date:
            raise ParseError('Date to is missing.')

        if end_date < start_date:
            raise ParseError('Invalid date range.')

    def list(self, request):
        partner_id = request.query_params.get('partner_id', False)
        game_type_id = request.query_params.get('game_type_id', False)
        member_code = request.query_params.get('member_code', False)
        start_date = request.query_params.get('date_from', False)
        end_date = request.query_params.get('date_to', False)
        wager_no = request.query_params.get('wager_no', False)

        queryset = Bets.objects.filter(status="confirmed")

        if partner_id:
            queryset = queryset.filter(partner_account__partner_account__id=partner_id)

        if game_type_id:
            queryset = queryset.filter(odds_id__event__competition__game_type__id=game_type_id)

        if member_code:
            queryset = queryset.filter(partner_account__member_code=member_code)

        if wager_no:
            queryset = queryset.filter(bet_id=wager_no)

        if  start_date and end_date:
            self.datevalidation(start_date, end_date)

            start_date = datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S')
            end_date = datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S')
            queryset = queryset.filter(date_created__range=[start_date, end_date])

        serializer = WagerEnquirySerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class MarketSettlementViewSet(mixins.UpdateModelMixin, viewsets.GenericViewSet):
    model = Odds
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MarketSettlementSerializer
    queryset = Odds.objects.filter(status='resulting')

class BetSettlement(mixins.RetrieveModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = ResultProcessing
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = BetSettlementSerializer
    queryset = ResultProcessing.objects.all()

class PartnerAccountSettingViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = PartnerAccountSetting
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = PartnerAccountSettingSerializer
    queryset = PartnerAccountSetting.objects.all()

    def retrieve(self, request, pk):
        response = {}

        try:
            settings = PartnerAccountSetting.objects.get(partner_account=pk)
            serializer = PartnerAccountSettingSerializer(settings)
            return Response(serializer.data,status=status.HTTP_200_OK)
        except ObjectDoesNotExist:
            raise Http404

class PartnerTokenViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = PartnerToken
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = PartnerTokenSerializer
    queryset = PartnerToken.objects.all()

class NotificationsViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):

    model = Notifications
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = NotificationsSerializer
    queryset = Notifications.objects.all().order_by('-notification_datetime')

class MemberOnlineViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):

    model = Partner
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = MemberOnlineSerializer
    queryset = Partner.objects.filter(status=True)

    def list(self, request):
        queryset = self.get_queryset()
        ids = ','.join(map(str, queryset.values_list('id', flat=True)))

        if ids:
            cursor = connection.cursor()
            sql = """SELECT name, temp.*
                     FROM partner p, (SELECT partner_id, channel, count(distinct(member_code)) as channel_count
                                      FROM partner_member_log pml
                                      WHERE log_datetime >= DATE_SUB(NOW(), INTERVAL 10 MINUTE)
                                      GROUP BY partner_id, channel) temp
                     WHERE p.id = temp.partner_id"""

            cursor.execute(sql)
            desc = cursor.description
            channel_count = []
            from collections import ChainMap
            for row in cursor.fetchall():
                raw = dict(zip([col[0] for col in desc], row))
                channel_count.append({
                    'partner_name' : raw.get('name'),
                    'partner_id' : raw.get('partner_id'),
                    'channel': raw.get('channel'),
                    'channel_count' : raw.get('channel_count')
                })

            partners = []

            for rw in queryset:

                channels = ['web', 'wap' , 'mobile']
                partner_channels_count = [cc for cc in channel_count if cc.get('partner_id') == rw.id]
                partner_channels = []

                for ch in channels:
                    count = ChainMap(*[cc for cc in partner_channels_count if cc.get('channel') == ch])
                    if len(count) > 0:
                        partner_channels.append({ch : count['channel_count']})
                    else:
                        partner_channels.append({ch : 0})

                partners.append({
                    'partner_id' : rw.id,
                    'partner_name' : rw.name,
                    'partner_channels' : partner_channels

                })

        return Response(partners,status=status.HTTP_200_OK)
