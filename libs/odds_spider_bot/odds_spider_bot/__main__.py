from typing import Any, Dict
from argparse import ArgumentParser
import json
import logging
import os
import sys

from odds_spider_bot import settings
from odds_spider_bot.crawler import Crawler


LOGGER = logging.getLogger(__name__)


def setup_logging() -> None:
    log_level = os.getenv('ESPORTS_SPIDER_LOG_LEVEL', 'DEBUG')
    log_level = getattr(logging, log_level)

    log_format = \
        '%(levelname)s %(asctime)s %(message)s'

    logger = logging.getLogger()
    logging.basicConfig(format=log_format, level=log_level)

    stream_handler = logging.StreamHandler()
    logger.addHandler(stream_handler)


def main():
    setup_logging()
    provider = 'pinnacle'
    use_proxy = False
    browser = "phantomjs"
    if len(sys.argv) > 1:
        provider = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2]:
        use_proxy = bool(int(sys.argv[2]))
    if len(sys.argv) > 3 and sys.argv[3]:
        browser = sys.argv[3]
    crawler = Crawler(
        settings.ESPORTS_USERNAME,
        settings.ESPORTS_PASSWORD,
        settings.ESPORTS_BASE_API_URL,
        browser,
        use_proxy=use_proxy,
        proxy=settings.PROXY
    )
    crawler.crawl(provider)

if __name__ == '__main__':
    main()
