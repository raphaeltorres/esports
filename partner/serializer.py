import requests
from django.core.exceptions import ObjectDoesNotExist
from django.db.models.functions import Lower
from rest_framework import serializers
from .models import *
from competition.models import Odds
from bet.models import BetSelectionTypeDetail
from role.models import *
from competition.models import ResultProcessing, Odds
from esports.geoip import EsportsGeoIP
from datetime import datetime,tzinfo,timedelta
from math import floor
from cass.models import BetPlacement, BetsTotalNumber

import logging, datetime
from django.conf import settings
from django.utils import timezone

class MemberAccountSerializer(serializers.ModelSerializer):

	class Meta:
		model = PartnerAccount
		fields = ('id','partner_account','category','remarks','member_code','status','account_bets','token')

	def create(self, validated_data):
		partner_account = PartnerAccount.objects.create(**validated_data)

		return partner_account

	def to_representation(self, obj):
		return { 'token' : obj.token }

class PartnerTokenSerializer(serializers.ModelSerializer):

	class Meta:
		model = PartnerToken
		fields = ('id', 'partner_account', 'token', 'date_created')

class PartnerAccountSettingSerializer(serializers.ModelSerializer):
	max_stake = serializers.FloatField(required=False, default=0)
	max_bet_event = serializers.FloatField(required=False, default=0)
	max_stake_combo = serializers.FloatField(required=False, default=0)
	max_bet_combo_event = serializers.FloatField(required=False, default=0)
	percentage = serializers.FloatField(required=False, default=0)

	class Meta:
		model = PartnerAccountSetting
		fields = ('id', 'partner_account', 'currency', 'max_stake', 'max_bet_event', 'max_stake_combo', 'max_bet_combo_event', 'company_bet_factor', 'percentage', 'status')

	def to_representation(self, obj):
		return {
			'partner_account_id' : obj.partner_account.id,
			'balance' : obj.partner_account.wallet_balance,
			'currency' : obj.currency.currency_code,
			'max_stake' : obj.max_stake,
			'max_bet_event' : obj.max_bet_event,
			'max_stake_combo' : obj.max_stake_combo,
			'max_bet_combo_event' : obj.max_bet_combo_event,
			'company_bet_factor' : obj.company_bet_factor,
			'percentage' : obj.percentage,
			'status' : obj.status
		}

class AccountCategorySerializer(serializers.ModelSerializer):

	class Meta:
		model = AccountCategory
		fields = ('id','category_name','color_code', 'multiplier')

	def create(self, validated_data):
		category = AccountCategory.objects.create(**validated_data)

		audit = AuditLogs.esport_audit_logs(category.category_name, 'Create', 'AccountCategory', 'AccountCategory', validated_data)

		return category

	def update(self, instance, validated_data):
		instance.category_name = validated_data.get('category_name', instance.category_name)
		instance.color_code = validated_data.get('color_code', instance.color_code)
		instance.multiplier = validated_data.get('multiplier', instance.multiplier)

		audit = AuditLogs.esport_audit_logs(instance.category_name, 'Update', 'AccountCategory', 'AccountCategory', validated_data)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				AuditChanges.data_changes(audit, field_name, old_value, new_value)

		instance.save()
		return instance


class BetSettlementSerializer(serializers.ModelSerializer):

	class Meta:
		model = ResultProcessing
		fields = ('id','event', 'result', 'result_status', 'settlement_status')

	def update(self, instance, validated_data):

		if instance.settlement_status == 'Opened':
			result_empty = [ True for x in instance.result if x.get("market_option") != "map" and x.get("value") == ""]

			if True in result_empty:
				raise serializers.ValidationError({'detail': 'Cannot process settlement. Some values does not have a result.'})

			now = datetime.datetime.now()

			for row in instance.result:
				result = row.get('value')
						
				odd = Odds.objects.get(pk=row.get('odds_id'))
				bet_odds = BetPlacement.objects.filter(odds_id=row.get('odds_id'))

				cancelled_bet = bet_odds.filter(status='cancelled').allow_filtering()
				
				for cn in cancelled_bet:
					cn.settlement_date_created = now
					cn.save()

				selection = [sel.bet_selection_type_details.name.lower() for sel in odd.bet_type.bet_selection_type.filter(selected=True)]
				allow_handicap = odd.bet_type.allow_handicap
				handicap_value = float(odd.handicap) if odd.handicap is not 'NA' and odd.handicap is not None else False
				
				for bt in bet_odds.filter(status='confirmed').allow_filtering():
					if odd.bet_selection_won:
						if allow_handicap and handicap_value and row.get('result_type').lower() == 'scoreline':
							home, away = result.split(':', 1)
							home = float(home)
							away = float(away)
							winner = ''

							if 'over' in selection:
								if (home+away) > bt.handicap:
									winner = selection[0]
								elif (home+away) < bt.handicap:
									winner = selection[1]
								#print('[{}+{}]({}) = {}'.format(home,away,bt.handicap, winner))

							if 'home' in selection:
								if bt.bet_selection_type == 'home':
									if bt.handicap > 0:
										home = float(home) + bt.handicap
									elif bt.handicap < 0:
										home = float(home) - abs(bt.handicap)
									
								if bt.bet_selection_type == 'away':
									if bt.handicap > 0:
										away = float(away) + bt.handicap
									elif bt.handicap < 0:
										away = float(away) - abs(bt.handicap)

								if home > away:
									winner = selection[0]
								elif home < away:
									winner = selection[1]
								else:
									winner = "draw"
								#print('selection:{} [{}:{}]({}) = {}'.format(bt.bet_selection_type,home,away,bt.handicap, winner))

							if bt.bet_selection_type == winner:
								bt.result = 'win'
							# elif odd.bet_selection_won == 'draw':
							# 	bt.result = 'draw'
							else:
								bt.result = 'loss'
						elif odd.bet_type_name.lower() != '1x2':
							if bt.bet_selection_type == odd.bet_selection_won and odd.bet_selection_won != 'draw':
								bt.result = 'win'
							elif odd.bet_selection_won == 'draw':
								bt.result = 'draw'
							else:
								bt.result = 'loss'
						elif odd.bet_type_name.lower() == '1x2':
							if bt.bet_selection_type == odd.bet_selection_won:
								bt.result = 'win'
							else:
								bt.result = 'loss'

						if bt.result == 'win' or bt.result == 'draw':
							partner_account = PartnerAccount.objects.get(pk=bt.partner_account)
							
							if bt.result == 'win':
								description = 'Winnings'
								amount = floor(bt.winnings*100)/100
							elif bt.result == 'draw':
								description = 'Draw'
								amount = bt.bet_amount

							transaction = Transaction.objects.create(**{
								'operator_id' : partner_account.partner_account.id,
								'member' : partner_account,
								'transaction_type' : bt.result,
								'description' : description,
								'currency' : 'RMB',
								'amount' : amount,
								'reference_no' : bt.id,
								'odd' : odd
							})
							
							balance = Balance.objects.create(**{
								"transaction_id": transaction,
								"member": partner_account,
								"operator_id": partner_account.partner_account.id,
								"currency": 'RMB',
								"balance": amount
							})

						bt.status = 'settled'
						bt.settlement_date_created = now
						bt.save()

					# if odd.market_option == 'map':
					# 	if odd.bet_type.name.lower() == 'winner':
					# 		if row.get('result_type') == 'Scoreline':
					# 			home, away = result.split(':', 1)
					# 			home = float(home)
					# 			away = float(away)
					# 			winner = ''

					# 			if home > away:
					# 				winner = selection[0]
					# 			elif home < away:
					# 				winner = selection[1]
					# 			else:
					# 				winner = "draw"

					# 			if bt.bet_selection_type == winner:
					# 				bt.result = 'win'
					# 			else:
					# 				bt.result = 'loss'
					# 	else:
					# 		if bt.bet_selection_type == odd.bet_selection_won:
					# 			bt.result = 'win'
					# 		else:
					# 			bt.result = 'loss'

					# elif odd.market_option == 'match':	
					# 	if row.get('result_type') == 'Scoreline':
					# 		home, away = result.split(':', 1)
					# 		home = float(home)
					# 		away = float(away)
					# 		winner = ''

					# 		if allow_handicap and handicap_value:
					# 			if 'over' in selection:
					# 				print("over under flow")
					# 				if (home+away) > handicap_value:
					# 					winner = selection[0]
					# 				elif (home+away) < handicap_value:
					# 					winner = selection[1]

					# 			elif 'home' in selection:
					# 				print("Asian Handicap Flow")
					# 				if handicap_value < 0:
					# 					home = home + (handicap_value)
					# 				elif handicap_value > 0:
					# 					away = away + (handicap_value)

					# 				if home > away:
					# 					winner = selection[0]
					# 				elif home < away:
					# 					winner = selection[1]
					# 				else:
					# 					winner = "draw"
					# 		else:
					# 			if 'home' in selection:
					# 				if home > away:
					# 					winner = selection[0]
					# 				elif home < away:
					# 					winner = selection[1]
					# 				else:
					# 					winner = "draw"
										
					# 			if ('even' or 'odd') in selection:
					# 				if (home+away) % 2 == 0:
					# 					winner = selection[1]
					# 				else:
					# 					winner = 'odd'

					# 		if bt.bet_selection_type == winner:
					# 			bt.result = 'win'
					# 		else:
					# 			bt.result = 'loss'

					# 	elif row.get('result_type') == 'Proposition':
					# 		if bt.bet_selection_type == result:
					# 			bt.result = 'win'
					# 		else:
					# 			bt.result = 'loss'

					# if bt.result == 'win':
					# 	partner_account = PartnerAccount.objects.get(pk=bt.partner_account)

					# 	transaction = Transaction.objects.create(**{
					# 		'operator_id' : partner_account.partner_account.id,
					# 		'member' : partner_account,
					# 		'transaction_type' : 'win',
					# 		'description' : 'Winnings',
					# 		'currency' : 'RMB',
					# 		'amount' : bt.winnings,
					# 		'reference_no' : bt.id,
					# 		'odd' : Odds.objects.get(pk=bt.odds_id)
					# 	})
						
					# 	balance = Balance.objects.create(**{
					# 		"transaction_id": transaction,
					# 		"member": partner_account,
					# 		"operator_id": partner_account.partner_account.id,
					# 		"currency": 'RMB',
					# 		"balance": bt.winnings
					# 	})

					# bt.status = 'settled'
					# bt.settlement_date_created = datetime.now()
					# bt.save()

			instance.settlement_status = validated_data.get('settlement_status', 'Processed')
			
			audit = AuditLogs.esport_audit_logs(instance.event.name, 'Update', 'BetSettlement', 'BetSettlement', validated_data)

			if instance.changes():
				changes = instance.changes()
				for row in changes:
					field_name = row
					old_value = changes[row][0]
					new_value = changes[row][1]
					AuditChanges.data_changes(audit, field_name, old_value, new_value)

			instance.save()

		elif instance.settlement_status == 'Processed' and validated_data.get('settlement_status') == 'Processed':
			odds = instance.event.odds_event.all()

			for row in odds:
				bets = BetPlacement.objects.filter(odds_id=row.id)

				cancelled_bet = bets.filter(status='cancelled').allow_filtering()

				for cn in cancelled_bet:
					cn.settlement_date_created = None
					cn.save()

				for rw in bets.filter(status='settled').allow_filtering():
					try:
						forlog = """
						==================================================
						odds_id: {}
						reference_no: {}
						==================================================
						""".format(row.id,rw.id)
						datenow = datetime.datetime.now().strftime("%Y-%m-%d")
						logging.basicConfig(filename='{}/logs/bet_settlement_{}.log'.format(settings.BASE_DIR,datenow),level=logging.INFO, format='%(asctime)s %(message)s')
						logging.info(forlog)

						transaction = Transaction.objects.get(reference_no=rw.id, transaction_type__in=['win','draw'])
						balance = transaction.balance_transaction.balance

						transaction.description = 'Unsettle'
						transaction.transaction_type = 'unsettle'
						transaction.amount = 0
						transaction.balance_transaction.balance = 0
						transaction.balance_transaction.save()
						transaction.save()
					except ObjectDoesNotExist:
						pass
					
					rw.status = 'confirmed'
					rw.result = None
					rw.settlement_date_created = None
					rw.save()

			instance.settlement_status = 'Opened'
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
			'datetime' : obj.date_created
		}


class BetOddsSerializer(serializers.ModelSerializer):

	class Meta:
		model = Odds
		fields = ('id',)

	def to_representation(self, obj):
		odds_data = {
			'handicap' : obj.bet_type.allow_handicap,
			'status' : obj.status,
			'market_option' : obj.market_option,
			'handicap_value' : obj.handicap,
			'odds_id' : obj.id
		}

		h = ['home', 'odd', 'over', 'yes']
		a = ['away', 'even', 'under', 'no']
		d = ['draw']
		
		for rw in obj.odds:
			bets = BetPlacement.filter(odds_id=obj.id, status="confirmed").allow_filtering()
			total_bets = list(bets.filter(bet_selection_type=rw).values_list('bet_amount', flat=True).allow_filtering())

			odds_data.update({
				rw : obj.odds[rw],
				'number_bets_{}'.format(rw): len(total_bets),
				'total_bets_{}'.format(rw): obj.millify(sum(total_bets))
			})

		return odds_data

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

	def validate(self, data):
		request = self.context['request']

		if request.method == 'POST':
			odds_id = data.get('odds_id', False)
			partner_account = data.get('partner_account', False)
			bet_amount = data.get('bet_amount', False)
			odds = data.get('odds', False)
			wallet_balance = partner_account.balance_partner_account
			
			try:
				stake = 0
				event_id = odds_id.event.id
		
				partner_account_setting = partner_account.partner_account_setting

				if odds > 0:
					stake = float(bet_amount) + (float(bet_amount) * float(odds))

				if odds < 0:
					stake = round(float(bet_amount) + abs(float(bet_amount) / float(odds)),2)

				if partner_account_setting.status:
					event_odds = partner_account.account_bets.filter(odds_id__event=event_id).values_list('bet_amount', flat=True)
					max_bet_event = sum(event_odds)

					#Maximum bet per stake validation
					if stake > partner_account_setting.max_stake:
						raise serializers.ValidationError({'max_stake' : 'Maximum bet per stake have been reached.'})

					if max_bet_event > partner_account_setting.max_bet_event:
						raise serializers.ValidationError({'max_bet_event' : 'Maximum bet event have been reached.'})

			except ObjectDoesNotExist:
				pass

			if wallet_balance.first() is not None:
				balance = sum(wallet_balance.values_list('balance',flat=True))
				
				if balance < 0:
					raise serializers.ValidationError({'partner_account' : 'Insufficient balance.'})

			else:
				raise serializers.ValidationError({'partner_account' : 'Insufficient balance.'})

			if odds_id:
				if odds_id.status == 'new' or odds_id.status == 'pause':
					raise serializers.ValidationError({'status' : 'Bet market is not yet open.'})
				elif odds_id.status == 'closed':
					raise serializers.ValidationError({'status' : 'Bet market is already closed.'})

		if request.method == 'PUT' or request.method == 'PATCH':
			status = data.get('status', False)
			path_info = request.META['PATH_INFO']
			bet_id = path_info.split('/',)[-1]
			bet = Bets.objects.get(bet_id=bet_id)
			
			if bet.status == 'settled':
				raise serializers.ValidationError({'status' : 'This bet has been settled.'})
			elif bet.status == 'cancelled':
				raise serializers.ValidationError({'status' : 'This bet has been cancelled.'})

		return data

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
			if 'errors' in market_rules:
				raise serializers.ValidationError(market_rules)


		geoip = EsportsGeoIP.geobytes(bets.ip_address)
		if geoip['geobytesinternet']:
			country = geoip['geobytesinternet']
		else:
			country = 'NA'

		new_odds = Odds.objects.get(pk=odds_id.id)

		if odds_id.odds != new_odds.odds:
			odds_socket = new_odds.odds_socket

		return Bets.objects.create(
						odds_id=validated_data.get('odds_id'),
						partner_account=validated_data.get('partner_account'),
						bet_selection_type=validated_data.get('bet_selection_type'),
						ip_address=validated_data.get('ip_address'),
						odds=validated_data.get('odds'),
						bet_amount=validated_data.get('bet_amount'),
						status=validated_data.get('status'),
						country=country)

	def to_representation(self, obj):

		try:
			account_category = obj.partner_account.category.category_name
			account_color = obj.partner_account.category.color_code
		except:
			account_category = None
			account_color = None
		
		odds = Odds.objects.get(pk=obj.odds_id.id)
		serializer = BetOddsSerializer(odds)

		handicap_value = serializer.data.pop('handicap_value')
		handicap_odds = str(obj.odds_id.odds_handicap[obj.bet_selection_type]) if obj.odds_id.odds_handicap else None
		srl = serializer.data

		srl.pop('handicap_value')
		srl.update({'handicap_value' : handicap_odds })

		return {
			'bet_id' : obj.bet_id.hashid,
			'odds_id' : obj.odds_id.id,
			'bet_datetime' : obj.date_created,
			'member_code' : obj.partner_account.member_code,
			'game_type_name' : obj.odds_id.event.competition.game_type.name,
			'event_name' : obj.odds_id.event.name,
			'competition_name' : obj.odds_id.event.competition.name,
			'market_name' : obj.odds_id.market_type_name if obj.odds_id.market_type_name else obj.odds_id.game_market_name,
			'selection' : obj.bet_selection_type,
			'ip_address' : obj.ip_address,
			'odds_value' : floor(float(obj.odds)*100)/100,
			'bet_amount' : obj.bet_amount,
			'status' : obj.status,
			'account_category' : account_category,
			'account_color' : account_color,
			'account_remarks' : obj.partner_account.remarks,
			'partner_code' : obj.partner_account.partner_account.partner_code,
			'potential_winning' : floor(float(obj.potential_winning)),
			'handicap_value' : handicap_odds,
			'country' : obj.country,
			'odds' : srl
		}

class PartnerSerializer(serializers.ModelSerializer):

	class Meta:
		model = Partner
		fields = ('id','name', 'partner_code', 'url', 'currency', 'royalty_settings', 'status', 'callback', 'auth_token', 'exchange_rate')

	def create(self, validated_data):
		partner = Partner.objects.create(**validated_data)
		audit = AuditLogs.esport_audit_logs(partner.name, 'Create', 'Partner', 'Partner', validated_data)
		return partner

	def update(self, instance, validated_data):
		instance.name = validated_data.get('name', instance.name)
		instance.partner_code = validated_data.get('partner_code', instance.partner_code)
		instance.currency = validated_data.get('currency', instance.currency)
		instance.royalty_settings = validated_data.get('royalty_settings', instance.royalty_settings)
		instance.status = validated_data.get('status', instance.status)
		instance.callback = validated_data.get('callback', instance.callback)
		instance.exchange_rate = validated_data.get('exchange_rate', instance.exchange_rate)
		
		audit = AuditLogs.esport_audit_logs(instance.name, 'Update', 'Partner', 'Partner', validated_data)

		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				AuditChanges.data_changes(audit, field_name, old_value, new_value)

		instance.save()

		return instance

class PartnerAccountSerializer(serializers.ModelSerializer):
	account_bets = BetSerializer(required=False, many=True)
	category = serializers.PrimaryKeyRelatedField(required=False, queryset=AccountCategory.objects.all())

	class Meta:
		model = PartnerAccount
		fields = ('id','partner_account','category','remarks','member_code','status','account_bets','token')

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
			'token' : obj.token,
			'wallet_balance' : obj.wallet_balance
		}


	def create(self, validated_data):
		account_bets = validated_data.pop('account_bets', False)
		partner_account = PartnerAccount.objects.create(**validated_data)
		
		try: 
			account_category = AccountCategory.objects.get(pk=1)
		except ObjectDoesNotExist:
			account_category = None

		validated_data['category'] = account_category.id
		validated_data['partner_account'] = partner_account.id
		audit = AuditLogs.esport_audit_logs(partner_account.member_code, 'Create', 'PartnerAccount', 'PartnerAccount', validated_data)

		PartnerToken.objects.create(**{'partner_account' : partner_account})

		return partner_account

	def update(self, instance, validated_data):
		instance.partner_account = validated_data.get('partner_account', instance.partner_account)
		instance.member_code = validated_data.get('member_code', instance.member_code)
		instance.category = validated_data.get('category', instance.category)
		instance.remarks = validated_data.get('remarks', instance.remarks)
		instance.status = validated_data.get('status', instance.status)
		
		validated_data['partner_account'] = instance.partner_account.id
		validated_data['category'] = instance.category.id if instance.category else None

		audit = AuditLogs.esport_audit_logs(instance.partner_account.name, 'Update', 'PartnerAccount', 'PartnerAccount', validated_data)
		if instance.changes():
			changes = instance.changes()
			for row in changes:
				field_name = row
				old_value = changes[row][0]
				new_value = changes[row][1]
				AuditChanges.data_changes(audit, field_name, old_value, new_value)

		instance.save()

		return instance

