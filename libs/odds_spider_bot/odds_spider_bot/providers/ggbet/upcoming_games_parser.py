from datetime import datetime, timedelta
from itertools import zip_longest
from typing import Any, Dict, Iterator, List, Optional, Tuple
import logging
import re

from bs4 import BeautifulSoup
from lxml.html.soupparser import fromstring
from lxml import etree

from odds_spider_bot.utils import iter_grouper


LOGGER = logging.getLogger(__name__)


class UpcomingGamesParser:
    GAME_NAME_REGEX = r'^#esports_(?P<game>[\w]+)_[0-9a-z]+$'

    def __init__(self, html_body: str) -> None:
        self.tree = fromstring(html_body)
        self.game_name_re = re.compile(self.GAME_NAME_REGEX)

    def parse(self) -> Iterator[Dict[str, Any]]:
        matches = self.tree.xpath(
            '//div/div/div[contains(@class, '
            '"matchRowContainer__container___1_tLJ")]'
            '/div[contains(@class, "matchRowContainer__match-row")]'
        )

        for index, match in enumerate(matches):
            if self._is_live_match(match):
                LOGGER.warning('Not processing %s because it is live', index)
                continue

            date = self._get_date(match)
            if not date:
                LOGGER.warning('Unable to get date for a match at: %s', index)
                continue

            game = self._get_game(match)
            if not game:
                LOGGER.warning('Unable to get game for a match at: %s', index)
                continue

            market = self._get_market(match)
            if not market:
                LOGGER.warning('Unable to get market for match at: %s', index)
                continue

            home_participant_elem_list = match.xpath(
                './div[contains(@class, "matchRow__middle-part")]'
                '//div[contains(@class, "middlePartMatchRow__bunch-left")]'
                '//div[contains(@class, '
                '"__app-LogoTitle-name LogoTitle__name___2LTlu")]'
            )
            if not home_participant_elem_list:
                LOGGER.warning('Unable to get home participant at: %', index)
                continue
            home_participant = home_participant_elem_list[0].text.strip()

            away_participant_elem_list = match.xpath(
                './div[contains(@class, "matchRow__middle-part")]'
                '//div[contains(@class, "middlePartMatchRow__bunch-right")]'
                '//div[contains(@class, '
                '"__app-LogoTitle-name LogoTitle__name___2LTlu")]'
            )
            if not away_participant_elem_list:
                LOGGER.warning('Unable to get away participant at: %', index)
                continue
            away_participant = away_participant_elem_list[0].text.strip()
            participants = [home_participant, away_participant]

            odds_value_list = match.xpath(
                './div[contains(@class, "matchRow__middle-part")]'
                '//div[contains(@class, "middlePartMatchRow__middle")]'
                '/div[contains(@class, "rowOdds__container")]'
                '/div[contains(@class, "rowOdds__button")]'
                '/button[contains(@class, "__app-Odd-button")]'
                '/div[contains(@class, "__app-Odd-inner")]/span/text()'
            )

            odds = []
            for value in zip_longest(participants, odds_value_list):
                odds.append({value[0]: value[1]})

            yield {
                'date': date,
                'game': game,
                'participants': participants,
                'markets': [
                    {
                        'name': market,
                        'odds': odds
                    },
                ]
            }

    def _get_date(self, match) -> Optional[datetime]:
        is_today = len(match.xpath(
            './div[contains(@class, "matchRow__left-part")]'
            '//div[contains(@class, '
            '"__app-DateTime-time dateTime__time___2doVF")]/span'
        )) > 0

        if is_today:
            time_elem_list = match.xpath(
                './div[contains(@class, "matchRow__left-part")]'
                '//div[contains(@class, '
                '"__app-DateTime-date dateTime__date___2QS99")]'
            )
            if not time_elem_list:
                LOGGER.warning('Unable to get time element')
                return None
            time_list = time_elem_list[0].text.split(":")
            if len(time_list) < 2:
                LOGGER.warning('Unable to get parse time from: %s', time_list)
                return None

            today_dt = datetime.now()
            return datetime(
                today_dt.year, today_dt.month, today_dt.day,
                int(time_list[0]), int(time_list[1])
            )

        date_elem_list = match.xpath(
            './div[contains(@class, "matchRow__left-part")]'
            '//div[contains(@class, '
            '"__app-DateTime-date dateTime__date___2QS99")]'
        )
        time_elem_list = match.xpath(
            './div[contains(@class, "matchRow__left-part")]'
            '//div[contains(@class, '
            '"__app-DateTime-time dateTime__time___2doVF")]'
        )

        if not date_elem_list:
            LOGGER.warning('Unable to get date elem from match row')
            return None
        if not time_elem_list:
            LOGGER.warning('Unable to get time elem from match row')
            return None

        today_dt = datetime.now()
        try:
            return datetime.strptime(
                '{} {} {}'.format(  # 2019 FEB 23 01:00
                    today_dt.year,
                    date_elem_list[0].text.strip(),
                    time_elem_list[0].text.strip()
                ),
                '%Y %b %d %H:%M'
            )
        except ValueError:
            LOGGER.exception('An error occured while parsing datetime')
            return None

    def _get_game(self, match) -> Optional[str]:
        game_logo_name_list = match.xpath(
            './div[contains(@class, "matchRow__left-part")]'
            '//*[contains(@class, "__app-GameLogo")]/*'
        )

        if not game_logo_name_list:
            LOGGER.warning('Unable to get game list elem from match row')
            return None

        xlink_elem = game_logo_name_list[0]
        xlink_href_str = xlink_elem.get('xlink:href')
        match = self.game_name_re.match(xlink_href_str)
        if not match:
            LOGGER.warning('Unable to get game name from %s', xlink_href_str)
            return None
        return match.group('game').replace("_", " ")

    def _is_live_match(self, match) -> bool:
        return len(
            match.xpath(
                './/div[contains(@class, "__app-DateTime-container")]'
                '/div[contains(text(), "Live")]'
            )
        ) > 0

    def _get_market(self, match) -> Optional[str]:
        market_elem_list = match.xpath(
            './div[contains(@class, "matchRow__middle-part")]'
            '//div[contains(@class, "ellipsis__text___1TwJO")]'
        )
        return market_elem_list[0].text.strip() if market_elem_list else None
