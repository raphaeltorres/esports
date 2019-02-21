from datetime import datetime, timedelta
from itertools import zip_longest
from typing import Any, Dict, Iterator, List
import logging
import re

from bs4 import BeautifulSoup

from odds_spider_bot.utils import iter_grouper


LOGGER = logging.getLogger(__name__)


class MatchLineParser:
    GAME_REGEX = r'^(?P<game>[\w:\- ]+) \- .*?$'
    MATCH_HANDICAP_REGEX = r'^(?P<value>[\w\d+.-]+) (?P<odds>[\w\d+.-]+)$'
    MATCH_TOTAL_MAPS_REGEX = \
        r'^(?P<value>[OU] [\w\d+.-]+) (?P<odds>[\w\d+.-]+)$'

    def __init__(self, html_body: str) -> None:
        self.soup = BeautifulSoup(html_body, 'html.parser')
        self.game_re = re.compile(self.GAME_REGEX)
        self.match_handicap_re = re.compile(self.MATCH_HANDICAP_REGEX)
        self.match_total_maps_re = re.compile(self.MATCH_TOTAL_MAPS_REGEX)

    def parse(self) -> Iterator[Dict[str, Any]]:
        game = self._parse_game_type()
        date_iter = self._get_match_line_dates()
        names_iter = self._get_participant_names_iter()
        match_winner_iter = self._get_odds_iter('Match Winner')
        match_handicap_iter = self._get_odds_iter('Match Handicap')
        match_total_maps_iter = self._get_odds_iter('Total Maps')

        zipped_iter = zip_longest(
            date_iter,
            names_iter,
            match_winner_iter,
            match_handicap_iter,
            match_total_maps_iter
        )
        for match in iter_grouper(zipped_iter, 2):
            data = {
                'date': match[0][0],
                'game': game,
                'markets': [],
                'participants': []
            }
            match_winner_market = {'name': 'Match Winner', 'odds': []}
            match_handicap_market = {'name': 'Handicap', 'odds': []}
            match_total_maps_market = {'name': 'Total Maps', 'odds': []}

            for row in match:
                data['participants'].append(row[1])
                match_winner_market['odds'].append({
                    row[1]: row[2]
                })
                if row[3]:
                    match_handicap_market['odds'].append({
                        row[1]: row[3]
                    })
                if row[4]:
                    match_total_maps_market['odds'].append({
                        row[1]: row[4]
                    })

            data['markets'].append(match_winner_market)
            if match_handicap_market['odds']:
                data['markets'].append(match_handicap_market)
            if match_total_maps_market['odds']:
                data['markets'].append(match_total_maps_market)
            yield data

    def _get_match_line_dates(self) -> Iterator[datetime]:
        date_str = ''
        time_str = ''

        match_line_rows = self.soup.find(
            "div", class_="gl-Market_General"
        ).children
        for div_child in match_line_rows:
            if 'sl-MarketHeaderLabel_Date' in div_child['class']:
                date_str = div_child.string
                continue
            time_div = div_child.find(
                'div',
                class_='sl-CouponParticipantGameLineTwoWay_Time'
            )
            if time_div:
                time_str = time_div.string

            # sample str datetime: Wed 30 Jan 20:00
            dt_str = date_str + ' ' + time_str
            event_dt = datetime.strptime(dt_str, "%a %d %b %H:%M")
            event_dt = event_dt.replace(year=datetime.now().year)
            now_month = datetime.now().month
            dt_month = event_dt.month
            event_dt = event_dt - timedelta(hours=8)
            if dt_month < now_month:
                # if month is lower current month then this is next year
                event_dt = event_dt.replace(year=event_dt.year+1)
            yield event_dt

    def _parse_game_type(self) -> str:
        last_breadcrumb = self.soup.find(
            'span', class_='cl-BreadcrumbDropdown'
        )
        if not last_breadcrumb:
            raise ValueError('Unable to find game type in soup')

        result = self.game_re.match(last_breadcrumb.string)
        if not result:
            raise ValueError(
                'Unable to match regex for game in breadcrumb: {}'.format(
                    last_breadcrumb.string
                )
            )

        game = result.group('game')
        if not game:
            raise ValueError(
                'Unable to find game type from breadcrumb text: {}'.format(
                    last_breadcrumb
                )
            )
        return game

    def _get_participant_names_iter(self) -> Iterator[str]:
        return (
            name.get_text()
            for name in
            self.soup.body.find_all(
                class_='sl-CouponParticipantGameLineTwoWay_NameText'
            )
        )

    def _get_odds_iter(self, market: str) -> Iterator[str]:
        column_header = self.soup.find(
            'div', text=market, class_='gl-MarketColumnHeader'
        )
        if not column_header:
            return ()

        for column in (
            column_header.parent
            .find_all('span', class_='gl-ParticipantCentered_Odds')
        ):
            if len(column.parent.findChildren()) > 1:
                yield ' '.join([
                    c.get_text() for c in column.parent.findChildren()
                    if c and c.get_text()
                ])
            else:
                yield column.get_text()

    def _parse_match_handicap_odds(
            self, value_odds_list: List[str]
    ) -> List[Dict[str, Any]]:
        if not value_odds_list:
            return []
        odds = []
        for value_odds in value_odds_list:
            if not value_odds:
                continue

            result = self.match_handicap_re.match(value_odds)
            if not result:
                continue
            odds.append({
                'value': result.group('value'),
                'odds': result.group('odds')
            })
        return odds

    def _parse_match_total_maps_odds(
            self, value_odds_list: List[str]
    ) -> List[Dict[str, Any]]:
        if not value_odds_list:
            return []
        odds = []
        for value_odds in value_odds_list:
            if not value_odds:
                continue

            result = self.match_total_maps_re.match(value_odds)
            if not result:
                continue
            odds.append({
                'value': result.group('value'),
                'odds': result.group('odds')
            })
        return odds
