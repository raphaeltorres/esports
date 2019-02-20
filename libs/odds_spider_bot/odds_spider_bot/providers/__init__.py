from typing import Any, Callable, Dict, Iterator, Optional
import logging

from .bet188 import Bet188OddsSpiderBot
from .bet365 import Bet365OddsSpiderBot
from .pinnacle import PinnacleOddsSpiderBot


LOGGER = logging.getLogger(__name__)


def iterator_wrapper(cls) -> Callable[[Any], Iterator[Dict[str, Any]]]:
    def wrapper(
        proxy: Optional[str] = None, browser: str = "firefox"
    ) -> Iterator[Dict[str, Any]]:
        try:
            yield from cls(proxy=proxy, browser=browser).odds()
        except:
            LOGGER.exception('An error occured while iterating odds')
    return wrapper


SPIDER_MAP = {
    'bet365': Bet365OddsSpiderBot,
    'pinnacle': PinnacleOddsSpiderBot,
    '188bet': Bet188OddsSpiderBot,
}

PROVIDER_MAP = {
    key: iterator_wrapper(value) for key, value in SPIDER_MAP.items()
}


def scrape_page(
        url: str,
        proxy: Optional[str] = None,
        browser: str = "firefox"
) -> Iterator[Dict[str, Any]]:
    for _, bot_class in SPIDER_MAP.items():
        yield from bot_class(proxy=proxy, browser=browser).odds_from_page(url)
