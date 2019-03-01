from datetime import datetime
from unittest import TestCase
from unittest.mock import ANY
import os

from odds_spider_bot.providers.bet365.main_market_parser import \
    MainMarketParser


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class TestParseMainMarket(TestCase):
    def setUp(self) -> None:
        self.maxDiff = None

    def test_parse(self) -> None:
        html_path = os.path.join(BASE_DIR, 'data/main-market-1.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = MainMarketParser(html)
        result = [i for i in parser.parse()]
        expected = [
            {
                'date': ANY,
                'game': 'CS:GO',
                'participants': ['NoChance', 'tomorrow will be better'],
                'markets': [
                    {
                        'name': 'Match Winner 2-Way',
                        'odds': [
                            {'NoChance': '1.040'},
                            {'tomorrow will be better': '9.00'}
                        ]
                    },
                    {
                        'name': 'Map 1 Winner 2-Way',
                        'odds': [
                            {'NoChance': '1.12'},
                            {'tomorrow will be better': '5.50'}
                        ]
                    },
                    {
                        'name': 'Map 2 Winner 2-Way',
                        'odds': [
                            {'NoChance': '1.12'},
                            {'tomorrow will be better': '5.50'}
                        ]
                    }
                ]
            }
        ]
        self.assertEqual(expected, result)
