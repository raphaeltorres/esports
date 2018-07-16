from django.shortcuts import render
import requests
from django.conf import settings
from django.http import HttpResponse

# Create your views here.

def games(request):
	'''
		@Description: List of all Game Types
	'''
	api_endpoint = '{}game'.format(settings.API_URL)
	api_token = 'Token {}'.format(settings.API_TOKEN)
	r = requests.get(api_endpoint, headers={'Authorization': api_token})
	
	context = {
		"game_list": r.json()
	}

	return render(request, 'game/index.html', context)


def events(request, id):
	'''
		@Params: id = game_type_id
	'''
	api_endpoint = '{}market-straight/?game_type_id={}'.format(settings.API_URL, id)
	api_token = 'Token {}'.format(settings.API_TOKEN)
	r = requests.get(api_endpoint, headers={'Authorization': api_token})

	context = {
		"market_straight": r.json()
	}

	return render(request, 'event/index.html', context)


def event_detail(request, id):
	'''
		@Params: id = event_id
	'''
	api_endpoint = '{}market-straight/{}'.format(settings.API_URL, id)
	api_token = 'Token {}'.format(settings.API_TOKEN)
	r = requests.get(api_endpoint, headers={'Authorization': api_token})
	data = r.json()
	odds = data.get('odds')

	h = ['home', 'odd', 'over', 'yes']
	a = ['away', 'even', 'under', 'no']
	d = ['draw']

	match = []
	maps = []
	rounds = []

	for row in odds:
		home = row.get('selection')[0]
		away = row.get('selection')[1]

		if home in h:
			row.update({"mod_home_odds": row.get(home)})
		if away in a:
			row.update({"mod_away_odds": row.get(away)})

		if row['market_option'].lower() == 'match':
			match.append(row)
		elif row['market_option'].lower() == 'map':
			maps.append(row)
		elif row['market_option'].lower() == 'round':
			rounds.append(row)


	partner_account = '{}partner-account/'.format(settings.API_URL)
	partner_req = requests.get(partner_account, headers={'Authorization': api_token})

	context = {
		"market_straight_detail": data,
		"match_markets" : match,
		"map_markets" : maps,
		"round_markets" : rounds,
		"partner_account" : partner_req.json(),
		"get_client_ip" :  get_client_ip(request),
	}

	return render(request, 'event/detail.html', context)

def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def place_bet(request):
	'''
		@Description: placing of bets
	'''
	data = {
		"odds_id": request.POST.get('odds_id'),
		"bet_amount": request.POST.get('bet_amount'),
		"bet_selection_type": request.POST.get('bet_selection_type'),
		"odds": request.POST.get('odds'),
  		"partner_account": request.POST.get('partner_account'),
		"ip_address": request.POST.get('ip_address'),
		"status": "confirmed"
	}
	
	api_endpoint = '{}bets/'.format(settings.API_URL)
	api_token = 'Token {}'.format(settings.API_TOKEN)
	r = requests.post(api_endpoint, headers={'Authorization': api_token}, data=data)

	print(r.status_code)

	return HttpResponse('asdadsa')
