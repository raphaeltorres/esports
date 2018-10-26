from django.shortcuts import render
from rest_framework import viewsets, mixins, filters, status
from rest_framework.generics import CreateAPIView, GenericAPIView, ListAPIView
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ParseError
from partner.models import PartnerAccount, PartnerToken
from .serializer import *
from .filters import *
import datetime
from esports.authentication import *
from rest_framework import serializers
from django.db import connection

class CashLogViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    List all of member cash log
    """
    model = Transaction
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = TransferSearchSerializer
    queryset = Transaction.objects.all()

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
        member_code = request.query_params.get('member_code', False)
        partner_id = request.query_params.get('partner_id', False)
        start_date = request.query_params.get('from_date', False)
        end_date = request.query_params.get('to_date', False)
        cash_log = []

        queryset = self.get_queryset()

        if partner_id:
            queryset = queryset.filter(member__partner_account__id=partner_id)
       
        if member_code:
            queryset = queryset.filter(member__member_code=member_code)

        if  start_date and end_date:
            self.datevalidation(start_date, end_date)
            start_date = datetime.datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(date_created__range=[start_date, end_date])
        
        ids = ','.join(map(str, queryset.values_list('transaction_id', flat=True)))

        if ids:
            cursor = connection.cursor()

            sql = """SELECT * FROM transaction WHERE transaction_id in ({}) 
                     ORDER BY date_created ASC""".format(ids)

            sql = """SELECT 
                        t.date_created,
                        t.reference_no,
                        t.currency,
                        t.amount,
                        t.transaction_type,
                        t.description,
                        tb.date_created as transaction_balance_date,
                        tb.balance as tb_balance,
                        tb.currency as tb_currency,
                        e.id as event_id,
                        e.name as event_name,
                        c.name as competition_name,
                        co.game_market_name as game_market_name,
                        LOWER(bstd.name)  as bet_selection
                    FROM transaction t
                    LEFT JOIN transaction_balance tb
                    ON tb.transaction_id_id = t.transaction_id
                    LEFT JOIN competition_odds co
                    ON co.id = t.odd_id

                    LEFT JOIN event e
                    ON e.id = co.event_id

                    LEFT JOIN competition c
                    ON c.id = e.competition_id

                    LEFT JOIN bet_type bt
                    ON bt.id = co.bet_type_id

                    LEFT JOIN bet_selection_type bst
                    ON bst.bet_type_id = bt.id

                    LEFT JOIN bet_selection_type_details bstd
                    ON bstd.id = bst.bet_selection_type_details_id

                    WHERE transaction_id in ({}) and transaction_type != 'unsettle'
                    ORDER BY date_created ASC""".format(ids)

            cursor.execute(sql)
            desc = cursor.description

            for row in cursor.fetchall():
                raw = dict(zip([col[0] for col in desc], row))
                cash_log.append({
                    # 'transaction_id' : raw.get('transaction_id'),
                    # 'internal_ref_no' : raw.get('internal_ref_no'),
                    'transaction_type' : raw.get('transaction_type'),
                    'description' : raw.get('description'),
                    'currency' : raw.get('tb_currency'),
                    'amount' : raw.get('tb_balance'),
                    # 'status' : raw.get('status'),
                    'reference_no' : raw.get('reference_no'),
                    'transaction_date' : raw.get('date_created'),
                    # 'odds_id' : raw.get('odd_id'),
                    # 'operator_id' : raw.get('operator_id')
                    'event_name' : raw.get('event_name'),
                    'event_id' : raw.get('event_id'),
                    'competition_name' : raw.get('competition_name'),
                    'game_market_name' : raw.get('game_market_name'),
                    'bet_selection' : raw.get('bet_selection')
                })

        return Response(cash_log, status=status.HTTP_200_OK)

class TransferSearchViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    List all of transactions
    """
    model = Transaction
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = TransferSearchSerializer
    queryset = Transaction.objects.filter(transaction_type__in=['deposit, withdraw']).order_by('-date_created')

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
        partner = request.query_params.get('partner', False)
        tstatus = request.query_params.get('status', False)
        transaction_type = request.query_params.get('transaction_type', False)
        start_date = request.query_params.get('date_from', False)
        end_date = request.query_params.get('date_to', False)
        member = request.query_params.get('member_code', False)
        reference_no = request.query_params.get('transfer_ref', False)

        queryset = Transaction.objects.filter(transaction_type__in=['deposit','withdraw'])

        if  start_date and end_date:
            self.datevalidation(start_date, end_date)
            start_date = datetime.datetime.strptime('{} 00:00:00'.format(start_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            end_date = datetime.datetime.strptime('{} 23:59:59'.format(end_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
            queryset = queryset.filter(date_created__range=[start_date, end_date])

        if transaction_type:
            if transaction_type.lower() == 'in':
                transaction_type = 'deposit'
            elif transaction_type.lower() == 'out':
                transaction_type = 'withdraw'

            queryset = queryset.filter(transaction_type=transaction_type)

        if partner:
            queryset = queryset.filter(member__partner_account__id=partner)

        if member:
            queryset = queryset.filter(member__member_code=member)

        if reference_no:
            queryset = queryset.filter(internal_ref_no=reference_no)

        ids = ','.join(map(str, queryset.values_list('transaction_id', flat=True)))
        transaction = []

        if ids:
            con = connection.cursor()
            sql = """SELECT 
                        transaction_id,
                        internal_ref_no,
                        transaction_type,
                        amount,
                        tr.currency,
                        tr.status,
                        tr.date_created,
                        tb.balance,
                        name,
                        member_code,
                        (SELECT SUM(balance) from transaction_balance where date_created <= tb.date_created and member_id=tr.member_id GROUP BY member_id) as running_balance
                    FROM transaction tr
                    LEFT JOIN transaction_balance tb ON tr.transaction_id = tb.transaction_id_id
                    LEFT JOIN partner_account pa ON tr.member_id = pa.id
                    LEFT JOIN partner ON partner.id = pa.partner_account_id
                    WHERE transaction_id in ({})
                    ORDER BY date_created DESC""".format(ids)
            
            con.execute(sql)
            desc = con.description
            balance = []
            
            for row in con.fetchall():
                raw = dict(zip([col[0] for col in desc], row))

                transaction.append({
                    'id' : raw.get('transaction_id'),
                    'reference_no' : raw.get('internal_ref_no'),
                    'partner_reference_no' : raw.get('internal_ref_no'),
                    'operator' : raw.get('name'),
                    'member_code' : raw.get('member_code'),
                    'currency' : raw.get('currency'),
                    'transaction_type' : raw.get('transaction_type'),
                    'transaction_date' : raw.get('date_created'),
                    'amount' : raw.get('amount'),
                    'status' : raw.get('status'),
                    'balance' : raw.get('running_balance')
                })

        # serializer = TransferSearchSerializer(queryset, many=True)
        return Response(transaction, status=status.HTTP_200_OK)

class TransferStatusViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    List all of transactions
    """
    model = Transaction
    permission_classes = [IsAuthenticated, IsAdminUser,]
    serializer_class = TransferStatusSerializer
    queryset = Transaction.objects.all()
    filter_class = TransferStatusFilter

    def list(self, request):
        reference_no = request.query_params.get('reference_no', False)
        operator_id = request.query_params.get('operator_id', False)

        queryset = Transaction.objects.all()
        
        if operator_id:
            queryset = queryset.filter(member__partner_account__id=operator_id)

        if reference_no:
            queryset = queryset.filter(reference_no=reference_no)

        serializer = TransferStatusSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class TransactionViewSet(mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all of transactions
    """
    model = Transaction
    authentication_classes = (GameTokenAuthentication, )
    serializer_class = TransactionSerializer
    queryset = Transaction.objects.all()

    def create(self, request):
        response = {}

        member = request.data.get('member')
        operator_id = request.data.get('operator_id')

        if operator_id:
            if isinstance(operator_id, str):
                if not operator_id.isnumeric():
                    return Response({'errors' : {'operator_id' : ['This field should be int id.']}}, status=status.HTTP_400_BAD_REQUEST)

            if int(operator_id) != request.user.id:
                return Response({'errors' : {'operator_id' : ['Invalid operator id.']}}, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({'errors' : {'operator_id' : ['This field is required.']}}, status=status.HTTP_400_BAD_REQUEST)

        if member:
            obj, created = PartnerAccount.objects.get_or_create(partner_account=request.user,member_code=member)

            if obj.freeze:
                return Response({'errors' : {'member' : ['Account is freezed. Withdraw is not allowed.']}}, status=status.HTTP_409_CONFLICT)
            
            if created:
                partner_token = PartnerToken.objects.create(**{'partner_account' : obj})
                token = partner_token.token

            data = {
                "member": obj.member_code,
                "operator_id": obj.partner_account.id,
                "amount": request.data.get('amount'),
                "reference_no": request.data.get('reference_no'),
                "transaction_type": request.data.get("transaction_type")
            }
            if request.data.get("description"):
                data.update({"description": request.data.get("description")})
            if request.data.get("currency"):
                data.update({"currency": request.data.get("currency")})
            # request.data['member'] = obj.member_code
            # request.data['operator_id'] = obj.partner_account.id

            serializer = TransactionSerializer(data=data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            response['errors'] = serializer.errors

            for row in serializer.errors:
                if 'Ensure this value is greater than or equal to 1.' in serializer.errors[row]:
                    return Response({'errors' : { row : serializer.errors[row]}},status=status.HTTP_409_CONFLICT)

            #return error if data didn't passed the serialization.
            return Response(response, status=status.HTTP_400_BAD_REQUEST)
        return Response({'errors' : {'member' : ['This field is required.']}}, status=status.HTTP_400_BAD_REQUEST)


class BalanceViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all of balance
    """
    model = PartnerAccount
    authentication_classes = (GameTokenAuthentication, )
    serializer_class = PartnerBalanceSerializer
    queryset = PartnerAccount.objects.all()

    def list(self, request):
        member_id = request.query_params.get('member', False)
        queryset = PartnerAccount.objects.filter(partner_account__id=request.user.id)

        if member_id:
            try:
                member = queryset.filter(member_code=member_id).get()
                queryset = queryset.filter(member_code=member_id)
            except ObjectDoesNotExist:
                return Response({'errors' : {'member' : ['Member not found.']}}, status=status.HTTP_404_NOT_FOUND)
        
        serializer = PartnerBalanceSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class GCBalanceViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """
    List all of balance
    """
    model = PartnerAccount
    authentication_classes = (PartnerAuthentication, )
    serializer_class = PartnerBalanceSerializer
    queryset = PartnerAccount.objects.all()

    def list(self, request):
        member_id = request.query_params.get('member', False)
        #queryset = Balance.objects.values('member','operator_id','currency').annotate(balances=Sum('balance')).order_by('member')
        queryset = PartnerAccount.objects.filter(id=request.user.id)
        partner_account = queryset.first()

        if not partner_account:
            partner_account_balance = {
                "member_id": request.user.member_code,
                "operator": request.user.partner_account.id,
                "currency_id": request.user.partner_account.currency,
                "balance": request.user.wallet_balance
            }
            return Response(partner_account_balance, status=status.HTTP_200_OK)
        serializer = PartnerBalanceSerializer(partner_account, many=False)
        return Response(serializer.data, status=status.HTTP_200_OK)
       
