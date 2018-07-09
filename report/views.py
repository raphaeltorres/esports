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
	
	model = Bets
	permission_classes = [IsAuthenticated, IsAdminUser,]
	serializer_class = WagerEnquirySerializer
	queryset = Bets.objects.all()

	def list(self, request):
		from_date = request.query_params.get('from_date')
		to_date = request.query_params.get('to_date')
		partner_id = request.query_params.get('partner_id')
		member_code = request.query_params.get('member_code')
		bet_id = request.query_params.get('bet_id')
		game_type_id = request.query_params.get('game_type_id')
		wager_no = request.query_params.get('wager_no')

		queryset = Bets.objects.all()

		if from_date and to_date:
			from_date = "{} 00:00:00".format(from_date)
			to_date = "{} 23:59:59".format(to_date)
			queryset = queryset.filter(date_created__gte=from_date, date_created__lte=to_date)

		if partner_id:
			queryset = queryset.filter(partner_account__partner_account__id=partner_id)

		if member_code:
			queryset = queryset.filter(partner_account__member_code=member_code)

		if bet_id:
			queryset = queryset.filter(bet_id=bet_id)

		if game_type_id:
			queryset = queryset.filter(odds_id__event__competition__game_type__id=game_type_id)

		if wager_no:
			queryset = queryset.filter(bet_id=wager_no)

		serializer = WagerEnquirySerializer(queryset, many=True)
		return Response(serializer.data, status=status.HTTP_200_OK)