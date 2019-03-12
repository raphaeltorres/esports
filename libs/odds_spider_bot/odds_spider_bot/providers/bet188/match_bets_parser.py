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
        participants = self._get_participants()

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
        match_bets_market_xpath = (
            '//div[contains(@class, "app-box__header")]'
            '//div[contains(@class, "app-box__title") '
            'and contains(text(), "MATCH BETS")]/../../..'
            '//div[contains(@class, "inplay-bets")]/app-bets-line'
            '/div[contains(@class, "bets-line")]'
        )
        match_bets_name_xpath = (
            './div[contains(@class, "bets-line__caption")]'
        )
        bets_line_item_xpath = './div[contains(@class, "bets-line__item")]'
        bets_line_team_xpath = (
            './div[contains(@class, "bets-line__title")]'
            '/div[contains(@class, "bets-line__team")]'
        )
        bets_line_value_xpath = (
            './div[contains(@class, "bets-line__title")]'
            '/div[contains(@class, "bets-line__value")]'
        )
        bets_line_odds_xpath = (
            './div[contains(@class, "bets-line__odd")]/button'
        )

        market_list = []
        for match_bets_market in self.tree.xpath(match_bets_market_xpath):
            market = {}

            name_elem_list = match_bets_market.xpath(match_bets_name_xpath)
            if not name_elem_list:
                LOGGER.warning('Unable to get market name')
                continue

            market['name'] = name_elem_list[0].text.strip()

            odds_list = []
            for line_item in match_bets_market.xpath(bets_line_item_xpath):
                team_elem_list = line_item.xpath(bets_line_team_xpath)
                value_elem_list = line_item.xpath(bets_line_value_xpath)
                odds_elem_list = line_item.xpath(bets_line_odds_xpath)

                if not team_elem_list or not odds_elem_list:
                    LOGGER.warning(
                        'Unable to find odds team or value in %s',
                        market['name']
                    )
                    continue

                team_name = team_elem_list[0].text.strip()
                odds_value = odds_elem_list[0].text.strip()
                odds = {team_name: odds_value}
                if value_elem_list:
                    odds['value'] = value_elem_list[0].text.strip()
                odds_list.append(odds)

            if not odds_list:
                LOGGER.warning('No odds found in %s', market['name'])
                continue
            market['odds'] = odds_list

            market_list.append(market)

        return market_list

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
            '//div[contains(@class, "matchboard__starts-in-time")]'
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
            '(//div[contains(@class, "breadcrumbs")]'
            '/span[contains(@class, "ng-star-inserted")])[2]'
        )

        if not game_name_elem_list:
            LOGGER.warning('Unable to get game_name_elem_list')
            return None
        game_name_elem = game_name_elem_list[0]

        game_text = game_name_elem.text.strip()
        if not game_text:
            LOGGER.warning('Unable to find game name')
            return None
        return game_text

    def _get_participants(self) -> List[str]:
        vs_elem_xpath = (
            '(//div[contains(@class, "breadcrumbs")]'
            '/span[contains(@class, "ng-star-inserted")])[6]'
        )

        vs_elem_list = self.tree.xpath(vs_elem_xpath)
        if not vs_elem_list:
            LOGGER.warning('Unable to get participants')
            return []

        return [
            name.strip() for name in
            vs_elem_list[0].text.strip().split('VS.')
        ]

