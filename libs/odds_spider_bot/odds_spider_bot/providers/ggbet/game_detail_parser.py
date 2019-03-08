from datetime import datetime, timedelta
from itertools import chain, zip_longest
from typing import Any, Dict, Iterator, List, Optional, Tuple
import logging
import re

from bs4 import BeautifulSoup
from lxml.html.soupparser import fromstring
from lxml import etree

from odds_spider_bot.utils import iter_grouper


LOGGER = logging.getLogger(__name__)


class GameDetailParser:
    GAME_NAME_REGEX = r'^#esports_(?P<game>[\w]+)_[0-9a-z]+$'

    def __init__(self, html_body: str) -> None:
        self.tree = fromstring(html_body)
        self.game_name_re = re.compile(self.GAME_NAME_REGEX)

    def parse(self) -> Iterator[Dict[str, Any]]:
        participants = self._parse_participants()

        game = self._parse_game()
        if not game:
            LOGGER.error('Unable to parse game name')
            return None

        event_date = self._parse_date()
        if not event_date:
            LOGGER.error('Unable to get event date')
            return None

        yield {
            'game': game,
            'date': event_date,
            'participants': participants,
            'markets': [
                v for v in chain(
                    self._parse_odds_tables()
                )
            ]
        }

    def _parse_participants(self) -> List[str]:
        participants_xpath = (
            '//div[contains(@class, "TeamHeader__name_")]/text()'
        )
        return [
            val for val in self.tree.xpath(participants_xpath)
        ]

    def _parse_game(self) -> Optional[str]:
        game_xpath = (
            '(//div[contains(@class, "MatchHeaderInfobox__extra")])[1]'
        )
        game_name_list = self.tree.xpath(game_xpath)
        if not game_name_list:
            return None

        game_name_str_list = game_name_list[0].text.split(',')
        return game_name_str_list[0].strip()

    def _parse_date(self) -> Optional[datetime]:
        date_xpath = (
            '(//div[contains(@class, "MatchHeaderInfobox__info-box")]'
            '/div[contains(@class, "MatchHeaderInfobox__extra-info___2yjuT")])'
            '[2]/text()'
        )
        date_list = self.tree.xpath(date_xpath)
        if not date_list:
            return None

        date_str = date_list[0].strip().replace(':', '')
        event_date = datetime.strptime(date_str, '%d %b, %H%M %z')

        dt_now = datetime.now()
        event_date = datetime(
            dt_now.year+1
            if dt_now.month > event_date.month
            else dt_now.year,
            event_date.month,
            event_date.day,
            event_date.hour,
            event_date.minute
        )
        return event_date

    def _parse_winner(self) -> Iterator[Dict[str, Any]]:
        participant_name_list = self.tree.xpath(
            '//div[contains(@class, "marketTable__header")]'
            '/span[contains(text(), "Winner")]/../..'
            '/div[contains(@class, "tableColumnNames__column-names")]'
            '//span[contains(@class, "tableColumnNames__column-text")]/text()'
        )
        odds_value_list = self.tree.xpath(
            '//div[contains(@class, "marketTable__header")]'
            '/span[contains(text(), "Winner")]/../../..'
            '//button[contains(@class, "odd__button")]'
            '/div[contains(@class, "odd__inner")]/span/text()'
        )
        yield {
            'name': 'Winner',
            'odds': [{
                value[0]: value[1] for value in
                zip_longest(participant_name_list, odds_value_list)
            }]
        }

    def _parse_odds_tables(self) -> Iterator[Dict[str, Any]]:
        market_name_list = self.tree.xpath(
            '//div[contains(@class, "marketTable__header")]/span/text()'
        )

        column_header_xpath_format = (
            '//div[contains(@class, "marketTable__header")]'
            '/span[contains(text(), "{0}")]'
            '/../../div[contains(@class, "tableColumnNames__column")]'
            '/div[contains(@class, "tableColumnNames__column")]/span'
        )
        specifier_value_xpath_format = (
            '//div[contains(@class, "marketTable__header")]'
            '/span[contains(text(), "{0}")]/../../..'
            '//div[contains(@class, "tableMarketRow__specifier-value")]/text()'
        )
        odds_value_xpath_format = (
            '//div[contains(@class, "marketTable__header")]'
            '/span[contains(text(), "{0}")]/..'
            '/../../div[contains(@class, "tableMarketRow__container")]'
            '/div[contains(@class, "tableMarketRow")]//span/text()'
        )
        handicap_value_xpath_format = (
            '//div[contains(@class, "marketTable__header")]'
            '/span[contains(text(), "{0}")]/../../..'
            '//div[contains(@class, "marketRowOddTable__container")]'
            '/div[contains(@class, "marketRowOddTable__item")]//span/text()'
        )

        for market in market_name_list:
            column_header_xpath = column_header_xpath_format.format(market)
            specifier_value_xpath = specifier_value_xpath_format.format(market)
            handicap_value_xpath = handicap_value_xpath_format.format(market)

            if self.tree.xpath(handicap_value_xpath):
                handicap_value_list = self.tree.xpath(handicap_value_xpath)
                yield {
                    'name': market,
                    'odds': [
                        {pair[0]: pair[1] for pair in iter_grouper(values, 2)}
                        for values in iter_grouper(handicap_value_list, 4)
                    ]
                }
            elif self.tree.xpath(specifier_value_xpath) and \
                    self.tree.xpath(column_header_xpath) and \
                    self.tree.xpath(odds_value_xpath_format.format(market)):
                column_value_list = [
                    elem.text for elem in
                    self.tree.xpath(column_header_xpath)
                ]
                specifier_value_list = self.tree.xpath(specifier_value_xpath)
                odds_value_list = self.tree.xpath(
                    odds_value_xpath_format.format(market)
                )

                value_len = len(column_value_list)-1
                yield {
                    'name': market,
                    'odds': [
                        {
                            (pair[0] if pair[0] else 'value'): pair[1]
                            for pair in zip_longest(
                                column_value_list,
                                (
                                    [values[0]]
                                    + [v for v in values[1]]
                                )
                            )
                        }
                        for values in zip_longest(
                            specifier_value_list,
                            iter_grouper(odds_value_list, value_len)
                        )
                    ]
                }
            elif self.tree.xpath(column_header_xpath):
                column_value_list = [
                    elem.text for elem in
                    self.tree.xpath(
                        column_header_xpath_format.format(market)
                    )
                ]

                yield {
                    'name': market,
                    'odds': [
                        {value[0]: value[1]} for value in
                        zip_longest(
                            column_value_list,
                            self.tree.xpath(
                                odds_value_xpath_format.format(market)
                            )
                        )
                    ]
                }
