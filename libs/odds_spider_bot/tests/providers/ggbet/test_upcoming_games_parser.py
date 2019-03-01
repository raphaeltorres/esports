from datetime import datetime
from unittest import TestCase
from unittest.mock import ANY
import os

from odds_spider_bot.providers.ggbet.upcoming_games_parser import \
    UpcomingGamesParser


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class TestUpcomingGamesParser(TestCase):
    def setUp(self) -> None:
        self.maxDiff = None

    def test_parse(self) -> None:
        html_path = os.path.join(BASE_DIR, 'data/ggbet-1.html')
        html = ''
        with open(html_path, 'r') as html_file:
            html = html_file.read()

        parser = UpcomingGamesParser(html)
        result = [i for i in parser.parse()]
        expected = [
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'ASURA': '5.06'},
                            {'ES Sharks': '1.14'}
                        ]
                    }
                ],
                'participants': ['ASURA', 'ES Sharks']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Chiefs eSports Club': '1.3'},
                            {'Gravitas': '3.15'}
                        ]
                    }
                ],
                'participants': ['Chiefs eSports Club', 'Gravitas']},
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Hanwha Life Esports': '2'},
                            {'DAMWON Gaming': '1.75'}
                        ]
                    }
                ],
                'participants': ['Hanwha Life Esports', 'DAMWON Gaming']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Avant Gaming': '1.25'}, {'Legacy': '3.55'}
                        ]
                    }
                ],
                'participants': ['Avant Gaming', 'Legacy']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Invictus Gaming': '1.1'},
                            {'SinoDragon Gaming': '5.99'}
                        ]
                    }
                ],
                'participants': ['Invictus Gaming', 'SinoDragon Gaming']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'EVOS Esports': '1.44'},
                            {'Sky Gaming': '2.58'}
                        ]
                    }
                ],
                'participants': ['EVOS Esports', 'Sky Gaming']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Alpha Esports': '5.31'},
                            {'Flash Wolves': '1.12'}
                        ]
                    }
                ],
                'participants': ['Alpha Esports', 'Flash Wolves']
            },
            {
                'date': ANY,
                'game': 'dota 2',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Newbee': '1.9'},
                            {'EHOME': '1.89'}
                        ]
                    }
                ],
                'participants': ['Newbee', 'EHOME']},
            {
                'date': ANY,
                'game': 'counter strike',
                'markets': [
                    {
                        'name': '1st map - winner (incl. overtime)',
                        'odds': [
                            {'EHOME': '2.19'},
                            {'5POWER': '1.6'}
                        ]
                    }
                ],
                'participants': ['EHOME', '5POWER']
            },
            {
                'date': ANY,
                'game': 'counter strike',
                'markets': [
                    {
                        'name': '1st map - winner (incl. overtime)',
                        'odds': [
                            {'BTRG.IMBA': '2.8'},
                            {'ViCi': '1.38'}
                        ]
                    }
                ],
                'participants': ['BTRG.IMBA', 'ViCi']},
            {
                'date': ANY,
                'game': 'dota 2',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Invictus Gaming': '3.18'},
                            {'Virtus.Pro': '1.35'}
                        ]
                    }
                ],
                'participants': ['Invictus Gaming', 'Virtus.Pro']
            },
            {
                'date': ANY,
                'game': 'dota 2',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'OG': '1.38'}, {'Team Aster': '3.03'}]
                        }
                    ],
                'participants': ['OG', 'Team Aster']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'KT Rolster': '6.1'},
                            {'Griffin': '1.1'}
                        ]
                    }
                ],
                'participants': ['KT Rolster', 'Griffin']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Suning Gaming': '1.58'},
                            {'EDward Gaming': '2.26'}
                        ]
                    }
                ],
                'participants': ['Suning Gaming', 'EDward Gaming']},
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'GAM Esports': '1.22'},
                            {'Cherry Gaming': '3.82'}
                        ]
                    }
                ],
                'participants': ['GAM Esports', 'Cherry Gaming']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'G-Rex': '3.03'},
                            {'Hong Kong Attitude': '1.33'}
                        ]
                    }
                ],
                'participants': ['G-Rex', 'Hong Kong Attitude']
            },
            {
                'date': ANY,
                'game': 'counter strike',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Renegades': '1.82'},
                            {'Vitality': '1.98'}
                        ]
                    }
                ],
                'participants': ['Renegades', 'Vitality']},
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Fenerbahce Academy': '1.58'},
                            {'SuperMassive Academy': '2.23'}
                        ]
                    }
                ],
                'participants': ['Fenerbahce Academy', 'SuperMassive Academy']
            },
            {
                'date': ANY,
                'game': 'dota 2',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Chaos Esports Club': '1.91'},
                            {'Mineski': '1.88'}
                        ]
                    }
                ],
                'participants': ['Chaos Esports Club', 'Mineski']
            },
            {
                'date': ANY,
                'game': 'hearthstone',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'ThijsNL': '1.72'},
                            {'Pavel': '2'}
                        ]
                    }
                ],
                'participants': ['ThijsNL', 'Pavel']},
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'AURORA Academy': '3.73'},
                            {'Royal Youth Academy': '1.23'}
                        ]
                    }
                ],
                'participants': ['AURORA Academy', 'Royal Youth Academy']
            },
            {
                'date': ANY,
                'game': 'counter strike',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Natus Vincere': '1.45'},
                            {'AVANGAR': '2.72'}
                        ]
                    }
                ],
                'participants': ['Natus Vincere', 'AVANGAR']
            },
            {
                'date': ANY,
                'game': 'hearthstone',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Pavel': '1.72'},
                            {'Firebat': '2'}
                        ]
                    }
                ],
                'participants': ['Pavel', 'Firebat']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Bursaspor Academy': '3.09'},
                            {'HWA Academy': '1.32'}
                        ]
                    }
                ],
                'participants': ['Bursaspor Academy', 'HWA Academy']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Beşiktaş Academy': '1.3'},
                            {'Galatasaray Academy': '3.2'}
                        ]
                    }
                ],
                'participants': ['Beşiktaş Academy', 'Galatasaray Academy']
            },
            {
                'date': ANY,
                'game': 'hearthstone',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'ThijsNL': '1.6'},
                            {'Firebat': '2.19'}
                        ]
                    }
                ],
                'participants': ['ThijsNL', 'Firebat']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'G2 Esports': '1.42'},
                            {'Schalke 04': '2.71'}
                        ]
                    }
                ],
                'participants': ['G2 Esports', 'Schalke 04']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Galakticos Academy': '3.2'},
                            {'Dark Passage Academy': '1.3'}
                        ]
                    }
                ],
                'participants': ['Galakticos Academy', 'Dark Passage Academy']
            },
            {
                'date': ANY,
                'game': 'rainbow six',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'WiLD MultiGaming': '1.28'},
                            {'Nice Gaming': '3.33'}
                        ]
                    }
                ],
                'participants': ['WiLD MultiGaming', 'Nice Gaming']
            },
            {
                'date': ANY,
                'game': 'hearthstone',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'hoej': '1.42'},
                            {'Naiman': '2.65'}
                        ]
                    }
                ],
                'participants': ['hoej', 'Naiman']},
            {
                'date': ANY,
                'game': 'counter strike',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Windigo': '1.35'},
                            {'Unicorns Of Love': '3'}
                        ]
                    }
                ],
                'participants': ['Windigo', 'Unicorns Of Love']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'exceL Esports': '1.8'},
                            {'Rogue': '1.93'}
                        ]
                    }
                ],
                'participants': ['exceL Esports', 'Rogue']
            },
            {
                'date': ANY,
                'game': 'counter strike',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'KoN Sweden': '1.5'},
                            {'KoN Denmark': '2.46'}
                        ]
                    }
                ],
                'participants': ['KoN Sweden', 'KoN Denmark']
            },
            {
                'date': ANY,
                'game': 'starcraft',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Uzikoti': '1.38'},
                            {'hinO': '2.8'}
                        ]
                    }
                ],
                'participants': ['Uzikoti', 'hinO']
            },
            {
                'date': ANY,
                'game': 'league of legends',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Splyce': '2.35'},
                            {'Team Vitality': '1.54'}
                        ]
                    }
                ],
                'participants': ['Splyce', 'Team Vitality']
            },
            {
                'date': ANY,
                'game': 'hearthstone',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Neirea': '1.57'},
                            {'Naiman': '2.25'}
                        ]
                    }
                ],
                'participants': ['Neirea', 'Naiman']
            },
            {
                'date': ANY,
                'game': 'counter strike',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'MiBR': '1.77'},
                            {'NiP': '2.04'}
                        ]
                    }
                ],
                'participants': ['MiBR', 'NiP']
            },
            {
                'date': ANY,
                'game': 'counter strike',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'Volgare': '4.39'},
                            {'Unicorns Of Love': '1.18'}
                        ]
                    }
                ],
                'participants': ['Volgare', 'Unicorns Of Love']
            },
            {
                'date': ANY,
                'game': 'rainbow six',
                'markets': [
                    {
                        'name': 'Winner',
                        'odds': [
                            {'RIFT Esports': '1.3'},
                            {'Spirit Esports': '3.15'}
                        ]
                    }
                ],
                'participants': ['RIFT Esports', 'Spirit Esports']
            }
        ]
        self.assertEqual(expected, result)
