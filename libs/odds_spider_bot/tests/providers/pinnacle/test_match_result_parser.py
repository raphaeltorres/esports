from datetime import datetime
from unittest import TestCase
from unittest.mock import ANY
import os

from odds_spider_bot.providers.pinnacle.match_result_parser import \
    MatchResultParser


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class TestMatchResultParser(TestCase):
    def setUp(self) -> None:
        self.maxDiff = None

    def test_parse(self) -> None:
        html_path = os.path.join(BASE_DIR, 'data/pinnacle-match-result-1.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = MatchResultParser(html)
        result = [i for i in parser.parse()]
        expected = [
            {
                'date': ANY,
                'game': 'CS:GO',
                'participants': ['Tricked', 'pro100'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'Tricked': '1.769'},
                            {'pro100': '2.070'},
                        ]
                    },
                    {
                        'name': 'Handicap',
                        'odds': [
                            {'Tricked': '-1.5 3.440'},
                            {'pro100': '+1.5 1.321'},
                        ]
                    }
                ]
            }
        ]
        self.assertEqual(expected, result)

    def test_parse_multi_table_group(self) -> None:
        html_path = os.path.join(BASE_DIR, 'data/pinnacle-match-result-2.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = MatchResultParser(html)
        result = [i for i in parser.parse()]
        expected = [
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['Hanwha Life Esports', 'Gen.G'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'Hanwha Life Esports': '1.847'},
                            {'Gen.G': '1.970'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['SK Telecom T1', 'Kingzone DragonX'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'SK Telecom T1': '1.403'},
                            {'Kingzone DragonX': '2.990'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['SANDBOX Gaming', 'Jin Air Green Wings'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'SANDBOX Gaming': '1.132'},
                            {'Jin Air Green Wings': '6.080'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['DAMWON Gaming', 'Afreeca Freecs'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'DAMWON Gaming': '1.456'},
                            {'Afreeca Freecs': '2.770'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['Hanwha Life Esports', 'Kingzone DragonX'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'Hanwha Life Esports': '2.429'},
                            {'Kingzone DragonX': '1.571'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['Griffin', 'KT Rolster'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'Griffin': '1.116'},
                            {'KT Rolster': '6.590'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['Jin Air Green Wings', 'DAMWON Gaming'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'Jin Air Green Wings': '5.140'},
                            {'DAMWON Gaming': '1.172'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['Gen.G', 'SK Telecom T1'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'Gen.G': '4.400'},
                            {'SK Telecom T1': '1.219'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['Griffin', 'Afreeca Freecs'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'Griffin': '1.102'},
                            {'Afreeca Freecs': '7.120'}
                        ]
                    }
                ]
            },
            {
                'date': ANY,
                'game': 'League of Legends',
                'participants': ['SANDBOX Gaming', 'KT Rolster'],
                'markets': [
                    {
                        'name': 'Money Line',
                        'odds': [
                            {'SANDBOX Gaming': '1.621'},
                            {'KT Rolster': '2.320'}
                        ]
                    }
                ]
            },
        ]
        self.assertEqual(expected, result)

    def test_parse_team_totals(self) -> None:
        html_path = os.path.join(BASE_DIR, 'data/pinnacle-team-totals-1.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = MatchResultParser(html)
        result = [i for i in parser.parse()]
        expected = [
            {
                'date': ANY,
                'game': 'CS:GO',
                'participants': ['Tricked', 'pro100'],
                'markets': [
                    {
                        'name': 'Team Totals - Map 1',
                        'odds': [
                            {
                                'participant': 'Tricked',
                                'type': 'Over 15.5',
                                'value': '1.757'
                            },
                            {
                                'participant': 'Tricked',
                                'type': 'Under 15.5',
                                'value': '2.000'
                            },
                            {
                                'participant': 'pro100',
                                'type': 'Over 15.5',
                                'value': '1.781'
                            },
                            {
                                'participant': 'pro100',
                                'type': 'Under 15.5',
                                'value': '1.970'
                            }
                        ]
                    },
                    {
                        'name': 'Team Totals - Map 2',
                        'odds': [
                            {
                                'participant': 'Tricked',
                                'type': 'Over 15.5',
                                'value': '1.757'
                            },
                            {
                                'participant': 'Tricked',
                                'type': 'Under 15.5',
                                'value': '2.000'
                            },
                            {
                                'participant': 'pro100',
                                'type': 'Over 15.5',
                                'value': '1.781'
                            },
                            {
                                'participant': 'pro100',
                                'type': 'Under 15.5',
                                'value': '1.970'
                            }
                        ]
                    },
                    {
                        'name': 'Team Totals - Map 3',
                        'odds': [
                            {
                                'participant': 'Tricked',
                                'type': 'Over 15.5',
                                'value': '1.757'
                            },
                            {
                                'participant': 'Tricked',
                                'type': 'Under 15.5',
                                'value': '2.000'
                            },
                            {
                                'participant': 'pro100',
                                'type': 'Over 15.5',
                                'value': '1.781'
                            },
                            {
                                'participant': 'pro100',
                                'type': 'Under 15.5',
                                'value': '1.970'
                            }
                        ]
                    }
                ]
            },
        ]
        self.assertEqual(expected, result)

