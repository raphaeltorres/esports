from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework.authentication import SessionAuthentication

from competition.models import Competition, Event, Participant
from game.models import GameProfile
from esports.tests.utils import create_superuser_session_client


class WagerEnquiryTest(TestCase):
    API_ENDPOINT = '/api/wager-enquiry/'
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
        with patch('report.views.WagerEnquiryViewSet') as viewset:
            viewset.permission_classes = []
            viewset.authentication_classes = (SessionAuthentication,)

            client = create_superuser_session_client()
            response = client.get(self.API_ENDPOINT)
            self.assertEqual(200, response.status_code, response.content)

    def test_basic_get_query_param_sucess(self) -> None:
        with patch('report.views.WagerEnquiryViewSet') as viewset:
            viewset.permission_classes = []
            viewset.authentication_classes = (SessionAuthentication,)

            client = create_superuser_session_client()
            response = client.get(
                self.API_ENDPOINT,
                {
                    'from_date': '2019-01-01',
                    'to_date': '2019-01-10',
                    'wager_no': 'fac93f21-5e42-4475-ad1e-9104ba4cfa95'
                }
            )
            self.assertEqual(200, response.status_code, response.content)

    def test_invalid_wager_query_param_fail(self) -> None:
        with patch('report.views.WagerEnquiryViewSet') as viewset:
            viewset.permission_classes = []
            viewset.authentication_classes = (SessionAuthentication,)

            client = create_superuser_session_client()
            response = client.get(
                self.API_ENDPOINT,
                {
                    'wager_no': (
                        '480eb2fe-21aa-4899-9d8f-c538dd356b51fac93f21'
                        '-5e42-4475-ad1 e-9104ba4cfa95'
                    )
                }
            )
            self.assertEqual(400, response.status_code, response.content)

    def test_get_reversted_dates_fail(self) -> None:
        with patch('report.views.WagerEnquiryViewSet') as viewset:
            viewset.permission_classes = []
            viewset.authentication_classes = (SessionAuthentication,)

            client = create_superuser_session_client()
            response = client.get(
                self.API_ENDPOINT,
                {
                    'from_date': '2019-01-10',
                    'to_date': '2019-01-01',
                }
            )
            self.assertEqual(400, response.status_code, response.content)
