from typing import Any, Dict, List, Iterator, Optional, Tuple
import contextlib
import logging
import os

import requests
from django.conf import settings


LOGGER = logging.getLogger(__name__)


class EsportsClient:
    AUTHENTICATION_API = '/authentication'
    COMPETITION_API = '/competition'
    GAME_PROFILE_API = '/game-profile'
    EVENT_API = '/event'
    PARTICIPANT_API = '/participant'

    def __init__(
            self,
            username: Optional[str] = None,
            password: Optional[str] = None
    ) -> None:
        self.username = (
            username
            if username
            else settings.DATA_SOURCE_ESPORTS_USERNAME
        )

        self.password = (
            password
            if password
            else settings.DATA_SOURCE_ESPORTS_PASSWORD
        )

        self.base_api_url = settings.DATA_SOURCE_ESPORTS_BASE_API_URL
        self.token = None

    @contextlib.contextmanager
    def session(self) -> Iterator['EsportsClient']:
        try:
            self.start_session()
            yield self
        finally:
            self.stop_session()

    def start_session(self) -> None:
        self.request_session = requests.Session()
        self.request_session.headers.update({
            'User-Agent': 'esports-data-source-client/0.0.1'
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

    def get_game_profiles(self, game_type_id: int) -> List[Dict[str, Any]]:
        response = self.request_session.get(
            '{}{}'.format(
                self.base_api_url,
                self.GAME_PROFILE_API
            ),
            params={'game_type_id': game_type_id, 'status': True}
        )

        if response.status_code != requests.codes.ok:
            LOGGER.warning(
                'Unable to get game profiles, %s, %s, %s',
                game_type_id, response.status_code, response.content
            )
            return []

        return response.json()

    def create_competition(
            self,
            data: Dict[str, Any]
    ) -> Tuple[bool, Dict[str, Any]]:
        competition = self._get_competition(data)

        if competition:
            data.pop('game_profile')
            response = self.request_session.patch(
                '{0}{1}/{2}'.format(
                    self.base_api_url,
                    self.COMPETITION_API,
                    competition['id']
                ),
                data
            )

            if response.status_code != requests.codes.ok:
                LOGGER.error(
                    'Unable to update current competition %s, %s, %s',
                    data, response.status_code, competition
                )
                return False, {}

            return True, response.json()
        else:
            response = self.request_session.post(
                '{0}{1}'.format(
                    self.base_api_url,
                    self.COMPETITION_API
                ),
                data=data
            )

            if response.status_code != 201:
                LOGGER.error(
                    'Unable to create competition: %s . %s, %s',
                    data, response.status_code, response.content
                )
                return False, {}

            return True, response.json()

    def create_event(
            self,
            data: Dict[str, Any]
    ) -> Tuple[bool, Dict[str, Any]]:
        event = self._get_event(data)

        if event:
            data.pop('max_bet')
            data.pop('max_payout')
            data.pop('live_stream')
            data.pop('game_profile')
            response = self.request_session.patch(
                '{0}{1}/{2}'.format(
                    self.base_api_url,
                    self.EVENT_API,
                    event['id']
                ),
                data
            )

            if response.status_code != requests.codes.ok:
                LOGGER.error(
                    'Unable to update current event, %s, %s, %s,',
                    data, response.status_code, response.content
                )
                return False, {}
            return True, response.json()
        else:
            response = self.request_session.post(
                '{0}{1}'.format(self.base_api_url, self.EVENT_API),
                data=data
            )

            if response.status_code != 201:
                LOGGER.error(
                    'Unable to create event: %s, %s, %s,',
                    data, response.status_code, response.content
                )
                return False, {}
            return True, response.json()

    def create_participant(
            self,
            data: Dict[str, Any]
    ) -> Tuple[bool, Dict[str, Any]]:
        participant = self._get_participant(data)

        if participant:
            LOGGER.debug('Updating participant %s', data)
            response = self.request_session.patch(
                '{0}{1}/{2}'.format(
                    self.base_api_url,
                    self.PARTICIPANT_API,
                    participant['id']
                ),
                data
            )

            if response.status_code != requests.codes.ok:
                LOGGER.error(
                    'Unable to update current participant, %s, %s, %s,',
                    data, response.status_code, response.content
                )
                return False, {}

            return True, dict(response.json())
        else:
            response = self.request_session.post(
                '{0}{1}'.format(self.base_api_url, self.PARTICIPANT_API),
                data=data
            )

            if response.status_code != 201:
                LOGGER.error(
                    'Unable to create participant: %s, %s, %s,',
                    data, response.status_code, response.content
                )
                return False, {}

            return True, dict(response.json())

    def _get_competition(
            self,
            data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        params = {'source': data['source'], 'source_id': data['source_id']}
        response = self.request_session.get(
            '{0}{1}'.format(
                self.base_api_url,
                self.COMPETITION_API,
            ),
            params=params
        )

        if response.status_code != requests.codes.ok:
            LOGGER.warning(
                'Got an http error while trying to query for duplicate '
                'competition, %s, %s, %s',
                response.status_code, response.content, data
            )
            return None

        response_data = response.json()
        if len(response_data) == 0:
            return None

        return response_data[0]

    def _get_event(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        params = {'source': data['source'], 'source_id': data['source_id']}
        response = self.request_session.get(
            '{0}{1}'.format(self.base_api_url, self.EVENT_API),
            params=params
        )

        if response.status_code != requests.codes.ok:
            LOGGER.warning(
                'Got an http error while trying to query for duplicate '
                'event, %s, %s, %s,',
                response.status_code, response.content, data
            )
            return None

        response_data = response.json()
        if len(response_data) == 0:
            return None

        return response_data[0]

    def _get_participant(
            self,
            data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        params = {'source': data['source'], 'source_id': data['source_id']}
        response = self.request_session.get(
            '{0}{1}'.format(self.base_api_url, self.PARTICIPANT_API),
            params=params
        )

        if response.status_code != requests.codes.ok:
            LOGGER.warning(
                'Got an http error while trying to query for duplicate '
                'event, %s, %s, %s,',
                response.status_code, response.content, data
            )
            return None

        response_data = response.json()
        if len(response_data) == 0:
            return None
        return response_data[0]
