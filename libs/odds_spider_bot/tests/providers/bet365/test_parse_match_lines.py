from datetime import datetime
from unittest import TestCase
from unittest.mock import ANY
import os

from odds_spider_bot.providers.bet365.match_lines_parser import \
    MatchLineParser


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class TestParseMatchLines(TestCase):
    def setUp(self) -> None:
        self.maxDiff = None

    def test_match_lines(self) -> None:
        html_path = os.path.join(BASE_DIR, 'data/match-lines-1.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = MatchLineParser(html)
        result = [i for i in parser.parse()]


        expected = [
            {
                'date': ANY,
                'game': 'AOV',
                'participants': ['GGWP.ID', 'Dunia Games'],
                'markets': [
                    {
                        'name': 'Match Winner',
                        'odds': [{'GGWP.ID': '1.10'}, {'Dunia Games': '6.50'}]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'AOV',
                'participants': ['Saudara e-Sports', 'Rex Regum Qeon'],
                'markets': [
                    {
                        'name': 'Match Winner',
                        'odds': [
                            {'Saudara e-Sports': '1.28'},
                            {'Rex Regum Qeon': '3.50'}
                        ]
                    }
                ]
            }
        ]
        assert len(result) == 2
        self.assertEqual(expected, result)

        html_path = os.path.join(BASE_DIR, 'data/match-lines-2.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = MatchLineParser(html)
        result = [i for i in parser.parse()]
        expected = [
            {
                'date': ANY,
                'game': 'LOL',
                'participants': ['VSG', 'Brion Blade'],
                'markets': [
                    {
                        'name': 'Match Winner',
                        'odds': [{'VSG': '1.12'}, {'Brion Blade': '5.50'}]
                    },
                    {
                        'name': 'Handicap',
                        'odds': [
                            {'VSG': '-1.5 1.53'},
                            {'Brion Blade': '+1.5 2.37'}
                        ]
                    },
                    {
                        'name': 'Total Maps',
                        'odds': [
                            {'VSG': 'O 2.5 2.75'},
                            {'Brion Blade': 'U 2.5 1.40'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'LOL',
                'participants': ['MVP', 'Asura'],
                'markets': [
                    {
                        'name': 'Match Winner',
                        'odds': [{'MVP': '1.44'}, {'Asura': '2.62'}]
                    },
                    {
                        'name': 'Handicap',
                        'odds': [{'MVP': '-1.5 2.50'}, {'Asura': '+1.5 1.50'}]
                    },
                    {
                        'name': 'Total Maps',
                        'odds': [
                            {'MVP': 'O 2.5 2.10'}, {'Asura': 'U 2.5 1.66'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'LOL',
                'participants': ['ES Sharks', 'Winners'],
                'markets': [
                    {
                        'name': 'Match Winner',
                        'odds': [{'ES Sharks': '1.30'}, {'Winners': '3.40'}]
                    },
                    {
                        'name': 'Handicap',
                        'odds': [
                            {'ES Sharks': '-1.5 2.00'},
                            {'Winners': '+1.5 1.72'}
                        ]
                    },
                    {
                        'name': 'Total Maps',
                        'odds': [
                            {'ES Sharks': 'O 2.5 2.20'},
                            {'Winners': 'U 2.5 1.61'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'LOL',
                'participants': ['BBQ Olivers', 'APK Prince'],
                'markets': [
                    {
                        'name': 'Match Winner',
                        'odds': [
                            {'BBQ Olivers': '2.00'},
                            {'APK Prince': '1.72'}
                        ]
                    },
                    {
                        'name': 'Handicap',
                        'odds': [
                            {'BBQ Olivers': '+1.5 1.33'},
                            {'APK Prince': '-1.5 3.25'}
                        ]
                    },
                    {
                        'name': 'Total Maps',
                        'odds': [
                            {'BBQ Olivers': 'O 2.5 2.00'},
                            {'APK Prince': 'U 2.5 1.72'}
                        ]
                    }
                ]
            }
        ]
        assert len(result) == 4
        self.assertEqual(expected, result)
