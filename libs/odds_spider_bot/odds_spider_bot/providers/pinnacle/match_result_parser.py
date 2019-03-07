from datetime import datetime, timedelta
from itertools import zip_longest
from typing import Any, Dict, Iterator, List, Optional, Tuple
import logging
import re

from bs4 import BeautifulSoup
from lxml.html.soupparser import fromstring

from odds_spider_bot.utils import iter_grouper


LOGGER = logging.getLogger(__name__)


class MatchResultParser:
    GAME_NAME_REGEX = r'^eSports (?P<game>[\w :]+) - (?P<tournament>.*)$'

    def __init__(self, html_body: str) -> None:
        self.tree = fromstring(html_body)
        self.game_name_re = re.compile(self.GAME_NAME_REGEX)

    def parse(self) -> Iterator[Dict[str, Any]]:
        table_odds_type = self._get_table_odds_type()

        if table_odds_type == 'Match Result' or \
                table_odds_type.startswith('Map'):
            yield from self._get_odds_from_period_table()
        elif table_odds_type == 'Team Totals':
            current_odds = None
            for odds in self._get_odds_from_totals_table():
                if not current_odds:
                    current_odds = odds
                    continue
                if (
                        current_odds['date'] == odds['date']
                        and current_odds['game'] == odds['game']
                        and current_odds['participants'] ==
                        odds['participants']
                ):
                    current_odds['markets'] += odds['markets']
                else:
                    yield current_odds
                    current_odds = odds

            if current_odds:
                yield current_odds
        else:
            LOGGER.error(
                'Got an html with an unsupported table odds type: %s',
                table_odds_type
            )

    def _get_odds_from_totals_table(self) -> Iterator[Dict[str, Any]]:
        for group_table_elem in self._get_group_table_elem():
            date_str = self._get_date(group_table_elem)
            if not date_str:
                LOGGER.warning(
                    'Unable to get date_elem_list from %s[%s]',
                    group_table_elem,
                    [
                        '{}:{}'.format(key, value)
                        for key, value in
                        group_table_elem.items()
                    ]
                )
                continue

            game_name = self._get_game_name(group_table_elem)
            if not game_name:
                LOGGER.warning(
                    'Unable to get tournament_elem_list from %s[%s]',
                    group_table_elem,
                    [
                        '{}:{}'.format(key, value)
                        for key, value in
                        group_table_elem.items()
                    ]
                )
                continue

            market_name = group_table_elem.xpath(
                './div[contains(@class, "toolbar")]'
                '/span[not(@class)]/following-sibling::span'
            )[0].text

            for tbody in group_table_elem.xpath('./table/tbody'):
                game_time = tbody.xpath(
                    './tr/td[contains(@class, "game-time")]/span'
                )[0]

                datetime_str = '{} {} {}'.format(
                    date_str,
                    datetime.now().year,
                    game_time.text.strip()
                )
                event_dt = datetime.strptime(datetime_str, "%a %d/%m %Y %H.%M")

                data = {
                    'date': event_dt,
                    'game': game_name,
                    'participants': [],
                    'markets': [],
                }

                market = {
                    'name': 'Team Totals' + market_name,
                    'odds': []
                }

                tr_xpath = './tr[not(contains(@class, "divider"))]'
                for tr in tbody.xpath(tr_xpath):
                    participant = tr.xpath(
                        './td[contains(@class, "game-name-total")]/span'
                    )[0].text
                    participant = participant.replace("(Kills)", "").strip()
                    data['participants'].append(participant)

                    for span in tr.xpath(
                        './td[contains(@class, "oddTip")]'
                        '//span[contains(@class, "row")]'
                    ):
                        spread = span.xpath(
                            './span[contains(@class, "spread")]'
                        )[0]
                        price = span.xpath(
                            './span[contains(@class, "price")]'
                        )[0]
                        market['odds'].append({
                            'participant': participant,
                            'type': spread.text,
                            'value': price.text
                        })

                if market['odds']:
                    data['markets'] = [market]

                if data['participants'] and data['markets']:
                    yield data

    def _get_odds_from_period_table(self) -> Iterator[Dict[str, Any]]:
        for group_table_elem in self._get_group_table_elem():
            date_str = self._get_date(group_table_elem)
            if not date_str:
                LOGGER.warning(
                    'Unable to get date_elem_list from %s[%s]',
                    group_table_elem,
                    [
                        '{}:{}'.format(key, value)
                        for key, value in
                        group_table_elem.items()
                    ]
                )
                continue

            game_name = self._get_game_name(group_table_elem)
            if not game_name:
                LOGGER.warning(
                    'Unable to get tournament_elem_list from %s[%s]',
                    group_table_elem,
                    [
                        '{}:{}'.format(key, value)
                        for key, value in
                        group_table_elem.items()
                    ]
                )
                continue

            for tbody in group_table_elem.xpath('./table/tbody'):
                game_time = tbody.xpath(
                    './tr/td[contains(@class, "game-time")]/span'
                )[0]

                datetime_str = '{} {} {}'.format(
                    date_str, datetime.now().year, game_time.text
                )
                event_dt = datetime.strptime(datetime_str, "%a %d/%m %Y %H.%M")
                # TODO double check time from pinnacle
                # Last time it was checked it was UTC-7
                event_dt = event_dt + timedelta(hours=7)

                participants = [
                    elem.text.replace("(Kills)", "").strip()
                    for elem in
                    tbody.xpath(
                        './tr/td[contains(@class, "game-name")]/span'
                    )
                ]

                money_line_odds = [
                    elem.text
                    for elem in
                    tbody.xpath(
                        './tr/td[contains(@class, "game-moneyline")]/span'
                    )
                ]

                handicap_odds = [
                    ' '.join(text)
                    for text in iter_grouper(
                        (
                            elem.text
                            for elem in
                            tbody.xpath(
                                './tr/td[contains(@class, "game-handicap")]'
                                '/span/span'
                                '/span[not(contains(@class, "space"))]'
                            )
                        ), 2
                    )
                ]
                money_line_market = {'name': 'Money Line', 'odds': []}
                for item in zip_longest(participants, money_line_odds):
                    if not item[1]:
                        continue
                    money_line_market['odds'].append({item[0]: item[1]})
                handicap_market = {'name': 'Handicap', 'odds': []}
                for item in zip_longest(participants, handicap_odds):
                    if not item[1]:
                        continue
                    handicap_market['odds'].append({item[0]: item[1]})

                markets = []
                if money_line_market['odds']:
                    markets.append(money_line_market)
                if handicap_market['odds']:
                    markets.append(handicap_market)

                if not markets:
                    continue

                yield {
                    'date': event_dt,
                    'game': game_name,
                    'participants': participants,
                    'markets': markets,
                }

    def _get_markets(self) -> List[str]:
        return [
            elem.text
            for elem in
            self.tree.xpath(
                '//div[contains(@class, main-placeholder)]'
                '//div[not(contains(@class, "ng-hide")) and '
                'contains(@ng-show, "activeTab")]'
                '/div[contains(@class, "tabs")]'
                '/div[contains(@class, "ng-binding")]'
            )
        ]

    def _get_group_table_elem(self):
        return self.tree.xpath(
            '//div[not(contains(@class, "ng-hide")) and '
            'contains(@ng-show, "activeTab")]'
            '//div[@ng-repeat="period in date.periods" or '
            '@ng-repeat="date in currentPeriod.dates"]'
            '/div[@ng-repeat="league in period.leagues" or'
            '@ng-repeat="league in date.leagues"]/table/tbody/tr/../../..'
        )

    def _extract_from_tournament_elem(
            self, tournament_elem
    ) -> Tuple[str, str]:
        text = ''.join(tournament_elem.xpath("text()"))
        text = text.strip()
        result = self.game_name_re.match(text)
        if not result:
            LOGGER.warning(
                'Unable to parse game_name and tournament name from %s',
                text
            )
            return '', ''

        return result.group('game'), result.group('tournament')

    def _get_table_odds_type(self) -> str:
        return self.tree.xpath(
            '//div[contains(@class, "main-placeholder")]'
            '//h1[contains(@class, "sport-title")]/..'
            '/div[contains(@class, "tabs")]/ul/li[contains(@class, "active")]'
            '/a/span'
        )[0].text

    def _get_date(self, table_group_elem) -> Optional[str]:
        date_elem_list = table_group_elem.xpath(
            './div[contains(@class, "toolbar")]'
            '/span[not(contains(@class, "trigger")) and '
            'contains(@class, "date-highlight")] '
        )
        if not date_elem_list:
            return None
        return date_elem_list[0].text.strip()

    def _get_game_name(self, table_group_elem) -> Optional[str]:
        tournament_elem_list = table_group_elem.xpath(
            './div[contains(@class, "toolbar")]/span[not(@class)]'
        )
        if not tournament_elem_list:
            tournament_elem_list = table_group_elem.xpath(
                './div[contains(@class, "toolbar")]'
            )

        if not tournament_elem_list:
            LOGGER.warning(
                'Unable to get tournament_elem_list from %s[%s]',
                table_group_elem,
                [
                    '{}:{}'.format(key, value)
                    for key, value in
                    table_group_elem.items()
                ]
            )
            return None
        tournament_elem = tournament_elem_list[0]
        game_name, _ = self._extract_from_tournament_elem(
            tournament_elem
        )
        return game_name
