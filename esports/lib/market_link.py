import json
from django.db import connection
from competition.models import Odds
from esports.utils import base_spread_range, get_spread


def crossmarket(obj, odds):
	'''
	obj = Odds Object
	odds = Odds parameters
	'''
	if obj.market_link:

		# Changed Odds
		oddsA_key = ''.join(odds.keys()) if odds.keys() else None
		oddsA_val = odds.get(oddsA_key)

		for ok,ov in obj.odds.items():
			if ok != oddsA_key:
				link_odds_key = ok
				link_odds_val = ov

		conn, desc = get_market_links(obj)

		for row in conn.fetchall():
			raw = dict(zip([col[0] for col in desc], row))

			link_odds_id = raw.get('id') # odds_id
			market_link = json.loads(raw.get('market_link')) # grouping

			for k, v in market_link.items():
				o = Odds.objects.get(pk=link_odds_id)
				sets = handle_sets(o, k, oddsA_val)

				# if v == 1.2:
				# 	sets = handle_sets(o, k, link_odds_val)
				# if v == 1.1:
				# 	sets = handle_sets(o, k, oddsA_val)


def get_market_links(obj):

	market_link_group = list(obj.market_link.values())[0]
	print(".......................")
	print(market_link_group)

	ml_where = ""
	if market_link_group:
		ml_where = "AND market_link LIKE '%: {}%'".format(market_link_group)

	conn = connection.cursor()
	sql = """SELECT id, odds, market_link, game_market_name
			 FROM competition_odds
			 WHERE event_id = {}
			 AND json_length(market_link) > 0
			 AND id != {}
			 {}""".format(obj.event_id, obj.id, ml_where)


	print(sql)

	conn.execute(sql)
	desc = conn.description
	return conn, desc


def handle_sets(obj, key, val):
	home = ['home','odd', 'over', 'yes']
	away = ['away','even', 'under', 'no']
	draw = ['draw']

	selectionA = key
	oddA = val

	if selectionA in home:
		selectionB = away[home.index(selectionA)]

	if selectionA in away:
		selectionB = home[away.index(selectionA)]

	base_spread = obj.base_spread
	manual_base_spread = obj.manual_base_spread

	if manual_base_spread:
		spread = float(base_spread) / 100
	else:
		base_spread = base_spread_range(obj.odds)
		spread = float(base_spread) / 100

	oddB = round( -1-(spread-(1-oddA)) if (spread-(1-oddA)) < 0 else 1-(spread-(1-oddA)), 2)
	obj.odds[selectionA] = oddA
	obj.odds[selectionB] = oddB
	obj.base_spread = base_spread

	if not manual_base_spread:
		obj.base_spread = base_spread_range(obj.odds)

	if oddA < 0:
		print(oddA, oddB)
		new_b = float(get_spread(oddB)) / 100
		new_b_ = get_spread(oddB)
		new_h = oddB
		new_a = round( -1-(new_b-(1-new_h)) if (new_b-(1-new_h)) < 0 else 1-(new_b-(1-new_h)), 2)
		obj.odds[selectionB] = new_h
		obj.odds[selectionA] = new_a
		obj.base_spread = new_b_

	obj.save()
	obj.odds_socket


