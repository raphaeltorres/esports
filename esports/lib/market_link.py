import json
from django.db import connection
from competition.models import Odds
from esports.utils import base_spread_range


def crossmarket(obj, odds):
	'''
	obj = Odds Object
	odds = Odds parameters
	'''

	# Changed Odds
	oddsA_key = ''.join(odds.keys()) if odds.keys() else None
	oddsA_val = odds.get(oddsA_key)

	for ok,ov in obj.odds.items():
		if ok != oddsA_key:
			link_odds_key = ok
			link_odds_val = ov

	# obj.odds.pop(oddsA_key)
	# link_odds_key = ''.join(obj.odds.keys()) if obj.odds.keys() else None
	# link_odds_val = obj.odds.get(link_odds_key)

	# print("=======================")
	# print("ODDS: {}".format(odds))
	# print(oddsA_key, oddsA_val)
	# print(obj.id, obj.odds)
	# print("=======================")

	conn, desc = get_market_links(obj)

	for row in conn.fetchall():
		raw = dict(zip([col[0] for col in desc], row))
		# print("---------------------")
		# print(raw['id'],raw['odds'])
		# print("---------------------")

		link_odds_id = raw.get('id') # odds_id
		market_link = json.loads(raw.get('market_link')) # grouping

		for k, v in market_link.items():
			# print(obj.odds)
			# print(k, v)
			# print(link_odds_key,link_odds_val)
			# print("\n\r")
			o = Odds.objects.get(pk=link_odds_id)

			print("LINK ODDS ID: {}".format(link_odds_id))
			print("LINK ODDS BASE_SPREAD: {}".format(o.base_spread))

			if v == 1.2:
				sets = handle_sets(o, k, link_odds_val)
			if v == 1.1:
				# print("1.1=========")
				sets = handle_sets(o, k, oddsA_val)


def get_market_links(obj):
	conn = connection.cursor()
	sql = """SELECT id, odds, market_link, game_market_name
			 FROM competition_odds
			 WHERE event_id = {}
			 AND json_length(market_link) > 0
			 AND id != {}""".format(obj.event_id, obj.id)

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
	obj.save()

	print("MANUAL BASE SPREAD: {}".format(manual_base_spread))
	print("SPREAD: {}".format(spread))
	print("ODD A: {}".format(oddA))
	print("ODD B: {}".format(oddB))
	print("\n\r")


