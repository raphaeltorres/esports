from typing import Any, Dict, List, Optional
import logging

from data_source_client.esports_client import EsportsClient
from data_source_client.events.bus import register_listener
from data_source_client.events.types import SOURCE_COMPETITION_CREATED


LOGGER = logging.getLogger(__name__)
esports_client = EsportsClient()
esports_client.login()


@register_listener([SOURCE_COMPETITION_CREATED])
def on_source_competition_created(
        event_type: str,
        event_data: Dict[str, Any]
) -> None:
    event_data['game_type'] = event_data['game_type_id']

    competition = esports_client.create_competition(event_data)

    events_list = event_data.get('events')
    if events_list:
        create_events(competition, events_list)

def create_events(
        competition: Dict[str, Any],
        events_list: List[Dict[str, Any]]
) -> None:
    for event in events_list:
        home_participant = event.get('home_participant')
        if home_participant:
            home_participant = create_participant(home_participant)
        away_participant = event.get('away_participant')
        if away_participant:
            away_participant = create_participant(away_participant)

        event['competition'] = competition['id']
        event['home_participant'] = (
                home_participant.get('id')
                if home_participant else None
        )
        event['away_participant'] = (
                away_participant.get('id')
                if away_participant else None
        )
        event['ground_type'] = 'Neutral'
        esports_client.create_event(event)

def create_participant(
        participant: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    participant['game_type'] = participant.get('game_type_id')
    return esports_client.create_participant(participant)
