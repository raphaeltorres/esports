from django.core.exceptions import ObjectDoesNotExist
from django.db.models.functions import Lower
from rest_framework import serializers
from .models import *
from competition.models import Odds
from bet.models import BetSelectionTypeDetail
from competition.models import ResultProcessing

class AccountCategorySerializer(serializers.ModelSerializer):

	class Meta:
		model = AccountCategory
		fields = ('id','category_name','color_code')

class BetSettlementSerializer(serializers.ModelSerializer):

	class Meta:
		model = ResultProcessing
		fields = ('id','event', 'result', 'result_status', 'settlement_status')

	def update(self, instance, validated_data):

		if instance.settlement_status == 'Opened':
			for row in instance.result:
				result = row.get('value')
						
				odd = Odds.objects.get(pk=row.get('odds_id'))
				bet_odds = Bets.objects.filter(odds_id=row.get('odds_id'))

				selection = [sel.bet_selection_type_details.name.lower() for sel in odd.market_type.bet_type.bet_selection_type.filter(selected=True)]
				
				for bt in bet_odds:
					settlement = BetSettlement()

					if row.get('result_type') == 'Scoreline':
						home, away = result.split(':', 1)
						winner = ''
						
						if home < away:
							winner = selection[0]
						elif away < home:
							winner = selection[1]

						if bt.bet_selection_type == winner:
							settlement.result = 'win'
						else:
							settlement.result = 'loss'

					elif row.get('result_type') == 'Proposition':
						if bt.bet_selection_type == result:
							settlement.result = 'win'
						else:
							settlement.result = 'loss'

					settlement.bet = bt
					settlement.save()

			instance.settlement_status = validated_data.get('settlement_status', instance.settlement_status)
			instance.save()
		
		return instance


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
			'datetime' : obj.date_created.strftime("%m/%d/%Y %H:%M:%S")
		}



class BetSerializer(serializers.ModelSerializer):
	odds_id = serializers.PrimaryKeyRelatedField(required=True, queryset=Odds.objects.all())
	odds = serializers.FloatField(required=True)
	bet_amount = serializers.FloatField(required=True)
	status = serializers.ChoiceField(required=False, choices=BET_OPTION_STATUS, default='confirmed')
	bet_selection_type = serializers.ChoiceField(required=True, 
		choices=BetSelectionTypeDetail.objects.values_list(Lower('name'), flat=True))

	class Meta:
		model = Bets
		fields = ('partner_account','odds_id', 'bet_selection_type', 'ip_address', 'odds','bet_amount','status')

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
			if 'error_message' in market_rules:
				raise serializers.ValidationError(market_rules)

		return Bets.objects.create(
						odds_id=validated_data.get('odds_id'),
						partner_account=validated_data.get('partner_account'),
						bet_selection_type=validated_data.get('bet_selection_type'),
						ip_address=validated_data.get('ip_address'),
						odds=validated_data.get('odds'),
						bet_amount=validated_data.get('bet_amount'),
						status=validated_data.get('status'))

	def to_representation(self, obj):

		try:
			account_category = obj.partner_account.category.category_name
			account_color = obj.partner_account.category.color_code
		except:
			account_category = None
			account_color = None
		
		odds_data = {
			'handicap' : obj.odds_id.market_type.bet_type.allow_handicap,
			'market_option' : obj.odds_id.market_option,
			'odds_id' : obj.odds_id.id,
		}

		h = ['home', 'odd', 'over', 'yes']
		a = ['away', 'even', 'under', 'no']
		d = ['draw']
		
		for rw in obj.odds_id.odds:
			if rw in h:
				total_bets = obj.odds_id.total_bets_home
			if rw in a:
				total_bets = obj.odds_id.total_bets_away
			if rw in d: 
				total_bets = obj.odds_id.total_bets_draw

			odds_data.update({
				rw : obj.odds_id.odds[rw],
				'number_bets_{}'.format(rw): len(total_bets),
				'total_bets_{}'.format(rw): sum(total_bets)
			})




		return {
			'bet_id' : obj.bet_id.hashid,
			'odds_id' : obj.odds_id.id,
			'bet_datetime' : obj.date_created.strftime("%m/%d/%Y %H:%M:%S"),
			'member_code' : obj.partner_account.member_code,
			'game_type_name' : obj.odds_id.event.competition.game_type.name,
			'event_name' : obj.odds_id.event.name,
			'competition_name' : obj.odds_id.event.competition.name,
			'market_name' : obj.odds_id.market_type.name,
			'selection' : obj.bet_selection_type,
			'ip_address' : obj.ip_address,
			'odds_value' : obj.odds,
			'bet_amount' : obj.bet_amount,
			'status' : obj.status,
			'account_category' : account_category,
			'account_color' : account_color,
			'account_remarks' : obj.partner_account.remarks,
			'odds' : odds_data
		}

class PartnerSerializer(serializers.ModelSerializer):

	class Meta:
		model = Partner
		fields = ('id','name', 'partner_code', 'url', 'currency', 'royalty_settings', 'status')

class PartnerAccountSerializer(serializers.ModelSerializer):
	account_bets = BetSerializer(required=False, many=True)
	category = serializers.PrimaryKeyRelatedField(required=False, queryset=AccountCategory.objects.all())

	class Meta:
		model = PartnerAccount
		fields = ('id','partner_account','category','remarks','member_code','status','account_bets')

	def to_representation(self, obj):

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
		}


	def create(self, validated_data):
		account_bets = validated_data.pop('account_bets', False)
		
		try: 
			account_category = AccountCategory.objects.get(pk=1)
		except ObjectDoesNotExist:
			account_category = None

		validated_data['category'] = account_category
		
		return PartnerAccount.objects.create(**validated_data)

	def update(self, instance, validated_data):
		instance.partner_account = validated_data.get('partner_account', instance.partner_account)
		instance.member_code = validated_data.get('member_code', instance.member_code)
		instance.category = validated_data.get('category', instance.category)
		instance.remarks = validated_data.get('remarks', instance.remarks)
		instance.status = validated_data.get('status', instance.status)
		instance.save()

		return instance

