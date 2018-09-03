from rest_framework import serializers
from game.models import GameType, GameAds
from competition.models import Event
from partner.models import *
from transaction.models import *
from cass.models import *
from django.conf import settings
from django.db.models import Sum
import datetime, re, math
from datetime import timedelta

class FeautedEventSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id','name',)

	def to_representation(self, obj):
		odds = {}
		winner_odds = obj.odds_event.filter(status='open', market_option="match", bet_type=1).first()
		
		if winner_odds:
			odds = {
				'game_type_name' : obj.competition.game_type.name,
				'game_market_name' : winner_odds.bet_type.name.upper(),
				'game_logo' : settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
				'selection' : [sel.bet_selection_type_details.name.lower() for sel in winner_odds.bet_type.bet_selection_type.filter(selected=True)],
				'participant_home' : obj.home_participant.name,
				'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
				'participant_away' : obj.away_participant.name,
				'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
				'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
				'odds_id' : winner_odds.id if winner_odds else None,
				'status' : winner_odds.status if winner_odds else None,
				'max_bet_amount' : winner_odds.max_bet_amount,
				'num_markets' : obj.odds_event.all().count()
			}

			if winner_odds:
				for bet_selection in winner_odds.bet_type.bet_selection_type.filter(selected=True):
					selection =  bet_selection.bet_selection_type_details.name.lower()
					odds.update({selection : "%.2f" % round(winner_odds.odds[selection],2)})

		return odds

class UpcomingEventSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id','name',)

	def to_representation(self, obj):
		odds = {}
		winner_odds = obj.odds_event.filter(status__in=['open','pause'], market_option="match", bet_type=1).first()

		if winner_odds:
			odds = {
				'game_logo' :  settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
				'competition_id' : obj.competition.id,
				'competition_name' : obj.competition.name,
				'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
				'live_stream' : obj.live_stream,
				'event_id' : obj.id,
				'event_date' : obj.event_date,
				'game_type_id' : obj.competition.game_type.id,
				'game_type_name' : obj.competition.game_type.name,
				'game_market_name' : winner_odds.bet_type.name.upper(),
				'selection' : [sel.bet_selection_type_details.name.lower() for sel in winner_odds.bet_type.bet_selection_type.filter(selected=True)],
				'participant_home' : obj.home_participant.name,
				'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
				'participant_away' : obj.away_participant.name,
				'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
				'odds_id' : winner_odds.id,
				'status' : winner_odds.status,
				'max_bet_amount' : winner_odds.max_bet_amount,
				'num_markets' : obj.odds_event.filter(status='open').count()
			}

			for bet_selection in winner_odds.bet_type.bet_selection_type.filter(selected=True):
				selection =  bet_selection.bet_selection_type_details.name.lower()
				odds.update({selection : "%.2f" % round(winner_odds.odds[selection],2)})

		return odds

class LiveEventSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id','name',)

	def to_representation(self, obj):
		winner_odds = obj.odds_event.filter(market_option="match").first()

		odds = {
			'game_logo' :  settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
			'competition_id' : obj.competition.id,
			'competition_name' : obj.competition.name,
			'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
			'live_stream' : obj.live_stream,
			'event_id' : obj.id,
			'event_date' : obj.event_date,
			'event_closed_date' : obj.event_closed_date,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'game_market_name' : winner_odds.bet_type.name.upper(),
			'selection' : [sel.bet_selection_type_details.name.lower() for sel in winner_odds.bet_type.bet_selection_type.filter(selected=True)],
			'participant_home' : obj.home_participant.name,
			'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
			'participant_away' : obj.away_participant.name,
			'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
			'odds_id' : winner_odds.id,
			'status' : winner_odds.status,
			'num_markets' : obj.odds_event.all().count()
		}

		for bet_selection in winner_odds.bet_type.bet_selection_type.filter(selected=True):
			selection =  bet_selection.bet_selection_type_details.name.lower()
			odds.update({selection : "%.2f" % round(winner_odds.odds[selection],2)})

		return odds

class EventSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id','name',)

	def to_representation(self, obj):
		event_odds = obj.odds_event.filter(status__in=['open','pause'])
		score = obj.scoreline
		scoreline = score.split(':')

		event_data = {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'competition_id' : obj.competition.id,
			'competition_name' : obj.competition.name,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'participant_home' : obj.home_participant.name,
			'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
			'participant_away' : obj.away_participant.name,
			'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
			'max_bet' : obj.max_bet,
			'max_payout' : obj.max_payout,
			'live_stream' : obj.live_stream,
			'num_markets' : obj.odds_event.all().count(),
			'result_header' : {
				'home': int(scoreline[0]),
				'away' : int(scoreline[1])
			},
			'odds' : []
		}

		for odds in event_odds:

			map_option = None

			if odds.market_option == 'map' or odds.market_option == 'round':
				map_market_name = str(odds.game_market_name)
				map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
				map_option = "".join(map_number)

			odds_data = {}
			
			for i,j in enumerate(odds.odds):
				handicap_odds = odds.odds[j]
				odds_data.update({j : math.floor(handicap_odds*100)/100})
				
				# if odds.bet_type.category == 'WS' and handicap_odds != 0:
				# 	if handicap_odds < 0:
				# 		euro = 1+(1/abs(handicap_odds))
				# 		odds_data.update({j : math.floor(euro*100)/100})
				# 	else:
				# 		euro = 1+handicap_odds
				# 		odds_data.update({j : math.floor(euro*100)/100 })
				# else:
				# 	odds_data.update({j : math.floor(handicap_odds*100)/100})
	
			odds = {
				'odds_id' : odds.id,
				'market_option' : odds.market_option,
				'game_market_name' : odds.game_market_name,
				'market_name' : odds.bet_type.name if odds.bet_type else odds.market_type_name,
				'lock_bets' : odds.lock_bets,
				'handicap' : odds.handicap,
				'status' : odds.status,
				'selection' : [sel.bet_selection_type_details.name.lower() for sel in odds.bet_type.bet_selection_type.filter(selected=True)],
				'selection_option' : odds_data,
				'map_option' : map_option,
				'max_bet_amount' : odds.max_bet_amount,
				'order_number' : obj.order_number
			}

			event_data['odds'].append(odds)		

		return event_data

class ResEventSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id','name',)

	def to_representation(self, obj):
		winner_odds = obj.odds_event.filter(market_option="match").first()
		results = obj.resultprocessing_event.all().values().first()
		selection = [sel.bet_selection_type_details.name.lower() for sel in winner_odds.bet_type.bet_selection_type.filter(selected=True)]
		score = obj.scoreline
		scoreline = score.split(':')

		event_data = {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'event_closed_date' : obj.event_closed_date,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'game_logo' : settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
			'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
			'competition_id' : obj.competition.id,
			'competition_name' : obj.competition.name,
			'participant_home' : obj.home_participant.name,
			'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
			'participant_away' : obj.away_participant.name,
			'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
			'result' : { selection[i]: int(scoreline[i]) for i in range(0, len(selection)) }
		}

		# if results:
		# 	odds_id = [row["odds_id"]for row in results['result']]
		# 	if winner_odds.id in odds_id:
		# 		odds_result = next(item for item in results['result'] if item["odds_id"] == winner_odds.id)
		# 		if odds_result['result_type'] == 'Scoreline':
		# 			if odds_result['value'] != "":
		# 				scoreline = odds_result['value'].split(':', 1)
		# 				event_data['result'].update({ selection[i]: int(scoreline[i]) for i in range(0, len(selection))})
		# 			else:
		# 				event_data['result'].update({sel : 0 for sel in selection })
		# else:
		# 	event_data['result'].update({sel : 0 for sel in selection })

		return event_data


class ResultEventSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id','name',)

	def to_representation(self, obj):
		event_odds = obj.odds_event.filter(bet_selection_won__isnull=False)
		results = obj.resultprocessing_event.all().values().first()
		score = obj.scoreline
		scoreline = score.split(':')

		event_data = {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'event_closed_date' : obj.event_closed_date,
			'game_type_name' : obj.competition.game_type.name,
			'game_type_id' : obj.competition.game_type.id,
			'game_logo' : settings.S3_URL + str(obj.competition.game_type.game_logo) if obj.competition.game_type.game_logo else None,
			'competition_logo' : settings.S3_URL + str(obj.competition.competition_logo) if obj.competition.competition_logo else None,
			'competition_id' : obj.competition.id,
			'competition_name' : obj.competition.name,
			'participant_home' : obj.home_participant.name,
			'participant_home_logo' : settings.S3_URL + str(obj.home_participant.participant_logo) if obj.home_participant.participant_logo else None,
			'participant_away' : obj.away_participant.name,
			'participant_away_logo' : settings.S3_URL + str(obj.away_participant.participant_logo) if obj.away_participant.participant_logo else None,
			'result_header' : {
				'home': int(scoreline[0]),
				'away' : int(scoreline[1])
			},
			'odds' : []
		}

		for odds in event_odds:
			selection = [sel.bet_selection_type_details.name.lower() for sel in odds.bet_type.bet_selection_type.filter(selected=True)]
			
			map_option = None

			if odds.market_option == 'map' or odds.market_option == 'round':
				map_market_name = str(odds.game_market_name)
				map_number = re.findall(r"^MAP [1-9]", map_market_name.lstrip())
				map_option = "".join(map_number)

			odds_data = {
				'odds_id' : odds.id,
				'market_option' : odds.market_option,
				'game_market_name' : odds.game_market_name,
				'market_name' : odds.bet_type.name if odds.bet_type else odds.market_type_name,
				'handicap' : odds.handicap,
				'selection' : [sel.bet_selection_type_details.name.lower() for sel in odds.bet_type.bet_selection_type.filter(selected=True)],
				'map_option' : map_option,
				'result' : {
					'winner' : odds.bet_selection_won
				}
			}

			# if results:
			# 	odds_id = [row["odds_id"]for row in results['result']]
			# 	if odds.id in odds_id:
			# 		odds_result = next(item for item in results['result'] if item["odds_id"] == odds.id)

			# 		if odds_result['value'] != "":
			# 			allow_handicap = odds.bet_type.allow_handicap
			# 			handicap_value = float(odds.handicap) if odds.handicap is not 'NA' and odds.handicap is not None else False

			# 			if odds_result['result_type'] == 'Proposition':
			# 				odds_data['result'].update({'winner' : odds_result['value']})
						
			# 			elif odds_result['result_type'] == 'Scoreline':
			# 				home, away = odds_result['value'].split(':', 1)
			# 				home = float(home)
			# 				away = float(away)
			# 				winner = ''

			# 				if allow_handicap and handicap_value:
			# 					if 'over' in selection:
			# 						if (home+away) > handicap_value:
			# 							winner = selection[0]
			# 						elif (home+away) < handicap_value:
			# 							winner = selection[1]
			# 					elif 'home' in selection:
			# 						if handicap_value < 0:
			# 							home = home + (handicap_value)
			# 						elif handicap_value > 0:
			# 							away = away + (handicap_value)

			# 						if home > away:
			# 							winner = selection[0]
			# 						elif home < away:
			# 							winner = selection[1]
			# 						else:
			# 							winner = "draw"
			# 				else:
			# 					if home > away:
			# 						winner = selection[0]
			# 					elif home < away:
			# 						winner = selection[1]
			# 					else:
			# 						winner = "draw"
							
			# 				scoreline = odds_result['value'].split(':', 1)
			# 				odds_data['result'].update({ selection[i]: int(scoreline[i]) for i in range(0, len(selection))})
			# 				odds_data['result'].update({'winner' : winner})

			event_data['odds'].append(odds_data)		

		return event_data

class ListGameSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameType
		fields = ('id','name','short_name')

	def to_representation(self, obj):

		game = {
			'game_type_id' : obj.id,
			'game_type_name' : obj.name
		}

		events_data = []

		competitions = obj.competition_game_type.all().order_by('start_date')
		num_event = 0

		for row in competitions:
			events = row.event_set.all().order_by('event_date')

			for event in events:
				serializer = EventSerializer(event)
				events_data.append(serializer.data)
				num_event = num_event + 1

		game['events'] = events_data
		game['num_event'] = num_event

		return game

class GameSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameType
		fields = ('id','name','short_name')

	def to_representation(self, obj):
		all_games = 0
		competitions = obj.competition_game_type.all().order_by('start_date')
		event_data = []
		event_count = 0 

		for row in competitions:
			events = row.event_set.filter(
				status=True,
				event_closed_date__gte=datetime.datetime.now(),
				odds_event__status__in=["open"],
				odds_event__market_option="match",
				odds_event__bet_type=1).order_by('event_date').distinct()

			for event in events:
				event_count =  event_count + 1
				winner_odds = event.odds_event.filter(market_option="match").first()

				odds = {
					'event_id' : event.id,
					'event_name' : event.name,
					'event_date' : event.event_date.strftime("%Y-%m-%d %H:%M:%S") if event.event_date else None,
					'event_closed_date' : event.event_closed_date.strftime("%Y-%m-%d %H:%M:%S") if event.event_closed_date else None,
					'game_market_name' : winner_odds.bet_type.name,
					'competition_id' : row.id,
					'competition_name' : row.name,
					'competition_date' : row.start_date.strftime("%Y-%m-%d %H:%M:%S") if row.start_date else None,
					'game_type_id' : obj.id, 
					'home' : event.home_participant.name,
					'home_logo' : settings.S3_URL + str(event.home_participant.participant_logo) if event.home_participant.participant_logo else None,
					'away' : event.away_participant.name,
					'away_logo:' : settings.S3_URL + str(event.away_participant.participant_logo) if event.away_participant.participant_logo else None
				}

				for bet_selection in winner_odds.bet_type.bet_selection_type.filter(selected=True):
					selection =  bet_selection.bet_selection_type_details.name.lower()
					odds.update({selection+'_odds' : "%.2f" % round(winner_odds.odds[selection],2)})

				event_data.append(odds)

		return {
			'id' : obj.id,
			'name' : obj.name,
			'short_name' : obj.short_name,
			'game_logo' : settings.S3_URL + str(obj.game_logo) if obj.game_logo else None,
			'events' : event_data,
			'event_count' : event_count
		}

class GameAdsSerializer(serializers.ModelSerializer):

	class Meta:
		model = GameAds
		fields = ('id','ads_image','ads_url')

	def to_representation(self, obj):
		return {
			'id' : obj.id,
			'image_url' : settings.S3_URL + str(obj.ads_image) if obj.ads_image else None,
			'link_url' : obj.ads_url
		}

class MemberSerializer(serializers.ModelSerializer):

	class Meta:
		model = PartnerAccount
		fields = ('id','member_code',)

	def to_representation(self, obj):
		balance = obj.balance_partner_account.all().values(
			'member','operator_id','currency').annotate(balances=Sum('balance')).order_by('member')

		bets = []

		member_bets = obj.account_bets.filter(status="confirmed").order_by('date_created')

		for bet in member_bets:
			bets.append({
				'bet_id' : bet.bet_id.hashid,
				'event_name' : bet.odds_id.event.name,
				'competition_name' : bet.odds_id.event.competition.name,
				'game_market_name' : bet.odds_id.game_market_name,
				'bet_selection' : bet.bet_selection_type,
				'odds' : bet.odds,
				'stake' : bet.bet_amount,
				'status' : bet.status
			})
		
		return {
			'member_balance' : balance[0]['balances'] if balance else float(0.0),
			'member_bets' : bets
		}

class GCTransactionSerializer(serializers.ModelSerializer):

	class Meta:
		model = Transaction
		fields = ('transaction_id','description', 'currency', 'amount', 'reference_no','date_created', 'date_last_edited')

	def to_representation(self, obj):
		data = {
			'transaction_type' : obj.transaction_type,
			'currency' : obj.currency,
			'amount' : obj.amount,
			'date_created' : obj.date_created
		}

		if obj.transaction_type == 'deposit' or obj.transaction_type == 'withdraw':
			data.update({'reference_no' : obj.reference_no})
		else:
			data.update({
				# 'reference_no' : obj.reference_no,
				'competition_name' : obj.odd.event.competition.name,
				'event_name' : obj.odd.event.name,
				'game_market_name' : obj.odd.game_market_name,
				'transaction_type' : obj.transaction_type
			})

			if obj.bet_id is not None:
				data.update({
					'bet_selection': obj.bet.bet_selection_type,
					'odds' : math.floor(float(obj.bet.odds)*100)/100,
					'handicap' : obj.odd.odds_handicap[obj.bet.bet_selection_type] if obj.odd.odds_handicap else None,
					'status' : obj.bet.status })
			else:
				bet = BetPlacement.get(id=obj.reference_no)

				result = 'N/A'
				if bet.result:
					result = bet.winnings if bet.result == 'win' else -(bet.bet_amount)

				data.update({
					'bet_id' : bet.id,
					'reference_no' : bet.id,
					'bet_selection': bet.bet_selection_type,
					'odds' : round(bet.odds,2),
					'handicap' : obj.odd.odds_handicap[bet.bet_selection_type] if obj.odd.odds_handicap else None,
					'status' : bet.status,
					'earnings' : result })
		return data