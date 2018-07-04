from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from competition.models import Competition, Event, Odds
from game.models import GameProfileMarket
from cerberus import Validator
from bet.models import BetType, BetSelectionType
from game.models import GameType
from role.models import *
from .models import *

class MarketKeepOddsSerializer(serializers.ModelSerializer):
	
	class Meta:
		model = Odds
		fields = ('id', )

	def frange(self, x, y, jump):
		while x < y:
			yield x
			x += jump

	def to_representation(self, obj):
		h = ['home', 'odd', 'over', 'yes']
		a = ['away', 'even', 'under', 'no']
		d = ['draw']
		
		handicap = False

		if obj.bet_type.allow_handicap and (obj.handicap_from == 0 and obj.handicap_to == 0):
			handicap_from = obj.handicap_from
			handicap_to = obj.handicap_to

			try:
				hf = float(handicap_from)
				ht = float(handicap_to)
				interval = float(obj.interval)

				handicap = list(self.frange(hf, ht, interval))
				if handicap[-1] < ht:
					handicap.append(ht)
			except ValueError:
				pass

		market_data = {
			'odds_id' : obj.id,
			'market_option' : obj.market_option,
			'game_market_name' : obj.game_market_name if obj.game_market_name else obj.market_type_name,
			'market_name' : obj.market_type_name,
			'lock_bets': obj.lock_bets,
			'handicap' : handicap,
			'status' : obj.status,
			'selection': [row.bet_selection_type_details.name.lower() for row in obj.bet_type.bet_selection_type.all() if row.selected],
			'market_type_name' : obj.market_type_name,
			'market_type_short_name' : obj.market_type_short_name,
			'handicap_from' : obj.handicap_from,
			'handicap_to' : obj.handicap_to,
			'handicap_value' : obj.handicap,
			'interval' : obj.interval
		}

		bet_selection_type = obj.bet_type.bet_selection_type.filter(selected=True)

		for st in bet_selection_type:
			selection_type_name = st.bet_selection_type_details.name.lower()

			if selection_type_name in h:
				total_bets = obj.total_bets_home

			if selection_type_name in a:
				total_bets = obj.total_bets_away
			
			if selection_type_name in d:
				total_bets_draw = obj.total_bets_draw

			if selection_type_name in obj.odds:
				market_data.update({
					selection_type_name: obj.odds[selection_type_name],
					'total_bets_{}'.format(selection_type_name): sum(total_bets),
					'number_bets_{}'.format(selection_type_name): len(total_bets)
				})

			if selection_type_name == 'home':
				market_data.update({
					'total_bets_draw': 0,
					'number_bets_draw': 0
			})

		return market_data

class MarketKeepDetailSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id', )

	def frange(self, x, y, jump):
		while x < y:
			yield x
			x += jump

	def to_representation(self, obj):

		game_profile = obj.competition.game_profile.profilemarket.filter(selected=True)
		num_maps = obj.competition.game_profile.num_maps

		odd_event = obj.odds_event.filter(status='keep')

		if odd_event.count() <= 0:
			round_maps = game_profile.filter(market_option='round')

			if round_maps.count() > 0 and num_maps > 0:
				i = 1
				for i in range(i, num_maps + 1):
					for rm in round_maps:
						rm_data = {}
						rm_bet_sel = rm.market_type.bet_type.bet_selection_type.filter(selected=True)

						for sel in rm_bet_sel:
							rm_data[sel.bet_selection_type_details.name.lower()] = float(0.00)

						odds  = {
							'event' : obj,
							'game_market_profile' : rm, 
							'bet_type': rm.market_type.bet_type,
							'game_market_name' : 'MAP {} {}'.format(i, rm.game_market_name),
							'market_type_name' : 'MAP {} {}'.format(i, rm.game_market_name),
							'market_option': rm.market_option,
							'order_number': rm.order_number,
							'lock_bets' : True,
							'odds' : rm_data
						}

						odds_id = Odds.objects.create(**odds)

			for row in game_profile.exclude(market_option='round'):
				odd_data = {}
				bet_sel = row.market_type.bet_type.bet_selection_type.filter(selected=True)
			
				for selec in bet_sel:
					odd_data[selec.bet_selection_type_details.name.lower()] = float(0.00)

				odds  = {
					'event' : obj,
					'game_market_profile' : row,
					'bet_type': rm.market_type.bet_type,
					'game_market_name' : row.game_market_name,
					'market_type_name' : row.game_market_name,
					'market_option': row.market_option,
					'order_number': row.order_number,
					'lock_bets' : True,
					'odds' : odd_data
				}

				odds_id = Odds.objects.create(**odds)


		serializers = MarketKeepOddsSerializer(odd_event, many=True)

		return {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'competition' : obj.competition.name,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'market_profile' : obj.competition.market_profile.name,
			'market_profile_id' : obj.competition.market_profile.id,
			'participant_home' : obj.home_participant.name,
			'participant_away' : obj.away_participant.name,
			'num_markets' : odd_event.count(),
			'odds' : serializers.data
		}

class MarketKeepSerializer(serializers.ModelSerializer):

	class Meta:
		model = Event
		fields = ('id', )

	def frange(self, x, y, jump):
		while x < y:
			yield x
			x += jump

	def to_representation(self, obj):

		game_profile = obj.competition.game_profile.profilemarket.filter(selected=True)
		num_maps = obj.competition.game_profile.num_maps

		odd_event = obj.odds_event.filter(status='keep')

		if odd_event.filter(market_option='match').count() <= 0:
			round_maps = game_profile.filter(market_option='round')

			if round_maps.count() > 0 and num_maps > 0:
				i = 1
				for i in range(i, num_maps + 1):
					for rm in round_maps:
						rm_data = {}
						rm_bet_sel = rm.market_type.bet_type.bet_selection_type.filter(selected=True)

						for sel in rm_bet_sel:
							rm_data[sel.bet_selection_type_details.name.lower()] = float(0.00)

						odds = {
								'event' : obj,
								'game_market_profile' : rm, 
								'bet_type': rm.market_type.bet_type,
								'game_market_name' : 'MAP {} {}'.format(i, rm.game_market_name),
								'market_type_name' : 'MAP {} {}'.format(i, rm.game_market_name),
								'market_option': rm.market_option,
								'order_number': rm.order_number,
								'lock_bets' : True,
								'odds' : rm_data
						}

						odds_id = Odds.objects.create(**odds)

			for row in game_profile.exclude(market_option='round'):
				odd_data = {}
				bet_sel = row.market_type.bet_type.bet_selection_type.filter(selected=True)
			
				for selec in bet_sel:
					odd_data[selec.bet_selection_type_details.name.lower()] = float(0.00)

				odds  = {
					'event' : obj,
					'game_market_profile' : row, 
					'bet_type': row.market_type.bet_type,
					'game_market_name' : row.game_market_name,
					'market_type_name' : row.game_market_name,
					'market_option': row.market_option,
					'order_number': row.order_number,
					'lock_bets' : True,
					'odds' : odd_data
				}

				odds_id = Odds.objects.create(**odds)

		serializers = MarketKeepOddsSerializer(odd_event.filter(market_option='match'), many=True)

		return {
			'event_id' : obj.id,
			'event_name' : obj.name,
			'event_date' : obj.event_date,
			'competition' : obj.competition.name,
			'game_type_id' : obj.competition.game_type.id,
			'game_type_name' : obj.competition.game_type.name,
			'market_profile' : obj.competition.market_profile.name,
			'market_profile_id' : obj.competition.market_profile.id,
			'participant_home' : obj.home_participant.name,
			'participant_away' : obj.away_participant.name,
			'num_markets' : odd_event.count(),
			'odds' : serializers.data
		}