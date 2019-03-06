from datetime import datetime, timedelta
import logging

from celery import shared_task
from django.conf import settings
from odds_spider_bot.crawler import Crawler

from esports_app.models import Config
from esports_app.utils import (
    get_odds_spider_bot_config_by_url,
    get_odds_spider_bot_config_by_provider,
)

from .utils import exception_catcher


LOGGER = logging.getLogger(__name__)


@shared_task
def spider_bot_crawl_site(provider: str):
    try:
        config = get_odds_spider_bot_config_by_provider(provider)
        crawler = Crawler(
            settings.SPIDER_BOT_ESPORTS_USERNAME,
            settings.SPIDER_BOT_ESPORTS_PASSWORD,
            settings.SPIDER_BOT_ESPORTS_BASE_API_URL,
            use_proxy=config['use_proxy'],
            proxy=settings.SPIDER_BOT_PROXY,
            browser=config['browser']
        )
        crawler.crawl(provider)
    except:
        LOGGER.exception(
            'An exception occured while trying to crawl a site %s', provider
        )


@shared_task
def spider_bot_crawl_url(url: str):
    try:
        config = get_odds_spider_bot_config_by_url(url)
        crawler = Crawler(
            settings.SPIDER_BOT_ESPORTS_USERNAME,
            settings.SPIDER_BOT_ESPORTS_PASSWORD,
            settings.SPIDER_BOT_ESPORTS_BASE_API_URL,
            use_proxy=config['use_proxy'],
            proxy=settings.SPIDER_BOT_PROXY,
            browser=config['browser']
        )
        crawler.crawl_single_page(url)
    except:
        LOGGER.exception(
            'An exception occured while trying to crawla a single url: %s', url
        )
