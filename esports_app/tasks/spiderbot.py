from datetime import datetime, timedelta
import logging

from celery import shared_task
from django.conf import settings
from odds_spider_bot.crawler import Crawler

from esports_app.models import Config


LOGGER = logging.getLogger(__name__)


@shared_task
def spider_bot_crawl_site(provider: str):
    crawler = Crawler(
        settings.SPIDER_BOT_ESPORTS_USERNAME,
        settings.SPIDER_BOT_ESPORTS_PASSWORD,
        settings.SPIDER_BOT_ESPORTS_BASE_API_URL,
        Config.get_value_string("odds_spider_bot_browser", "firefox")
    )
    crawler.crawl(provider, proxy=settings.SPIDER_BOT_PROXY)


@shared_task
def spider_bot_crawl_url(url: str):
    crawler = Crawler(
        settings.SPIDER_BOT_ESPORTS_USERNAME,
        settings.SPIDER_BOT_ESPORTS_PASSWORD,
        settings.SPIDER_BOT_ESPORTS_BASE_API_URL,
        Config.get_value_string("odds_spider_bot_browser", "firefox")
    )
    crawler.crawl_single_page(url, proxy=settings.SPIDER_BOT_PROXY)
