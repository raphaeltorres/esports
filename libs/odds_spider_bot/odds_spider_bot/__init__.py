from .base_odds_spider_bot import BaseOddsSpiderBot
from .providers import PROVIDER_MAP


def create_odds_spiderbot(provider: str) -> BaseOddsSpiderBot:
    if provider not in PROVIDER_MAP:
        raise ValueError(
            'provider must be one of {}'.format(
                [value for _, value in PROVIDER_MAP.items()]
            )
        )
    return PROVIDER_MAP[provider]()
