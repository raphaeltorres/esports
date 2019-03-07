from typing import Any, Dict, Iterator
import logging

from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from odds_spider_bot.providers.commons.base_page_retriever import \
    BasePageRetriever


LOGGER = logging.getLogger(__name__)


class GGBetOddsPageRetriever(BasePageRetriever):
    TARGET_BASE_URL = 'https://gg.bet'
    TARGET_FIRST_URL = '{}/en/'.format(TARGET_BASE_URL)

    UPCOMING_GAME_LIST_PAGE = 0
    UPCOMING_GAME_DETAIL_PAGE = 1

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)

    def get_html_pages(self) -> Iterator[Dict[str, Any]]:
        try:
            self._setup_webdriver()
            self.driver.get(self.TARGET_FIRST_URL)

            self._show_all_upcoming_games()
            yield {
                'type': self.UPCOMING_GAME_LIST_PAGE,
                'url': self.driver.current_url,
                'html': self.driver.page_source
            }

            for _ in self._move_to_each_upcoming_games():
                yield {
                    'type': self.UPCOMING_GAME_DETAIL_PAGE,
                    'url': self.driver.current_url,
                    'html': self.driver.page_source
                }
        except Exception as e:
            LOGGER.debug('Got %s in %s', e, self.driver.current_url)
            raise e
        finally:
            if self.driver:
                self.driver.quit()

    def get_html_page_from_url(self, url: str) -> Iterator[Dict[str, Any]]:
        if not url or not url.startswith(self.TARGET_BASE_URL):
            return
        try:
            self._setup_webdriver()
            self.driver.get(url)

            self._show_all_upcoming_games()
            if 'match' in url:
                for _ in self._move_to_each_upcoming_games():
                    yield {
                        'type': self.UPCOMING_GAME_DETAIL_PAGE,
                        'url': self.driver.current_url,
                        'html': self.driver.page_source
                    }
            else:
                self.webdriverext.get_visible_element_by_xpath(
                    '//div[contains(@class, "marketTable__header")]/span',
                    wait=15
                )
                yield {
                    'type': self.UPCOMING_GAME_LIST_PAGE,
                    'url': self.driver.current_url,
                    'html': self.driver.page_source
                }
        finally:
            if self.driver:
                self.driver.quit()

    def _move_to_each_upcoming_games(self) -> Iterator[str]:
        href_xpath = (
            '//div[contains(@class, "__app-DateTime") and '
            'not(contains(text(), "Live"))]/../..'
            '//div[contains(@class, "middlePartMatchRow")]/a'
        )

        visible_xpath_elem = self.webdriverext.get_visible_element_by_xpath(
            href_xpath,
            wait=15,
            is_clickable=True
        )
        if not visible_xpath_elem:
            self.webdriverext.create_screenshot()
            LOGGER.warning('Unable to get visible element: %s', href_xpath)
            return

        LOGGER.debug('Retrieving all hrefs')
        url_link_href_list = [
            elem.get_attribute('href') for elem in
            self.driver.find_elements_by_xpath(href_xpath)
        ]
        for href in url_link_href_list:
            LOGGER.debug('Moving to url: %s', href)
            self.driver.get(href)

            odds_table = self.webdriverext.get_visible_element_by_xpath(
                '//div[contains(@class, "marketTable__header")]',
                wait=5
            )
            if not odds_table:
                LOGGER.warning(
                    'Unable to get market table header in %s', href
                )
                continue
            yield href

        if not url_link_href_list:
            LOGGER.warning('Unable to get url link elem list')
            self.webdriverext.create_screenshot()

    def _show_all_upcoming_games(self) -> None:
        match_xpath = (
            '//div/div[contains(@class, "matchRowContainer__")]'
            '/div[contains(@class, "matchRowContainer__match-row")]'
        )

        # wait for first batch of matches to be visible
        self.webdriverext.get_visible_element_by_xpath(
            match_xpath, wait=15
        )

        current_count = len(self.driver.find_elements_by_xpath(match_xpath))

        try_limit = 5
        try_count = 0
        while try_count < try_limit:
            self.driver.execute_script(
                'window.scrollTo(0, document.body.scrollHeight);'
            )

            new_match = self.webdriverext.get_visible_element_by_xpath(
                '({})[{}]'.format(match_xpath, current_count+1),
                wait=10
            )
            if new_match:
                old_count = current_count
                current_count = len(self.driver.find_elements_by_xpath(
                    match_xpath
                ))
                LOGGER.debug(
                    "increated number of upgaming games: %si -> %s",
                    old_count, current_count
                )
                try_count = 0
            else:
                try_count += 1
                LOGGER.debug(
                    "Unable to get new match for upcoming games"
                )

        if try_limit == try_count:
            LOGGER.debug('Done showing all upcoming games: %s', current_count)
