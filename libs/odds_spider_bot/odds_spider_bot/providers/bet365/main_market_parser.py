from datetime import datetime, timedelta
from typing import Any, Dict, Iterator, List, Optional
import logging
import re

from bs4 import BeautifulSoup


class MainMarketParser:
    GAME_NAME_REGEX = r'^(?P<game>[\w: ]+) - .*$'

    def __init__(self, html_body: str) -> None:
        self.soup = BeautifulSoup(html_body, 'html.parser')
        self.game_name_re = re.compile(self.GAME_NAME_REGEX)

    def parse(self) -> Iterator[Dict[str, Any]]:
        market_group_list = self.soup.find_all(
            'div', class_='gl-MarketGroup'
        )
        data = {
            'date': self._get_date(),
            'game': self._get_game(),
            'participants': [],
            'markets': []
        }
        for market_group in market_group_list:
            name_elem = market_group.find(
                'span', class_='gl-MarketGroupButton_Text'
            )

            market = {
                'name': name_elem.get_text(),
                'odds': []
            }

            participant_odds_list = market_group.find_all(
                'div', class_='gl-Participant'
            )
            participants = []
            for participant_odds in participant_odds_list:
                name = participant_odds.find(
                    'span', class_='gl-Participant_Name'
                )
                odds = participant_odds.find(
                    'span', class_='gl-Participant_Odds'
                )
                market['odds'].append(
                    {name.get_text(): odds.get_text()}
                )
                participants.append(name.get_text())

            if not market.get('odds'):
                continue
            data['markets'].append(market)
            if not data.get('participants'):
                data['participants'] = participants

        yield data

    def _get_game(self) -> Optional[str]:
        crumb = self.soup.find_all(
            'div', class_='cl-BreadcrumbTrail_Breadcrumb'
        )[1]

        result = self.game_name_re.match(crumb.get_text())
        if not result:
            return None

        return result.group('game')

    def _get_date(self) -> Optional[datetime]:
        date_elem = self.soup.find(
            'div', class_='cm-MarketGroupExtraData_TimeStamp'
        )
        if not date_elem:
            raise ValueError('Unable to find date element')

        event_dt = datetime.strptime(
            date_elem.get_text(), "%d %b %H:%M"
        )
        event_dt = event_dt.replace(year=datetime.now().year)
        now_month = datetime.now().month
        dt_month = event_dt.month
        event_dt = event_dt - timedelta(hours=8)
        if dt_month < now_month:
            # if month is lower current month then this is next year
            event_dt = event_dt.replace(year=event_dt.year+1)
            return event_dt
        return event_dt
