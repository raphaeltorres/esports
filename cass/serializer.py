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

from cassandra.cqlengine import connection
from cassandra.cqlengine.connection import (
    cluster as cql_cluster, session as cql_session)

try:
    from uwsgidecorators import postfork
except ImportError:
    # We're not in a uWSGI context, no need to hook Cassandra session
    # initialization to the postfork event.
    pass
else:
    @postfork
    def cassandra_init():
        """ Initialize a new Cassandra session in the context.

        Ensures that a new session is returned for every new request.
        """
        if cql_cluster is not None:
            cql_cluster.shutdown()
        if cql_session is not None:
            cql_session.shutdown()
        connection.setup()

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
				wallet_balance = partner_account.balance_partner_account

				if wallet_balance.first() is not None:
					balance = sum(wallet_balance.values_list('balance',flat=True))
					if balance < 0:
						errors.update({'partner_account': ['Insufficient balance.']})
				else:
					errors.update({'partner_account': ['Insufficient balance.']})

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
				# elif odds.status == 'closed' or odds.status == 'resulting':
				elif odds.status == 'closed':
					errors.update({'status': ['Bet market is already in {} status.'.format(odds.status)] })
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


		geoip = EsportsGeoIP.geobytes(bets.ip_address)
		if geoip['geobytesinternet']:
			bets.country = geoip['geobytesinternet']
			validated_data['country'] = bets.country
		else:
			bets.country = 'NA'
			validated_data['country'] = bets.country


		market_rules = odds_data.apply_market_rules(bets)

		bets.odds_id = validated_data.get('odds_id')

		bets.save()

		validated_data['bets'] = bets
		bets.deduct_wallet(partner_account_data, odds_data)

		return validated_data

	def to_representation(self, obj):
		odds_data = obj['odds_data']
		bet_selection_type = obj['bet_selection_type']
		partner_account = obj['partner_account_data']

		serializer = BetOddsSerializer(odds_data)

		data = {
			'bet_id' : obj['bets'].id,
			'odds_id' : obj['bets'].odds_id,
			'bet_datetime' : (timedelta(hours=8) + obj['bets'].date_created).strftime("%m/%d/%Y %H:%M:%S"),
			'member_code' : partner_account.member_code,
			'game_type_name' : odds_data.event.competition.game_type.name,
			'event_name' : odds_data.event.name,
			'competition_name' : odds_data.event.competition.name,
			'market_name' : oodds_data.market_type_name if odds_data.market_type_name else odds_data.game_market_name,
			'selection' : obj['bets'].bet_selection_type,
			'ip_address' : obj['bets'].ip_address,
			'odds_value' : floor(float(obj['bets'].odds)*100)/100,
			'bet_amount' : obj['bets'].bet_amount,
			'status' : obj['bets'].status,
			'account_category' : obj['bets'].account_category_name,
			'account_color' : obj['bets'].account_category_color_code,
			'account_remarks' : partner_account.remarks,
			'partner_code' : partner_account.partner_account.partner_code,
			'potential_winning' : floor(float(obj['bets'].potential_winning)),
			'country' : obj['country'],
			'odds' : serializer.data
		}
		return data