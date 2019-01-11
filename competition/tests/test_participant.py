from django.test import TestCase
from rest_framework.test import APIClient

from competition.models import Participant
from competition.tests.utils import create_superuser_session_client


class ParticipantTest(TestCase):
    API_ENDPOINT = '/api/participant'
    fixtures = [
        'outcome_type', 'selection_type', 'bettype',
        'betoutcome', 'betselection', 'game_type'
    ]

    def test_basic_create_participant(self) -> None:
        client = create_superuser_session_client()
        data = {
            'game_type': 1,
            'name': 'test-participant',
            'short_name': 'test',
            'participant_type': 'Team',
            'participant_logo': None,
            'status': True
        }
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)

        participant = Participant.objects.get(id=response.json()['id'])
        self.assertEqual(data['game_type'], participant.game_type_id)
        self.assertEqual(data['name'], participant.name)
        self.assertEqual(data['short_name'], participant.short_name)
        self.assertEqual(
            data['participant_type'],
            participant.participant_type
        )
        self.assertEqual(data['status'], participant.status)
        self.assertEqual(None, participant.source)
        self.assertEqual(None, participant.source_id)

    def test_create_participant_data_source(self) -> None:
        client = create_superuser_session_client()
        data = {
            'game_type': 1,
            'name': 'test-participant',
            'short_name': 'test',
            'participant_type': 'Team',
            'participant_logo': None,
            'status': True,
            'source': 'abios',
            'source_id': '1'
        }
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)

        participant = Participant.objects.get(id=response.json()['id'])
        self.assertEqual(data['game_type'], participant.game_type_id)
        self.assertEqual(data['name'], participant.name)
        self.assertEqual(data['short_name'], participant.short_name)
        self.assertEqual(
            data['participant_type'],
            participant.participant_type
        )
        self.assertEqual(data['status'], participant.status)
        self.assertEqual(data['source'], participant.source)
        self.assertEqual(data['source_id'], participant.source_id)

    def test_create_participant_data_source_allow_null_dup(self) -> None:
        client = create_superuser_session_client()
        data = {
            'game_type': 1,
            'name': 'test-participant',
            'short_name': 'test',
            'participant_type': 'Team',
            'participant_logo': None,
            'status': True,
        }
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)

        data['name'] = 'test-participant-2'
        data['short_name'] = 'test-2'
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)

    def test_create_participant_data_source_no_nonnull_dup(self) -> None:
        client = create_superuser_session_client()
        data = {
            'game_type': 1,
            'name': 'test-participant',
            'short_name': 'test',
            'participant_type': 'Team',
            'participant_logo': None,
            'status': True,
            'source': 'abios',
            'source_id': '1'
        }
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(201, response.status_code, response.content)
        data['name'] = 'test-participant-2'
        data['short_name'] = 'test-2'
        response = client.post(self.API_ENDPOINT, data=data, format='json')
        self.assertEqual(400, response.status_code, response.content)

    def test_list_event_data_source(self) -> None:
        client = create_superuser_session_client()
        Participant.objects.create(**{
            'game_type_id': 1,
            'name': 'test-participant',
            'short_name': 'test',
            'participant_type': 'Team',
            'participant_logo': None,
            'status': True,
            'source': 'abios',
            'source_id': '2'
        })
        Participant.objects.create(**{
            'game_type_id': 1,
            'name': 'test-participant',
            'short_name': 'test',
            'participant_type': 'Team',
            'participant_logo': None,
            'status': True,
        })
        params = {'source': 'abios', 'source_id': '2'}
        response = client.get(self.API_ENDPOINT, params)
        self.assertEqual(200, response.status_code, response.content)
        self.assertEqual(1, len(response.json()))
