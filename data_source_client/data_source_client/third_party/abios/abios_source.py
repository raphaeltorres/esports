from typing import Any, Dict, List, Optional
import datetime
import logging
import re

from data_source_client.data_source import register_source
from data_source_client.events.bus import EventBus
from data_source_client.events.types import SOURCE_COMPETITION_CREATED
from data_source_client.esports_client import EsportsClient


from .client import AbiosClient


LOGGER = logging.getLogger(__name__)
client = AbiosClient(
    username='rapidinc',
    password='8367857ee8dd9ccce59eaa30fa83dac8c2611691c133eeead1'
)
GAME_TYPE_ID_ABIOS_MAP = {
    1: 2,  # Dota 2 [abios: esports]
    5: 1,  # CS:GO [abios: esports]
    2: 3,  # LOL [abios: esports]
    12: 5,  # Overwatch [abios: esports]
    14: 14,  # KOG [abios: esports]
}


esports_client = EsportsClient()


@register_source
def abios_competition_source(event_bus: EventBus) -> None:
    if abios_competition_source.next_run_in and \
            abios_competition_source.next_run_in > datetime.datetime.now():
        return

    client.login()
    esports_client.login()
    for competition in client.get_competitions():
        game = competition.get('game')
        if not game:
            continue

        event_bus.on_event(
            SOURCE_COMPETITION_CREATED,
            {
                'name': competition.get('title'),
                'short_name': competition.get('abbrev'),
                'start_date': competition.get('start') + 'T00:00:00',
                'end_date': (
                    competition.get('end') + 'T23:59:59'
                    if competition.get('end') else None
                ),
                'game_type_id': (
                    GAME_TYPE_ID_ABIOS_MAP[game.get('id')]
                    if game.get('id') else None
                ),
                'source': 'abios',
                'source_id': str(competition.get('id')),
                'events': _get_events(competition)
            }
        )

    abios_competition_source.next_run_in = datetime.datetime.now() + datetime.timedelta(minutes=15)

abios_competition_source.next_run_in = None


def _get_events(competition: Dict[str, Any]) -> List[Dict[str, Any]]:
    series_list = competition.get('series')
    if not series_list:
        return []

    return [
        {
            'name': series.get('title'),
            'event_date': series.get('start'),
            'event_closed_date': series.get('end'),
            'game_profile_id': _get_game_profile_id(series),
            'live_stream': (
                series.get('casters')[0].get('ur')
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
            'home_participant': _get_participant(series, 0),
            'away_participant': _get_participant(series, 1),
        }
        for series in series_list
    ]


def _get_participant(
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
        'game_type_id': (
            GAME_TYPE_ID_ABIOS_MAP[game.get('id')]
            if game and game.get('id') else None
        ),
        'participant_type': 'Team',
        'status': 'True',
        'source': 'abios',
        'source_id': str(participant.get('id'))
    }


def _get_game_profile_id(series: Dict[str, Any]) -> Optional[int]:
    game_id = GAME_TYPE_ID_ABIOS_MAP[series['game']['id']]
    game_profile_list = esports_client.get_game_profiles(game_id)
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
        'No game profile found for %s, %s',
        series, game_profile_list
    )
    return None
