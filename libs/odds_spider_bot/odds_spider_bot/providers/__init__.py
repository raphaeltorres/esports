from typing import Any, Callable, Dict, Iterator, Optional
import logging

from .bet188 import Bet188OddsSpiderBot
from .bet365 import Bet365OddsSpiderBot
from .pinnacle import PinnacleOddsSpiderBot
from .ggbet import GGBetOddsSpiderBot


LOGGER = logging.getLogger(__name__)


def iterator_wrapper(
        cls
) -> Callable[[bool, Optional[str], str], Iterator[Dict[str, Any]]]:
    def wrapper(
            use_proxy: bool = False,
            proxy: Optional[str] = None,
            browser: str = "firefox"
    ) -> Iterator[Dict[str, Any]]:
        try:
            yield from cls(
                use_proxy=use_proxy,
                proxy=proxy,
                browser=browser
            ).odds()
        except:
            LOGGER.exception('An error occured while iterating odds')
    return wrapper


SPIDER_MAP = {
    'bet365': Bet365OddsSpiderBot,
    'pinnacle': PinnacleOddsSpiderBot,
    '188bet': Bet188OddsSpiderBot,
    'ggbet': GGBetOddsSpiderBot,
}

PROVIDER_MAP = {
    key: iterator_wrapper(value) for key, value in SPIDER_MAP.items()
}


def scrape_page(
        url: str,
        use_proxy: Optional[bool] = None,
        proxy: Optional[str] = None,
        browser: str = "firefox"
) -> Iterator[Dict[str, Any]]:
    for _, bot_class in SPIDER_MAP.items():
        yield from bot_class(
            use_proxy=use_proxy,
            proxy=proxy,
            browser=browser
        ).odds_from_page(url)
