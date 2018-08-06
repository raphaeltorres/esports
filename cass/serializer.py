from django.db.models.functions import Lower
from rest_framework import serializers
from competition.models import Odds
from partner.models import PartnerAccount
from bet.models import BetSelectionTypeDetail
from cass.models import BetPlacement
from django.core.exceptions import ObjectDoesNotExist
from esports.geoip import EsportsGeoIP
from partner.serializer import BetOddsSerializer
from datetime import datetime,tzinfo,timedelta
from math import floor

BET_OPTION_STATUS = (
    ('confirmed','confirmed'),
    ('cancelled','cancelled'),
    ('settled','settled')
)

class PlaceBetSerializer(serializers.BaseSerializer):
	partner_id = serializers.PrimaryKeyRelatedField(required=True, queryset=PartnerAccount.objects.all())
	odd_id = serializers.PrimaryKeyRelatedField(required=True, queryset=Odds.objects.all())
	bet_amount = serializers.FloatField(required=True)
	ip_address = serializers.IPAddressField(required=True)
	status = serializers.ChoiceField(required=False, choices=BET_OPTION_STATUS, default='confirmed')
	bet_selection_type = serializers.ChoiceField(required=True,
		choices=BetSelectionTypeDetail.objects.values_list(Lower('name'), flat=True))

	def to_internal_value(self, data):
		odds_id = data.get('odds_id', False)
		partner_account_id = data.get('partner_account', False)
		bet_amount = data.get('bet_amount', False)
		odds = data.get('odds', False)
		ip_address = data.get('ip_address', False)

		errors = {}

		if partner_account_id:
			try:
				partner_account = PartnerAccount.objects.get(pk=partner_account_id)
				data['partner_account_data'] = partner_account
			except ObjectDoesNotExist:
				errors.update({'partner_account': ['Invalid pk {} - object doesnt exist.'.format(partner_account_id)] })
		else:
			errors.update({'partner_account': ['This field is required.'] })

		if odds_id:
			try:
				odds = Odds.objects.get(pk=odds_id)
				data['odds_data'] = odds

				if odds.status == 'new' or odds.status == 'pause':
					errors.update({'status': ['Bet market is not yet open.'] })
				elif odds.status == 'closed':
					errors.update({'status': ['Bet market is already closed.'] })
			except ObjectDoesNotExist:
				errors.update({'odds_id': ['Invalid pk {} - object doesnt exist.'.format(partner_account_id)] })
		else:
			errors.update({'odds_id': ['This field is required.'] })

		if not bet_amount:
			errors.update({'bet_amount': ['This field is required.'] })

		if errors:
			raise serializers.ValidationError({'errors' : errors})

		return data

	def create(self, validated_data):
		odds_data = validated_data.get('odds_data')
		partner_account_data = validated_data.get('partner_account_data')

		bets = BetPlacement()
		bets.odds_id = validated_data.get('odds_data')
		bets.partner_account = validated_data.get('partner_account')
		bets.bet_selection_type = validated_data.get('bet_selection_type')
		bets.ip_address = validated_data.get('ip_address')
		bets.odds = float(validated_data.get('odds'))
		bets.bet_amount = float(validated_data.get('bet_amount'))
		bets.status = validated_data.get('status')

		bets.partner_name = partner_account_data.partner_account.name
		bets.partner_code = partner_account_data.partner_account.partner_code
		bets.member_code = partner_account_data.member_code
		bets.member_remarks = partner_account_data.remarks
		bets.member_status = 'true' 
		bets.status = 'confirmed'
		
		try:
			bets.account_category_name = partner_account_data.category.category_name
			bets.account_category_color_code = partner_account_data.category.color_code
		except:
			bets.account_category_name = None
			bets.account_category_name = None

		bets.country = 'NA'
		validated_data['country'] = bets.country

		market_rules = odds_data.apply_market_rules(bets)

		bets.odds_id = validated_data.get('odds_id')

		bets.save()

		validated_data['bets'] = bets
		bets.deduct_wallet(partner_account_data, odds_data)

		return validated_data

	def to_representation(self, obj):
		return obj