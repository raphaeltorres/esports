from typing import Any, Dict, Iterator, List
import logging

from bs4 import BeautifulSoup

from odds_spider_bot.base_odds_spider_bot import BaseOddsSpiderBot

from .page_retriever import GGBetOddsPageRetriever
from .game_detail_parser import GameDetailParser
from .upcoming_games_parser import UpcomingGamesParser

LOGGER = logging.getLogger(__name__)


class GGBetOddsSpiderBot(BaseOddsSpiderBot):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.page_retriever = GGBetOddsPageRetriever(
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
                    'source_name': 'ggbet',
                },
                odds_iterator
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
                        'source_name': 'ggbet',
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
        if GGBetOddsPageRetriever.UPCOMING_GAME_LIST_PAGE:
            yield from UpcomingGamesParser(html).parse()
        elif GGBetOddsPageRetriever.UPCOMING_GAME_DETAIL_PAGE:
            yield from GameDetailParser(html).parse()
