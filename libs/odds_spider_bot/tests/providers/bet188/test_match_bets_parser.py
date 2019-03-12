from datetime import datetime
from unittest import TestCase
from unittest.mock import ANY
import os

from odds_spider_bot.providers.bet188.match_bets_parser import \
    MatchBetsParser


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class TestMatchBetsParser(TestCase):
    def setUp(self) -> None:
        self.maxDiff = None

    def test_parse(self) -> None:
        html_path = os.path.join(BASE_DIR, 'data/188bet-match-bets-1.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = MatchBetsParser(html)
        result = [i for i in parser.parse()]
        expected = [{
            'date': ANY,
            'game': 'COUNTER-STRIKE: GO',
            'markets': [
                {
                    'name': 'HANDICAP',
                    'odds': [
                        {'Epsilon': '1.84', 'value': '-3.5'},
                        {'Spirit': '1.92', 'value': '+3.5'}
                    ]
                },
                {
                    'name': 'OVER/UNDER',
                    'odds': [
                        {'Over': '1.94', 'value': '26.5'},
                        {'Under': '1.82', 'value': '26.5'}
                    ]
                },
                {
                    'name': 'WINNER',
                    'odds': [
                        {'Epsilon': '1.44'},
                        {'Spirit': '2.70'}
                    ]
                }
            ],
            'participants': ['EPSILON ESPORTS', 'TEAM SPIRIT']
        }]
        self.assertEqual(expected, result)
