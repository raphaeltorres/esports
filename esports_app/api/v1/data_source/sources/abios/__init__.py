from typing import Any, Dict, Iterator, List, Optional
from datetime import datetime
import logging
import re

from django.conf import settings

from game.models import GameProfile

from ..base import BaseDataSource
from .client import AbiosClient


LOGGER = logging.getLogger(__name__)


class AbiosDataSource(BaseDataSource):
    GAME_TYPE_ID_ABIOS_MAP = {
        1: 2,  # Dota 2 [abios: esports]
        5: 1,  # CS:GO [abios: esports]
        2: 3,  # LOL [abios: esports]
        12: 5,  # Overwatch [abios: esports]
        14: 14,  # KOG [abios: esports]
    }

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.client = AbiosClient(
            username=settings.DATA_SOURCE_ABIOS_USERNAME,
            password=settings.DATA_SOURCE_ABIOS_PASSWORD
        )

    def get_competitions(
            self,
            start_dt: datetime,
            end_dt: datetime
    ) -> Iterator[Dict[str, Any]]:

        self.client.login()

        for competition in self._get_competitions(start_dt, end_dt):
            game = competition.get('game')
            if not game:
                continue

            if competition.get('deleted_at'):
                continue

            events = self._get_events(competition)
            yield {
                'name': competition.get('title'),
                'short_name': competition.get('short_title'),
                'start_date': (
                    competition.get('start') + 'T00:00:00'
                    if competition.get('start') else None
                ),
                'end_date': (
                    competition.get('end') + 'T23:59:59'
                    if competition.get('end') else None
                ),
                'game_type': (
                    self.GAME_TYPE_ID_ABIOS_MAP[game.get('id')]
                    if game.get('id') else None
                ),
                'source': 'abios',
                'source_id': str(competition.get('id')),
                'events': events,
                'game_profile': (
                    events[0].get('game_profile')
                    if events else None
                ),
                'status': (competition.get('deleted_at') is None),
                'combo_bet': True
            }

    def _get_competitions(
            self,
            start_dt: datetime,
            end_dt: datetime
    ) -> Iterator[Dict[str, Any]]:
        series_iter = self.client.get_series(start_dt, end_dt)

        tournament_series_map = {}
        for series in series_iter:
            tournament_id = series.get('tournament_id')
            if tournament_id not in tournament_series_map:
                tournament_series_map[tournament_id] = []
            tournament_series_map[tournament_id].append(series)

            if len(tournament_series_map) < 10:
                continue

            for key, value in tournament_series_map.items():
                tournament = self.client.get_tournament(key)
                tournament['series'] = value
                yield tournament
            tournament_series_map = {}

        for key, value in tournament_series_map.items():
            tournament = self.client.get_tournament(key)
            tournament['series'] = value
            yield tournament

    def _get_events(self, competition: Dict[str, Any]) -> List[Dict[str, Any]]:
        series_list = competition.get('series')
        if not series_list:
            return []

        events_list = []

        for series in series_list:
            home_participant = self._get_participant(series, 0)

            if series.get('deleted_at'):
                continue

            if not home_participant:
                LOGGER.info(
                    'Not going to process series %s without home participant',
                    series.get('id')
                )
                continue

            away_participant = self._get_participant(series, 1)
            if not away_participant:
                LOGGER.info(
                    'Not going to process series %s without away participant',
                    series.get('id')
                )
                continue

            data = {
                'name': '{home} vs {away}'.format(
                    home=home_participant.get('name'),
                    away=away_participant.get('name')
                ),
                'event_date': (
                    self._reformat_dt(series.get('start'))
                    if series.get('start') else None
                ),
                'event_closed_date': (
                    self._reformat_dt(series.get('end'))
                    if series.get('end') else None
                ),
                'game_profile': self._get_game_profile_id(series),
                'live_stream': (
                    series.get('casters')[0].get('url')
                    if series.get('casters') else None
                ),
                'source_competition_id': competition.get('id'),
                'source_home_participant_id': (
                    series.get('rosters')[0].get('id')
                    if series.get('rosters') else None
                ),
                'source_away_participant_id': (
                    series.get('rosters')[1].get('id')
                    if (
                        series.get('rosters')
                        and len(series.get('rosters')) > 1
                    )
                    else None
                ),
                'source': 'abios',
                'source_id': str(series.get('id')),
                'home_participant': home_participant,
                'away_participant': away_participant,
                'status': (series.get('deleted_at') is None)
            }

            if not data.get('event_closed_date'):
                data['event_closed_date'] = data.get('event_date')

            events_list.append(data)
        return events_list

    def _get_participant(
            self,
            series: Dict[str, Any],
            pos: int
    ) -> Optional[Dict[str, Any]]:
        rosters = series.get('rosters')
        if not rosters:
            return None
        if len(rosters) <= pos:
            return None

        teams = rosters[pos].get('teams')
        if not teams:
            return None
        game = series.get('game')

        participant = teams[0]
        return {
            'name': participant.get('name'),
            'short_name': participant.get('short_name'),
            'game_type': (
                self.GAME_TYPE_ID_ABIOS_MAP[game.get('id')]
                if game and game.get('id') else None
            ),
            'participant_type': 'Team',
            'status': participant.get('deleted_at') is None,
            'source': 'abios',
            'source_id': str(participant.get('id'))
        }

    def _get_game_profile_id(self, series: Dict[str, Any]) -> Optional[int]:
        game_id = self.GAME_TYPE_ID_ABIOS_MAP[series['game']['id']]
        game_profile_list = (
            GameProfile.objects
            .filter(status=True, game_type__id=game_id)
            .values('id', 'game_profile_name')
        )
        for game_profile in game_profile_list:
            matches = re.match(
                r'^BO(?P<bet_of_num>\d)\ *.*$',
                game_profile['game_profile_name']
            )
            if not matches:
                continue
            if int(matches.group('bet_of_num')) == int(series.get('bestOf')):
                return game_profile['id']

        LOGGER.warning(
            'No game profile found for game_id: %s, bestOf: %s',
            game_id, series.get('bestOf')
        )
        return None

    @staticmethod
    def _reformat_dt(dt: str) -> str:
        return (
            datetime
            .strptime(dt, "%Y-%m-%d %H:%M:%S")
            .strftime("%Y-%m-%dT%H:%M:%S")
        )
