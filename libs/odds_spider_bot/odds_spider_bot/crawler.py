from typing import Any, Dict, Optional
import json
import logging

from odds_spider_bot.esports.client import EsportsClient
from odds_spider_bot.providers import PROVIDER_MAP, scrape_page


LOGGER = logging.getLogger(__name__)

GAME_NAME_MAP = {
    'Dota 2': ['dota', 'dota2', 'dota 2'],
    'CS:GO': ['cs:go', 'cs', 'counter-strike: go'],
    'Call of Duty': ['call of duty', 'cod'],
    'League Of Legends': ['league of legends', 'lol'],
    'Overwatch': ['overwatch', 'ow'],
    'Startcraft II': ['starcraft ii', 'scii', 'sc2', 'startcraft 2'],
    'Startcraft I': ['starcraft i', 'sci', 'sc1', 'startcraft 1', 'starcraft'],
    'King Of Glory': ['king of glory', 'kog'],
    'Player Unknown Battleground': ['player unknown battleground', 'pubg'],
    'Heroes of the Storm': ['heroes of the storm', 'hots'],
}


class Crawler:
    def __init__(
            self,
            es_username: str,
            es_password: str,
            es_base_api_url: str,
            browser: str = "firefox",
            use_proxy: Optional[bool] = None,
            proxy: Optional[str] = None
    ):
        self.es_username = es_username
        self.es_password = es_password
        self.es_base_api_url = es_base_api_url
        self.browser = browser
        self.use_proxy = use_proxy
        self.proxy = proxy
        LOGGER.debug(
            'Crawler use_proxy:%s, browser:%s, proxy:%s',
            self.use_proxy, self.browser, self.proxy
        )

    def crawl(self, provider_name: str) -> None:
        self.source_name = provider_name

        es_client = EsportsClient(
            self.es_username,
            self.es_password,
            self.es_base_api_url
        )

        with es_client.session() as es_session:
            provider = PROVIDER_MAP[provider_name]
            for data in map(
                    self._mutate_to_endpoint_data,
                    provider(
                        use_proxy=self.use_proxy,
                        proxy=self.proxy,
                        browser=self.browser
                    )
            ):
                es_session.login()  # TODO don't always login
                ret_list = es_client.list_odds_comparison_source(
                    source_game=data['source_game'],
                    source_event_date=data['source_event_date'],
                    source_participants=[
                        value['source_name'] for value in
                        data['odds_comparison_participants']
                    ],
                )
                if ret_list:
                    es_session.update_odds_comparison_source(
                        ret_list[0]['id'], data
                    )
                else:
                    es_session.create_odds_comparison_source(data)
                LOGGER.debug('new data : %s', data)

    def crawl_single_page(self, url: str) -> None:
        es_client = EsportsClient(
            self.es_username,
            self.es_password,
            self.es_base_api_url
        )

        with es_client.session() as es_session:
            for data in map(
                    self._mutate_to_endpoint_data,
                    scrape_page(
                        url,
                        use_proxy=self.use_proxy,
                        proxy=self.proxy,
                        browser=self.browser
                    )
            ):
                es_session.login()  # TODO don't always login
                ret_list = es_client.list_odds_comparison_source(
                    source_game=data['source_game'],
                    source_event_date=data['source_event_date'],
                    source_participants=[
                        value['source_name'] for value in
                        data['odds_comparison_participants']
                    ],
                )
                if ret_list:
                    es_session.update_odds_comparison_source(
                        ret_list[0]['id'], data
                    )
                else:
                    es_session.create_odds_comparison_source(data)
                LOGGER.debug('new data : %s', data)
        LOGGER.debug('Done crawling url: %s', url)

    def _get_esports_game_name(self, game_name: str) -> str:
        #  Preserve name got from the crawl, use mapping in model
        #  for key, values in GAME_NAME_MAP.items():
        #      if game_name.lower() in values:
        #          return key
        # LOGGER.warning('Unable to find mapping of game name: %s', game_name)
        return game_name

    def _mutate_to_endpoint_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        LOGGER.debug('Mutating %s', data)
        odds = data['odds']
        return {
            'source_name': data['source_name'],
            'source_event_date': odds['date'].isoformat(),
            'source_game': self._get_esports_game_name(odds['game']),
            'odds_comparison_participants': [
                {'source_name': participant}
                for participant in odds['participants']
            ],
            'odds_comparison_markets': [
                {
                    'source_market_name': market['name'],
                    'odds_data': json.dumps(market['odds']),
                    'source_url': data['url'],
                }
                for market in odds['markets']
            ]
        }
