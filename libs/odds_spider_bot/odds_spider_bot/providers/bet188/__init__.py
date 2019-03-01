from typing import Any, Dict, Iterator, List
import logging

from bs4 import BeautifulSoup

from odds_spider_bot.base_odds_spider_bot import BaseOddsSpiderBot

from .page_retriever import Bet188OddsPageRetriever
from .match_bets_parser import MatchBetsParser


LOGGER = logging.getLogger(__name__)


class Bet188OddsSpiderBot(BaseOddsSpiderBot):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.page_retriever = Bet188OddsPageRetriever(
            use_proxy=self._use_proxy,
            proxy=self._proxy,
            browser=self._browser
        )

    def odds(self) -> Iterator[Dict[str, Any]]:
        for page_data in self.page_retriever.get_html_pages():
            odds_iterator = self._parse_odds_from_page(
                    page_data['type'], page_data['html']
            )
            try:
                yield from map(
                    lambda odds: {
                        'odds': odds,
                        'url': page_data['url'],
                        'source_name': '188bet',
                    },
                    odds_iterator
                )
            except RuntimeError:
                LOGGER.exception(
                    'Got a runtime error processing, %s', page_data['url']
                )

    def odds_from_page(self, url: str) -> Iterator[Dict[str, Any]]:
        for page_data in self.page_retriever.get_html_page_from_url(url):
            odds_iterator = self._parse_odds_from_page(
                page_data['type'], page_data['html']
            )
            try:
                yield from map(
                    lambda odds: {
                        'odds': odds,
                        'url': page_data['url'],
                        'source_name': '188bet',
                    },
                    odds_iterator
                )
            except RuntimeError:
                LOGGER.exception(
                    'Got a runtime error processing, %s', page_data['url']
                )

    def _parse_odds_from_page(
            self, page_type: str, html: str
    ) -> Iterator[Dict[str, Any]]:
        yield from MatchBetsParser(html).parse()
