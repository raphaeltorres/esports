from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from competition.models import Competition, Event, Participant
from game.models import GameProfile


class EventTest(TestCase):
    API_ENDPOINT = '/api/game-client/v2/event'
    fixtures = [
        'outcome_type', 'selection_type', 'bettype',
        'betoutcome', 'betselection', 'game_type'
    ]

    def setUp(self) -> None:
        self.game_profile = GameProfile.objects.create(
            game_type_id=1,
            game_profile_name='test-game-profile-name',
            description='test description',
            status=True
        )
        self.competition = Competition.objects.create(
            name='test-competition',
            short_name='test',
            game_type_id=1,
            status=True,
            order_number=1,
            game_profile_id=self.game_profile.id,
            start_date='2019-01-01 22:38:00',
            end_date='2019-01-07 22:38:00',
        )
        self.participant_home = Participant.objects.create(
            game_type_id=1,
            name='test-home-participant',
            short_name='home'
        )
        self.participant_away = Participant.objects.create(
            game_type_id=1,
            name='testa-away-participant',
            short_name='away'
        )
        self.event = Event.objects.create(**{
            'name': 'test-event',
            'competition_id': self.competition.id,
            'home_participant_id': self.participant_home.id,
            'away_participant_id': self.participant_away.id,
            'description': 'test description',
            'ground_type': 'Home',
            'status': True,
            'event_date': '2019-01-01 23:05:00',
            'event_closed_date': '2019-01-07 23:05:00',
            'source': 'abios',
            'source_id': '1'
        })

    def test_basic_get_sucess(self) -> None:
        with patch('gcapi.views.EventV2ViewSet') as event_viewset:
            event_viewset.authentication_class = ()
            event_viewset._track_channel = MagicMock()

            client = APIClient()
            response = client.get('/api/game-client/v2/event')
            self.assertEqual(200, response.status_code, response.content)

    def test_undefined_in_id_query_params(self) -> None:
        with patch('gcapi.views.EventV2ViewSet') as event_viewset:
            event_viewset.authentication_class = ()
            event_viewset._track_channel = MagicMock()

            client = APIClient()
            response = client.get(
                '/api/game-client/v2/event',
                {
                    'game_id': 'undefined',
                    'event_id': 'undefined',
                }
            )
            self.assertEqual(400, response.status_code, response.content)

    def test_undefined_date_query_param(self) -> None:
        with patch('gcapi.views.EventV2ViewSet') as event_viewset:
            event_viewset.authentication_class = ()
            event_viewset._track_channel = MagicMock()

            client = APIClient()
            response = client.get(
                '/api/game-client/v2/event',
                {
                    'date': '2019-01-01',
                }
            )
            self.assertEqual(200, response.status_code, response.content)
