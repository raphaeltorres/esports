from typing import Any, Dict, List
import datetime
import logging

import requests


LOGGER = logging.getLogger(__name__)


class AbiosClient:
    BASE_API_URL = 'https://api.abiosgaming.com'
    OAUTH_ACCESS_TOKEN_API = BASE_API_URL + '/v2/oauth/access_token'
    TOURNAMENT_API = BASE_API_URL + '/v2/tournaments'

    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password
        self.token = None
        self.token_expires_in = None

    def login(self) -> bool:
        data = {
            'grant_type': 'client_credentials',
            'client_id': self.username,
            'client_secret': self.password
        }

        response = requests.post(
            self.OAUTH_ACCESS_TOKEN_API,
            data=data
        )

        if response.status_code != 200:
            LOGGER.warning('Unable to login in abios system')
            return False

        response_data = response.json()
        self.token = response_data['access_token']
        self.token_expires_in = datetime.datetime.now() \
            + datetime.timedelta(hours=1)
        return True


    def get_competitions(self) -> List[Dict[str, Any]]:
        params = {
            'access_token': self.token,
            'starts_after': (
                datetime.datetime.now()
                + datetime.timedelta(days=3)
                ).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'with[]': ['series', 'casters'],
            'games[]': [1, 2, 5, 12, 14]
        }
        response = requests.get(self.TOURNAMENT_API, params=params)

        if response.status_code != 200:
            LOGGER.warning(
                'Unable to get competition data from abios. HTTP Code: %s, %s',
                response.status_code, response.content
            )
            return []

        return response.json()['data']

