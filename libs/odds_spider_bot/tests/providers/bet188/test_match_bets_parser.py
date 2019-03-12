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
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['Hanwha Life Esports', 'Kingzone DragonX'],
                'markets': [
                    {
                        'name': 'HANDICAP 1',
                        'odds': [
                            {'Hanwha Life Esports': '+1.5 1.39'},
                            {'Kingzone DragonX': '-1.5 2.69'}
                        ]
                    },
                    {
                        'name': 'HANDICAP 2',
                        'odds': [
                            {'Hanwha Life Esports': '-1.5 3.63'},
                            {'Kingzone DragonX': '+1.5 1.18'}
                        ]
                    },
                    {
                        'name': 'Over/Under',
                        'odds': [
                            {'Hanwha Life Esports': '2.5 1.92'},
                            {'Kingzone DragonX': '2.5 1.88'}
                        ]
                    },
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Hanwha Life Esports': '2.30'},
                            {'Kingzone DragonX': '1.62'}
                        ]
                    },
                    {
                        'name': 'Game 1 - Winner',
                        'odds': [
                            {'Hanwha Life Esports': '2.15'},
                            {'Kingzone DragonX': '1.70'}
                        ]
                    },
                    {
                        'name': 'Game 2 - Winner',
                        'odds': [
                            {'Hanwha Life Esports': '2.15'},
                            {'Kingzone DragonX': '1.70'}
                        ]
                    },
                    {
                        'name': 'Game 1 - 1st Blood',
                        'odds': [
                            {'Hanwha Life Esports': '1.90'},
                            {'Kingzone DragonX': '1.90'}
                        ]
                    },
                    {
                        'name': 'Game 1 - First to Reach 5 Kills',
                        'odds': [
                            {'Hanwha Life Esports': '1.94'},
                            {'Kingzone DragonX': '1.82'}
                        ]
                    },
                    {
                        'name': 'Game 1 - Duration',
                        'odds': [
                            {'35:00 Minutes or Less': '1.95'},
                            {'35:01 Minutes or More': '1.75'}
                        ]
                    },
                    {
                        'name': 'Game 2 - 1st Blood',
                        'odds': [
                            {'Hanwha Life Esports': '1.90'},
                            {'Kingzone DragonX': '1.90'}
                        ]
                    },
                    {
                        'name': 'Game 2 - First to Reach 5 Kills',
                        'odds': [
                            {'Hanwha Life Esports': '1.94'},
                            {'Kingzone DragonX': '1.82'}
                        ]
                    },
                    {
                        'name': 'Game 2 - Duration',
                        'odds': [
                            {'35:00 Minutes or Less': '1.95'},
                            {'35:01 Minutes or More': '1.75'}
                        ]
                    }
                ]
            }
        ]
        self.assertEqual(expected, result)
