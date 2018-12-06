import math
from django.conf import settings
from django.utils import timezone
from urllib.parse import urlparse
from game.models import GameSettings
from django.apps import apps
import requests, logging
from django.db import transaction
from django.db import connection
from django.conf import settings

def get_client_ip(request):
    true_client_ip = request.META.get('True-Client-IP')
    if true_client_ip:
        ip = true_client_ip
    else:
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
    return ip
    
def partner_member_log(log_data):
    with transaction.atomic():
        channel_count = '{}_count'.format(log_data['channel'])
        log_type = log_data['log_type']

        cursor = connection.cursor()
        partner = connection.cursor()

        cursor.execute("""INSERT INTO partner_member_log (token,member_code,partner_id,channel,log_type,ip_address,log_datetime) 
                            VALUES (%s,%s,%s,%s,%s,%s, %s)""", (
                                log_data['token'], 
                                log_data['member_code'], 
                                log_data['partner_id'], 
                                log_data['channel'], 
                                log_type, 
                                log_data['ip_address'],
                                timezone.now()))

        cursor.close()
        partner.close()

def socket_notification(ids):
    odds =  apps.get_model('competition', 'Odds').objects.filter(id__in=ids)

    url = settings.SOCKET_URL
    game_client =  {'room' : 'gameclient', 'event': 'gameclient-socket', 'data' : [] }
    trading = {'room' : 'odds', 'event': 'update','data' : [] }

    if odds:
        for row in odds:
            
            gc_data = {
                'handicap' : row.handicap,
                'market_option' : row.market_option,
                'odds_id' : row.id,
                'status' : row.status,
                'max_bet_amount' : row.max_bet_amount
            }

            trading_data ={
                'handicap' : row.bet_type.allow_handicap,
                'status' : row.status,
                'market_option' : row.market_option,
                'handicap_value' : row.handicap,
                'odds_id' : row.id
            }

            for i,j in enumerate(row.odds):
                gc_data.update({j : row.odds[j] })
                trading_data.update({j : row.odds[j] })
                
            game_client['data'].append(gc_data)
            trading['data'].append(trading_data)

        game_client_socket = requests.post(url, json=game_client)
        trading_socket = requests.post(url, json=trading)
        now = timezone.now()

        for_log = """
                    =================================
                    event_id: {}
                    datetime: {}
                    socket_response: 
                    {}
                    =================================
                    """.format(odds.first().event.id, trading_socket.json(), now.strftime("%Y%m%d%H%M%S"))
            
        datenow = now.strftime("%Y-%m-%d")
        logging.basicConfig(filename='{}/logs/in_play_{}.log'.format(settings.BASE_DIR,datenow),level=logging.INFO, format='%(asctime)s %(message)s')
        logging.info(for_log)
            
        print(game_client_socket.json())
        print(trading_socket.json())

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

# This holds the ranges for base_spread. these ranges are used for setting automatic base_spread. will change the naming as it's confusing
def base_spread_range(odds):
    odds_ = {}
    for k,v in odds.items():
        if v >= 0:
            odds_.update({k: v})

    odds_key = min(odds_, key=odds.get)
    odds_val = odds_[odds_key]

    if odds_val < 0:
        return False

    if odds_val == 0:
        manual_base_spread = 0
    elif odds_val >= 0.01 and odds_val <= 0.09:
        manual_base_spread = 8
    elif odds_val >= 0.1 and odds_val <= 0.29:
        manual_base_spread = 12
    elif odds_val >= 0.3 and odds_val <= 0.49:
        manual_base_spread = 16
    elif odds_val >= 0.5 and odds_val <= 0.69:
        manual_base_spread = 20
    elif odds_val >= 0.7:
        manual_base_spread = 24

    return manual_base_spread

def get_spread(odds_val):

    if odds_val == 0:
        manual_base_spread = 0
    elif odds_val >= 0.01 and odds_val <= 0.09:
        manual_base_spread = 8
    elif odds_val >= 0.1 and odds_val <= 0.29:
        manual_base_spread = 12
    elif odds_val >= 0.3 and odds_val <= 0.49:
        manual_base_spread = 16
    elif odds_val >= 0.5 and odds_val <= 0.69:
        manual_base_spread = 20
    elif odds_val >= 0.7:
        manual_base_spread = 24

    return manual_base_spread


