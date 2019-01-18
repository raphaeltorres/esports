from typing import Any, Dict, List, Iterator
from datetime import datetime, timedelta
import logging

import requests


LOGGER = logging.getLogger(__name__)


class AbiosClient:
    BASE_API_URL = 'https://api.abiosgaming.com'
    OAUTH_ACCESS_TOKEN_API = BASE_API_URL + '/v2/oauth/access_token'
    TOURNAMENT_API = BASE_API_URL + '/v2/tournaments'
    SERIES_API = BASE_API_URL + '/v2/series'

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
            LOGGER.warning(
                'Unable to login in abios system, %s, %s',
                response.status_code, response.content
            )
            return False

        response_data = response.json()
        self.token = response_data['access_token']
        self.token_expires_in = datetime.now() \
            + timedelta(hours=1)
        return True

    def get_series(
            self,
            start_dt: datetime,
            end_dt: datetime
    ) -> Iterator[Dict[str, Any]]:
        page = 1
        last_page = 1
        while page <= last_page:
            params = {
                'access_token': self.token,
                'starts_after': start_dt.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'starts_before': end_dt.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'games[]': [1, 2, 5, 12, 14],
                'page': page
            }
            response = requests.get(self.SERIES_API, params=params)

            if response.status_code != 200:
                LOGGER.warning(
                    'Unable to get competition data from abios. HTTP Code: %s, %s',
                    response.status_code, response.content
                )
                break

            page += 1
            response_json = response.json()
            last_page = response_json.get('last_page', last_page)
            yield from response_json['data']

    def get_tournament(
            self,
            tournament_id: int
    ) -> Dict[str, Any]:
        params = {
            'access_token': self.token,
            'with[]': ['casters'],
        }
        response = requests.get(
            '{0}/{1}'.format(self.TOURNAMENT_API, tournament_id),
            params=params
        )

        if response.status_code != 200:
            LOGGER.warning(
                'Unable to get competition data from abios. HTTP Code: %s, %s',
                response.status_code, response.content
            )
            return {}

        return response.json()
