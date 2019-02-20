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
        html_path = os.path.join(BASE_DIR, 'data/188bet-match-bets-2.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = MatchBetsParser(html)
        result = [i for i in parser.parse()]
        expected = [
        ]
        self.assertEqual(expected, result)
