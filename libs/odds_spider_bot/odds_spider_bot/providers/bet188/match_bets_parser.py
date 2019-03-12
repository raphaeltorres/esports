from datetime import datetime, timedelta
from itertools import zip_longest
from typing import Any, Dict, Iterator, List, Optional, Tuple
import logging
import re

from bs4 import BeautifulSoup
from lxml import etree
from lxml.html.soupparser import fromstring

from odds_spider_bot.utils import iter_grouper


LOGGER = logging.getLogger(__name__)


class MatchBetsParser:
    STARTS_IN_REGEX = (
        r'(^(?P<rem_days_1>\d+) day\(s\) (?P<rem_hours_1>\d+) hour\(s\) '
        r'(?P<rem_mins_1>\d+) minute)|'
        r'((?P<rem_hours_2>\d+) hour\(s\) (?P<rem_mins_2>\d+) minute)|'
        r'((?P<rem_mins_3>\d+) minute)'
    )
    GAME_NAME_REGEX = r'^/ (?P<game>[\w\- :]+)$'

    def __init__(self, html_body: str) -> None:
        self.tree = fromstring(html_body)
        self.game_name_re = re.compile(self.GAME_NAME_REGEX)
        self.starts_in_re = re.compile(self.STARTS_IN_REGEX)

    def parse(self) -> Iterator[Dict[str, Any]]:
        game_name = self._get_game_name()
        match_date = self._get_date()

        match_bets_market_list = self._get_match_bets_markets()
        game_play_bets_market_list = self._get_game_play_bets_markets()
        participants = []

        if not match_bets_market_list and not game_play_bets_market_list:
            return

        if not participants and match_bets_market_list:
            participants = [
                list(value)[0] for value in match_bets_market_list[0]['odds']
            ]
        if not participants and game_play_bets_market_list:
            participants = [
                list(value)[0] for value in
                game_play_bets_market_list[0]['odds']
            ]

        yield {
            'game': game_name,
            'date': match_date,
            'participants': participants,
            'markets': match_bets_market_list + game_play_bets_market_list
        }

    def _get_match_bets_markets(self) -> List[Dict[str, Any]]:
        match_bets_elem_list = self.tree.xpath(
            '//inplaybets/div[contains(@class, "bets-container") '
            'and contains(@class, "prematch")]'
        )
        if not match_bets_elem_list:
            LOGGER.warning('Unable to find match bets element')
            return []

        match_bets_elem = match_bets_elem_list[0]
        participants = self._get_participants_from_match_bets(match_bets_elem)

        row_xpath = './div//div[contains(@class, "bets-row")]'
        odds_1_iter = map(
            lambda v: ' '.join([str(s) for s in v if s]),
            zip_longest(
                (
                    elem.text for elem in
                    match_bets_elem.xpath(
                        '{}{}'.format(row_xpath, '/div[1]/div/span')
                    )
                ),
                (
                    elem.text for elem in
                    match_bets_elem.xpath(
                        '{}{}'.format(row_xpath, '/div[1]/div/strong')
                    )
                )
            )
        )
        odds_2_iter = map(
            lambda v: ' '.join([str(s) for s in v if s]),
            zip_longest(
                (
                    elem.text for elem in
                    match_bets_elem.xpath(
                        '{}{}'.format(row_xpath, '/div[3]/div/span')
                    )
                ),
                (
                    elem.text for elem in
                    match_bets_elem.xpath(
                        '{}{}'.format(row_xpath, '/div[3]/div/strong')
                    )
                )
            )
        )
        market_type_iter = (
            elem.text for elem in
            match_bets_elem.xpath(
                '{}{}'.format(row_xpath, '/div[2]/span')
            )
        )

        markets = [
            {
                'name': values[0],
                'odds': [
                    {participants[0]: values[1]},
                    {participants[1]: values[2]},
                ]
            }
            for values in zip_longest(
                market_type_iter,
                odds_1_iter,
                odds_2_iter
            )
        ]

        handicap_count = 1
        for market in markets:
            if market['name'].lower() == 'handicap':
                market['name'] = '{} {}'.format(market['name'], handicap_count)
                handicap_count += 1

        return markets

    def _get_game_play_bets_markets(self) -> List[Dict[str, Any]]:
        game_play_bets_elem_list = self.tree.xpath(
            '//inplaybets//div[contains(@class, "in-play-bets-table")]'
            '//div[contains(@class, "spow-odds-div")]'
        )

        markets = []

        for game_play_bets_elem in game_play_bets_elem_list:
            market_name_elem_list = game_play_bets_elem.xpath('./div/h4/span')
            if not market_name_elem_list:
                LOGGER.warning(
                    'Unable to get market_name of %s', game_play_bets_elem
                )
                continue

            market_name = market_name_elem_list[0].text.strip()

            odds = [
                {value[0]: value[1]}
                for value in zip_longest(
                    (
                        elem.text.strip()
                        for elem in
                        game_play_bets_elem.xpath(
                            './div[contains(@class, "bets-row")]/div'
                            '/strong[not(contains(@class, "odd-btn"))]'
                        )
                    ),
                    (
                        elem.text.strip()
                        for elem in
                        game_play_bets_elem.xpath(
                            './div[contains(@class, "bets-row")]/div'
                            '/strong[contains(@class, "odd-btn")]'
                        )
                    )
                )
            ]

            if not odds:
                LOGGER.warning('Unable to retrieve odds in %s', market_name)
                continue

            markets.append({
                'name': market_name,
                'odds': odds
            })

        return markets

    def _get_participants_from_match_bets(self, match_bets_elem) -> List[str]:
        return [
            elem.text_content().strip()
            for elem in
            match_bets_elem.xpath(
                './div/div[contains(@class, "prematch-game-head")]'
                '/span[not(contains(@class, "text-center"))]'
            )
        ]

    def _get_date(self) -> Optional[datetime]:
        starts_in_elem_list = self.tree.xpath(
            '//div[contains(@class, "starts-in")]'
            '/p[contains(text(), "Starts In")]/../p/strong'
        )
        if not starts_in_elem_list:
            raise RuntimeError('Unable to locate starts-in time')
        starts_in_text = starts_in_elem_list[0].text.strip()
        result = self.starts_in_re.match(starts_in_text)
        if not result:
            raise RuntimeError(
                'Unable retrieve remaining time in "%s" using "%s"',
                starts_in_text, self.STARTS_IN_REGEX
            )

        remaining_days = (
            int(result.group('rem_days_1'))
            if result.group('rem_days_1') else 0
        )
        remaining_hours = (
            (
                int(result.group('rem_hours_1'))
                if result.group('rem_hours_1') else 0
            )
            + (
                int(result.group('rem_hours_2'))
                if result.group('rem_hours_2') else 0
            )
        )
        remaining_minutes = (
            (
                int(result.group('rem_mins_1'))
                if result.group('rem_mins_1') else 0
            )
            + (
                int(result.group('rem_mins_2'))
                if result.group('rem_mins_2') else 0
            )
            + (
                int(result.group('rem_mins_3'))
                if result.group('rem_mins_3') else 0
            )
        )

        return datetime.now() \
            + timedelta(days=remaining_days) \
            + timedelta(hours=remaining_hours) \
            + timedelta(minutes=remaining_minutes)

    def _get_game_name(self) -> Optional[str]:
        game_name_elem_list = self.tree.xpath(
            '(//ul[contains(@class, "breadcrumbs")]/li)[2]/a'
        )

        if not game_name_elem_list:
            LOGGER.warning('Unable to get game_name_elem_list')
            return None
        game_name_elem = game_name_elem_list[0]

        game_text = game_name_elem.text.strip()
        result = self.game_name_re.match(game_text)
        if not result:
            LOGGER.warning(
                'Unable to find game name in "%s" using "%s"',
                game_text, self.GAME_NAME_REGEX
            )
            return None
        return result.group('game').strip()
