from django.shortcuts import render
from django.contrib.auth import authenticate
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
from django.http import Http404
from partner.models import Partner, Bets
from .serializer import WagerReportSerializer, WagerEnquirySerializer
from .filters import WagerReportFilter, WagerEnquiryFilter
from cass.models import BetPlacement, ComboBets
import datetime
from cassandra.util import datetime_from_uuid1, uuid_from_time
from datetime import timedelta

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

class WagerEnquiryViewSet(mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
	permission_classes = [IsAuthenticated, IsAdminUser,]
	queryset = BetPlacement.objects.all()

	def list(self, request):
		response = {}
		from_date = request.query_params.get('from_date')
		to_date = request.query_params.get('to_date')
		partner_id = request.query_params.get('partner_id')
		member_code = request.query_params.get('member_code')
		bet_id = request.query_params.get('bet_id')
		game_type_id = request.query_params.get('game_type_id')
		wager_no = request.query_params.get('wager_no')
		event_id = request.query_params.get('event_id', False)
		enquiry_status = request.query_params.get('status')

		queryset = BetPlacement.objects.all()
		combo_bets = ComboBets.objects.all()

		if wager_no:
			queryset = queryset.filter(id=wager_no)
			
		if bet_id:
			queryset = queryset.filter(id=bet_id)
			
		if from_date and to_date:
			start_date = datetime.datetime.strptime('{} 00:00:00'.format(from_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
			end_date = datetime.datetime.strptime('{} 23:59:59'.format(to_date), '%Y-%m-%d %H:%M:%S') - timedelta(hours=8)
			# queryset = queryset.filter(created_at__gte=uuid_from_time(start_date), created_at__lte=uuid_from_time(end_date)).allow_filtering()

			if 'wager-report-transaction' in request.build_absolute_uri():
				queryset = queryset.filter(settlement_date_created__gte=start_date, settlement_date_created__lte=end_date).allow_filtering()
			else:
				queryset = queryset.filter(date_created__gte=start_date, date_created__lte=end_date).allow_filtering()

		if partner_id:
			queryset = queryset.filter(partner_id=partner_id).allow_filtering()

		if game_type_id:
			queryset = queryset.filter(game_type_id=game_type_id).allow_filtering()

		if member_code:
			queryset = queryset.filter(member_code=member_code).allow_filtering()

		if event_id:
			try:
				int(event_id)
			except ValueError:
				raise ParseError('Event id is invalid.')

			queryset = queryset.filter(event_id=event_id).allow_filtering()

		if enquiry_status:
			if enquiry_status == 'unsettled':
				queryset = queryset.filter(status='confirmed').allow_filtering()
			if enquiry_status == 'settled':
				queryset = queryset.filter(status='settled').allow_filtering()

		combo = queryset.filter(combo_status=True)
		combo_data = []

		for row in combo_bets:
			combo_bt = queryset.filter(combo_bet_id=row.id).allow_filtering()

			if combo_bt.first():
				if row.result =='win':
					combo_bt = combo_bt.filter(result='win').allow_filtering()
				elif row.result == 'loss':
					combo_bt = combo_bt.filter(result='loss').allow_filtering()

				combo_dict = dict(combo_bt.first())
				combo_bet = dict(row)
				combo_data.append({**combo_dict, **combo_bet})

		data = [dict(row) for row in queryset.filter(combo_status=False).limit(None)]
		serializer = WagerEnquirySerializer([*data, *combo_data])

		return Response(serializer.data, status=status.HTTP_200_OK)