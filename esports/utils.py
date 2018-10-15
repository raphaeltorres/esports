import math
from django.conf import settings
from urllib.parse import urlparse
from game.models import GameSettings

def frange(x, y, jump):
	while x < y:
		yield x
		x += jump

def millify(n):
	n = float(n)
	millnames = ['','K',' M','B','T']
	millidx = max(0,min(len(millnames)-1,int(math.floor(0 if n == 0 else math.log10(abs(n))/3))))
	return '{:.02f}{}'.format(n/10**(3*millidx),millnames[millidx])

def formaturl(participant_logo):
    if participant_logo:
        check_url = urlparse(participant_logo)
        is_logo = all([check_url.scheme, check_url.netloc])
        if not is_logo:
            participant_logo = settings.CLOUD_FRONT_URL + settings.MEDIA_URL + str(participant_logo)
    else:
        participant_logo = None

    return participant_logo

def general_settings():
    general_settings = {}
    gs = GameSettings.objects.all()

    for x in gs:
        val = float(math.floor(x.setting_value* 10 ** 2) / 10 ** 2)
        general_settings.update({x.setting_key: val})

    return general_settings

def get_max_bet_amount(market_option, market_name, max_bet_weightage, game_settings, max_bet):
    max_bet_amount = max_bet * max_bet_weightage

    if market_option in ['map', 'round']:
        market_short_name = "".join([ x[0] for x in market_name.split() ]).lower()
        market_short_name = 'win' if market_short_name == 'w' else market_short_name

        if game_settings.get('map_round_'+market_short_name):
            max_bet_weightage = game_settings.get('map_round_'+market_short_name)
            max_bet_amount = max_bet * max_bet_weightage

    return max_bet_amount


