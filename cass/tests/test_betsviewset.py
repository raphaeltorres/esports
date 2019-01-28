from uuid import UUID
import datetime

from django.test import TestCase
from rest_framework.test import APIClient

from cass.models import BetPlacement
from esports.tests.utils import (
    create_superuser_session_client,
    create_user,
)


class BetsViewSetTest(TestCase):
    BASE_API_URL = '/api/bets/'

    def test_retrieve(self) -> None:
        bet = self._create_bet()
        url = '{}{}'.format(self.BASE_API_URL, bet.id)

        client = create_superuser_session_client()
        response = client.get(url)
        self.assertEqual(200, response.status_code, response.content)
        self.assertEqual(bet.id, response.json()['id'])

    def test_retrieve_user_bets_only(self) -> None:
        user1 = create_user('test1', 'test1')
        user2 = create_user('test2', 'test2')

        client = APIClient()
        client.login(username='test2', password='test2')

        bet = self._create_bet(partner_account=user1.id)
        self._create_bet(partner_account=user2.id)
        url = '{}{}'.format(self.BASE_API_URL, bet.id)

        response = client.get(url)
        self.assertEqual(404, response.status_code, response.content)

    def test_list_superuser(self) -> None:
        client = APIClient()

        self._create_bet()
        self._create_bet()
        url = self.BASE_API_URL

        client = create_superuser_session_client()
        response = client.get(url)
        self.assertEqual(200, response.status_code, response.content)
        self.assertEqual(BetPlacement.objects.count(), len(response.json()))

    def test_list_user_bets_only(self) -> None:
        user1 = create_user('test1', 'test1')

        client = APIClient()
        client.login(username='test1', password='test1')

        self._create_bet(partner_account=user1.id)
        url = self.BASE_API_URL

        response = client.get(url)
        self.assertEqual(200, response.status_code, response.content)
        self.assertEqual(1, len(response.json()))

    @staticmethod
    def _create_bet(
            partner_account: int = 1
    ) -> BetPlacement:
        bet = {
            'bet_selection_type': 'home',
            'ip_address': '223.167.152.124',
            'country': 'CN',
            'bet_amount': 20.0,
            'odds': -0.9399999976158142,
            'other_odds': 2.059999942779541,
            'exchange_rate': 1.0,
            'odds_style': 'euro',
            'event_name': 'PRIDE vs Kinguin',
            'competition_name': 'Polska Liga',
            'game_type_name': 'CS:GO',
            'partner_name': 'e8007.com',
            'game_market_name': 'MAP 1 1ST PISTOL ROUND WINNER',
            'competition_short_name': '波尔斯卡 LIGA',
            'event_datetime': datetime.datetime(2018, 11, 12, 17, 0),
            'ticket_type': 'live',
            'partner_code': 'E8007',
            'member_code': 'LHSGS686',
            'member_remarks': None,
            'account_category_name': 'New Member',
            'account_category_color_code': 'lightgreen',
            'result': None,
            'currency': 'RMB',
            'winnings': 41.20000076293945,
            'partner_account': partner_account,
            'odds_id': 78722,
            'partner_id': 1,
            'game_type_id': 1,
            'event_id': 4300,
            'combo_bet_id': None,
            'member_status': 'true',
            'handicap': None,
            'status': 'cancelled',
            'virtual': None,
            'combo_status': None,
            'combo_bet_status': None,
            'cancel_date': datetime.datetime(2018, 11, 12, 20, 9, 58, 471000),
            'cancel_reason': None,
            'settlement_date_created': datetime.datetime(
                2018, 11, 12, 20, 9, 58, 471000
            ),
            'date_created': datetime.datetime(2018, 11, 12, 16, 5, 23, 20000),
            'created_at': UUID('2b6d1412-e69d-11e8-a3d2-03f028acfd00')
        }
        bet_instance = BetPlacement()
        for key, val in bet.items():
            setattr(bet_instance, key, val)
        bet_instance.save()
        return bet_instance
