from contextlib import contextmanager
from typing import Any, Dict, List, Iterator, Optional, Tuple
import logging

import requests


LOGGER = logging.getLogger(__name__)


class EsportsClient:
    AUTHENTICATION_API = '/authentication'
    ODDS_COMPARISION_SOURCE_API = '/v1/odds-comparison-source/'

    def __init__(
            self,
            username: str,
            password: str,
            base_api_url: str
    ) -> None:
        self.username = username
        self.password = password
        self.base_api_url = base_api_url
        self.token = None

    @contextmanager
    def session(self) -> Iterator['EsportsClient']:
        try:
            LOGGER.debug('Starting esports client session...')
            self.start_session()
            LOGGER.debug('Done starting esports client session.')
            yield self
        finally:
            LOGGER.debug('Stoping esports client session...')
            self.stop_session()
            LOGGER.debug('Done stoping esports client session.')

    def start_session(self) -> None:
        self.request_session = requests.Session()
        self.request_session.headers.update({
            'User-Agent': 'esports-odds-comparison-client/0.0.1'
        })

    def stop_session(self) -> None:
        self.request_session.close()

    def login(self) -> bool:
        data = {
            'username': self.username,
            'password': self.password
        }
        response = self.request_session.post(
            self.base_api_url + self.AUTHENTICATION_API,
            data=data,
            headers={
                'Authorization': 'Token 2e66a71f799c485ad7e4f44df1d1427febdf3e47'
            }
        )

        if response.status_code != 200:
            LOGGER.warning(
                'Unable to login into esports system: %s, %s',
                response.status_code, response.content
            )
            return False

        self.token = response.json()['token']
        self.request_session.headers.update({
            'Authorization': 'Token {}'.format(self.token)
        })
        return True

    def create_odds_comparison_source(
            self, data: Dict[str, Any]
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        response = self.request_session.post(
            self.base_api_url + self.ODDS_COMPARISION_SOURCE_API,
            json=data
        )

        if response.status_code != 201:
            LOGGER.error(
                'Unable to create odds comparison source: %s, %s',
                response.status_code, response.content
            )
            return False, None

        return True, response.json()

    def list_odds_comparison_source(self, **kwargs) -> List[Dict[str, Any]]:
        response = self.request_session.get(
            self.base_api_url + self.ODDS_COMPARISION_SOURCE_API,
            params=kwargs
        )

        if response.status_code == 404:
            return []
        elif response.status_code != 200:
            LOGGER.error(
                'Unable to list odds comparison source: %s, %s',
                response.status_code, response.content
            )
            return []
        return response.json()['results']

    def update_odds_comparison_source(
            self, pk: int, data: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        response = self.request_session.patch(
            '{0}{1}/'.format(
                self.base_api_url + self.ODDS_COMPARISION_SOURCE_API,
                pk
            ),
            json=data
        )

        if response.status_code == 200:
            return []
        elif response.status_code != 200:
            LOGGER.error(
                'Unable to list odds comparison source: %s, %s',
                response.status_code, response.content
            )
        return response.json()
