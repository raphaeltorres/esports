from django.test import TestCase
from rest_framework.test import APIClient

from competition.models import Competition, Event, Participant
from esports.tests.utils import create_superuser_session_client
from game.models import GameProfile


class EventTest(TestCase):
    API_ENDPOINT = '/api/event'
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

    def test_basic_create_event(self) -> None:
        client = create_superuser_session_client()
        data = {
            'name': 'test-event',
            'competition': self.competition.id,
            'home_participant': self.participant_home.id,
            'away_participant': self.participant_away.id,
            'description': 'test description',
            'ground_type': 'Home',
            'status': True,
            'event_date': '2019-01-01 23:05:00',
            'event_closed_date': '2019-01-07 23:05:00',
        }
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)

        event = Event.objects.get(id=response.json()['id'])
        self.assertEqual(data['name'], event.name)
        self.assertEqual(data['competition'], event.competition.id)
        self.assertEqual(data['home_participant'], event.home_participant.id)
        self.assertEqual(data['away_participant'], event.away_participant.id)
        self.assertEqual(data['description'], event.description)
        self.assertEqual(data['ground_type'], event.ground_type)
        self.assertEqual(None, event.source)
        self.assertEqual(None, event.source_id)

    def test_create_event_data_source(self) -> None:
        client = create_superuser_session_client()
        data = {
            'name': 'test-event',
            'competition': self.competition.id,
            'home_participant': self.participant_home.id,
            'away_participant': self.participant_away.id,
            'description': 'test description',
            'ground_type': 'Home',
            'status': True,
            'event_date': '2019-01-01 23:05:00',
            'event_closed_date': '2019-01-07 23:05:00',
            'source': 'abios',
            'source_id': '1'
        }
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)

        event = Event.objects.get(id=response.json()['id'])
        self.assertEqual(data['name'], event.name)
        self.assertEqual(data['competition'], event.competition.id)
        self.assertEqual(data['home_participant'], event.home_participant.id)
        self.assertEqual(data['away_participant'], event.away_participant.id)
        self.assertEqual(data['description'], event.description)
        self.assertEqual(data['ground_type'], event.ground_type)
        self.assertEqual(data['source'], event.source)
        self.assertEqual(data['source_id'], event.source_id)

    def test_create_event_data_source_allow_null_dup(self) -> None:
        client = create_superuser_session_client()
        data = {
            'name': 'test-event',
            'competition': self.competition.id,
            'home_participant': self.participant_home.id,
            'away_participant': self.participant_away.id,
            'description': 'test description',
            'ground_type': 'Home',
            'status': True,
            'event_date': '2019-01-01 23:05:00',
            'event_closed_date': '2019-01-07 23:05:00',
        }
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)

    def test_create_event_data_source_no_nonnull_dup(self) -> None:
        client = create_superuser_session_client()
        data = {
            'name': 'test-event',
            'competition': self.competition.id,
            'home_participant': self.participant_home.id,
            'away_participant': self.participant_away.id,
            'description': 'test description',
            'ground_type': 'Home',
            'status': True,
            'event_date': '2019-01-01 23:05:00',
            'event_closed_date': '2019-01-07 23:05:00',
            'source': 'abios',
            'source_id': '1'
        }
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)
        data['name'] = 'test-event-2'
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(400, response.status_code, response.content)

    def test_list_event_data_source(self) -> None:
        client = create_superuser_session_client()
        Event.objects.create(**{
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
            'source_id': '2'
        })
        Event.objects.create(**{
            'name': 'test-event_2',
            'competition_id': self.competition.id,
            'home_participant_id': self.participant_home.id,
            'away_participant_id': self.participant_away.id,
            'description': 'test description',
            'ground_type': 'Home',
            'status': True,
            'event_date': '2019-01-01 23:05:00',
            'event_closed_date': '2019-01-07 23:05:00',
        })
        params = {'source': 'abios', 'source_id': '2'}
        response = client.get(self.API_ENDPOINT, params)
        self.assertEqual(200, response.status_code, response.content)
        self.assertEqual(1, len(response.json()))

    def test_update_event_data_without_source(self) -> None:
        client = create_superuser_session_client()
        event = Event.objects.create(**{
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
            'source_id': '2'
        })
        data = {
            'id': event.id,
            'name': 'new name',
            'source': '',
            'source_id': '',
        }
        url = '{}/{}'.format(self.API_ENDPOINT, event.id)
        response = client.patch(url, data=data)
        self.assertEqual(400, response.status_code, response.content)

    def test_event_response_with_source(self) -> None:
        client = create_superuser_session_client()
        event = Event.objects.create(**{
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
            'source_id': '2'
        })
        url = '{}/{}'.format(self.API_ENDPOINT, event.id)
        response = client.get(url)
        self.assertEqual(200, response.status_code, response.content)
        json_data = response.json()
        assert 'source' in json_data
        assert 'source_id' in json_data
        self.assertEqual('abios', json_data['source'])
        self.assertEqual('2', json_data['source_id'])
