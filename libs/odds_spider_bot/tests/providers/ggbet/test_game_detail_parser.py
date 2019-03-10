from datetime import datetime
from unittest import TestCase
from unittest.mock import ANY
import os

from odds_spider_bot.providers.ggbet.game_detail_parser import \
    GameDetailParser


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class TestGameDetailParser(TestCase):
    def setUp(self) -> None:
        self.maxDiff = None

    def test_parse(self) -> None:
        html_path = os.path.join(BASE_DIR, 'data/ggbet-detail-1.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = GameDetailParser(html)
        result = [i for i in parser.parse()]
        expected = [{
            'date': ANY,
            'game': 'League of Legends',
            'markets': [
                {
                    'name': 'Winner',
                    'odds': [
                        {'Jin Air Green Wings': '4.31'},
                        {'Afreeca Freecs': '1.19'}
                    ]
                },
                {
                    'name': 'Total maps',
                    'odds': [
                        {'over': '2.37', 'total': '2.5', 'under': '1.53'}
                    ]
                },
                {
                    'name': 'Map handicap',
                    'odds': [
                        {'-1.5': '8.9', '1.5': '1.04'},
                        {'-1.5': '1.71', '1.5': '2.04'}
                    ]
                },
                {
                    'name': 'Odd/Even maps',
                    'odds': [
                        {'odd': '2.37'},
                        {'even': '1.53'}
                    ]
                },
                {
                    'name': '1 map - winner',
                    'odds': [
                        {'Jin Air Green Wings': '3.35'},
                        {'Afreeca Freecs': '1.29'}
                    ]
                },
                {
                    'name': '1 map - total kills',
                    'odds': [
                        {'over': '2.36', 'total': '20.5', 'under': '1.54'},
                        {'over': '3.48', 'total': '23.5', 'under': '1.27'},
                        {'over': '5.02', 'total': '26.5', 'under': '1.14'},
                        {'over': '1.65', 'total': '17.5', 'under': '2.14'}
                    ]
                },
                {
                    'name': 'Map 1 Total Kills Odd/Even',
                    'odds': [
                        {'odd': '1.86'},
                        {'even': '1.86'}
                    ]
                },
                {
                    'name': '1 map duration',
                    'odds': [
                        {
                            'over minutes': '1.95',
                            'total': '33.5',
                            'under minutes': '1.78'
                        },
                        {
                            'over minutes': '1.44',
                            'total': '30.5',
                            'under minutes': '2.63'
                        },
                        {
                            'over minutes': '2.83',
                            'total': '36.5',
                            'under minutes': '1.39'
                        },
                        {
                            'over minutes': '4.81',
                            'total': '40.5',
                            'under minutes': '1.16'
                        }
                    ]
                },
                {
                    'name': '1 map - race to kills',
                    'odds': [
                        {
                            'Afreeca Freecs': '1.59',
                            'Jin Air Green Wings': '2.25',
                            'value': '5'
                        },
                        {
                            'Afreeca Freecs': '1.45',
                            'Jin Air Green Wings': '2.61',
                            'value': '10'
                        }
                    ]
                },
                {
                    'name': 'Map 1 Team to Draw First Blood',
                    'odds': [
                        {'Jin Air Green Wings': '1.99'},
                        {'Afreeca Freecs': '1.75'}
                    ]
                },
                {
                    'name': '1 map - baron',
                    'odds': [
                        {
                            'Afreeca Freecs': '1.45',
                            'Jin Air Green Wings': '2.6',
                            'value': '1'
                        }
                    ]
                },
                {
                    'name': 'First Turret (Map 1)',
                    'odds': [
                        {'Jin Air Green Wings': '2.28'},
                        {'Afreeca Freecs': '1.58'}
                    ]
                },
                {
                    'name': '2 map - winner',
                    'odds': [
                        {'Jin Air Green Wings': '3.35'},
                        {'Afreeca Freecs': '1.29'}
                    ]
                },
                {
                    'name': '2 map - total kills',
                    'odds': [
                        {'over': '1.65', 'total': '17.5', 'under': '2.14'},
                        {'over': '2.36', 'total': '20.5', 'under': '1.54'},
                        {'over': '3.48', 'total': '23.5', 'under': '1.27'},
                        {'over': '5.02', 'total': '26.5', 'under': '1.14'}
                    ]
                },
                {
                    'name': 'Map 2 Total Kills Odd/Even',
                    'odds': [
                        {'odd': '1.86'},
                        {'even': '1.86'}
                    ]
                },
                {
                    'name': '2 map duration',
                    'odds': [
                        {
                            'over minutes': '4.81',
                            'total': '40.5',
                            'under minutes': '1.16'
                        },
                        {
                            'over minutes': '1.44',
                            'total': '30.5',
                            'under minutes': '2.63'
                        },
                        {
                            'over minutes': '2.83',
                            'total': '36.5',
                            'under minutes': '1.39'
                        },
                        {
                            'over minutes': '1.95',
                            'total': '33.5',
                            'under minutes': '1.78'
                        }
                    ]
                },
                {
                    'name': '2 map - race to kills',
                    'odds': [
                        {
                            'Afreeca Freecs': '1.45',
                            'Jin Air Green Wings': '2.61',
                            'value': '10'
                        },
                        {
                            'Afreeca Freecs': '1.59',
                            'Jin Air Green Wings': '2.25',
                            'value': '5'
                        }
                    ]
                },
                {
                    'name': 'Map 2 Team to Draw First Blood',
                    'odds': [
                        {'Jin Air Green Wings': '1.99'},
                        {'Afreeca Freecs': '1.75'}
                    ]
                },
                {
                    'name': '2 map - baron',
                    'odds': [
                        {
                            'Afreeca Freecs': '1.45',
                            'Jin Air Green Wings': '2.6',
                            'value': '1'
                        }
                    ]
                },
                {
                    'name': 'First Turret (Map 2)',
                    'odds': [
                        {'Jin Air Green Wings': '2.28'},
                        {'Afreeca Freecs': '1.58'}
                    ]
                }
            ],
            'participants': ['Jin Air Green Wings', 'Afreeca Freecs']
        }]
        self.assertEqual(expected, result)
