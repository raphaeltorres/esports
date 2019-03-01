from typing import Any, Dict, Iterator, List
import logging

from bs4 import BeautifulSoup

from odds_spider_bot.base_odds_spider_bot import BaseOddsSpiderBot

from .page_retriever import Bet365OddsPageRetriever
from .main_market_parser import MainMarketParser
from .match_lines_parser import MatchLineParser


LOGGER = logging.getLogger(__name__)


class Bet365OddsSpiderBot(BaseOddsSpiderBot):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.page_retriever = Bet365OddsPageRetriever(
            use_proxy=self._use_proxy,
            proxy=self._proxy,
            browser=self._browser
        )

    def odds(self) -> Iterator[Dict[str, Any]]:
        for page_data in self.page_retriever.get_html_pages():
            odds_iterator = self._parse_odds_from_page(
                page_data['type'], page_data['html']
            )
            yield from map(
                lambda odds: {
                    'odds': odds,
                    'url': page_data['url'],
                    'source_name': 'bet365'
                },
                odds_iterator
            )

    def odds_from_page(self, url: str) -> Iterator[Dict[str, Any]]:
        for page_data in self.page_retriever.get_html_page_from_url(url):
            odds_iterator = self._parse_odds_from_page(
                page_data['type'], page_data['html']
            )
            yield from map(
                lambda odds: {
                    'odds': odds,
                    'url': page_data['url'],
                    'source_name': 'bet365'
                },
                odds_iterator
            )

    def _parse_odds_from_page(
            self, page_type: str, html: str
    ) -> Iterator[Dict[str, Any]]:
        try:
            if page_type == Bet365OddsPageRetriever.MAIN_MARKET_DETAIL_PAGE:
                yield from MainMarketParser(html).parse()
            elif page_type == Bet365OddsPageRetriever.MATCH_MARKETS_PAGE:
                yield from MainMarketParser(html).parse()
            elif page_type == Bet365OddsPageRetriever.TOURNAMENT_MATCH_LINES_PAGE:
                yield from MatchLineParser(html).parse()
        except:
            LOGGER.exception('An error occured while parsing %s', page_type)
