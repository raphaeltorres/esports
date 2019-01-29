from django.test import TestCase
from rest_framework.test import APIClient

from competition.models import Competition
from esports.tests.utils import create_superuser_session_client
from game.models import GameProfile


class CompetitionTest(TestCase):
    API_ENDPOINT = '/api/competition'
    fixtures = [
        'outcome_type', 'selection_type', 'bettype',
        'betoutcome', 'betselection', 'game_type'
    ]

    def setUp(self) -> None:
        self.game_profile = GameProfile.objects.create(
            game_type_id=1,
            game_profile_name='test'
        )
        self.game_profile_2 = GameProfile.objects.create(
            game_type_id=2,
            game_profile_name='test'
        )

    def test_basic_create_competition(self) -> None:
        client = create_superuser_session_client()
        data = {
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile.id
        }
        response = client.post(self.API_ENDPOINT, data, format='json')
        self.assertEqual(response.status_code, 201, response.content)

        competition = Competition.objects.get(id=response.json()['id'])
        self.assertEqual(data['name'], competition.name)
        self.assertEqual(data['short_name'], competition.short_name)
        self.assertEqual(data['game_type'], competition.game_type_id)
        self.assertEqual(data['status'], competition.status)
        self.assertEqual(None, competition.source)
        self.assertEqual(None, competition.source_id)

    def test_create_competition_with_same_name_no_source(self) -> None:
        comp = Competition.objects.create(**{
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type_id': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile,
        })
        client = create_superuser_session_client()
        data = {
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile.id,
            'source': 'abios',
            'source_id': '2',
        }
        response = client.post(self.API_ENDPOINT, data, format='json')
        self.assertEqual(response.status_code, 201, response.content)

        comp = Competition.objects.get(id=comp.id)
        self.assertEqual(comp.source, data['source'])
        self.assertEqual(comp.source_id, data['source_id'])

    def test_create_competition_with_same_name_not_game_no_source(self) -> None:
        comp = Competition.objects.create(**{
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type_id': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile,
        })
        client = create_superuser_session_client()
        data = {
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type': 2,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile_2.id,
            'source': 'abios',
            'source_id': '2',
        }
        response = client.post(self.API_ENDPOINT, data, format='json')
        self.assertEqual(response.status_code, 201, response.content)

        new_comp = Competition.objects.get(id=response.json()['id'])
        self.assertNotEqual(comp.id, new_comp.id)
        self.assertNotEqual(comp.source, new_comp.source)
        self.assertNotEqual(comp.source_id, new_comp.source_id)

    def test_create_competition_data_source(self)-> None:
        client = create_superuser_session_client()
        data = {
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile.id,
            'source': 'abios',
            'source_id': '1'
        }
        response = client.post(self.API_ENDPOINT, data, format='json')
        self.assertEqual(response.status_code, 201, response.content)

        competition = Competition.objects.get(id=response.json()['id'])
        self.assertEqual(data['name'], competition.name)
        self.assertEqual(data['short_name'], competition.short_name)
        self.assertEqual(data['game_type'], competition.game_type_id)
        self.assertEqual(data['status'], competition.status)
        self.assertEqual(data['source'], competition.source)
        self.assertEqual(data['source_id'], competition.source_id)

    def test_create_competition_data_source_allow_null_dup(self)-> None:
        client = create_superuser_session_client()
        data = {
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile.id,
        }
        response = client.post(self.API_ENDPOINT, data, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        response = client.post(self.API_ENDPOINT, data, format='json')
        self.assertEqual(response.status_code, 201, response.content)

    def test_create_competition_data_source_no_nonnull_dup(self)-> None:
        client = create_superuser_session_client()
        data = {
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile.id,
            'source': 'abios',
            'source_id': '1'
        }
        response = client.post(self.API_ENDPOINT, data, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        response = client.post(self.API_ENDPOINT, data, format='json')
        self.assertEqual(response.status_code, 400, response.content)

    def test_list_competition_data_source(self) -> None:
        client = create_superuser_session_client()

        Competition.objects.create(**{
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type_id': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile,
            'source': 'abios',
            'source_id': '2'
        })
        Competition.objects.create(**{
            'name': 'test-competition',
            'short_name': 'test',
            'order_number': 1,
            'status': True,
            'game_type_id': 1,
            'combo_bet': True,
            'start_date': '2019-01-01 21:25:00',
            'end_date': '2019-01-07 21:25:00',
            'live_stream': None,
            'game_profile': self.game_profile,
        })

        params = {'source': 'abios', 'source_id': '2'}
        response = client.get(self.API_ENDPOINT, params)
        self.assertEqual(200, response.status_code, response.content)
        self.assertEqual(1, len(response.json()))
