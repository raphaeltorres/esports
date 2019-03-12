from typing import Any, Dict, Iterator
import logging
import time

from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from odds_spider_bot.providers.commons.base_page_retriever import \
    BasePageRetriever


LOGGER = logging.getLogger(__name__)


class Bet188OddsPageRetriever(BasePageRetriever):
    TARGET_BASE_URL = 'https://www.188bet.com'
    TARGET_FIRST_URL = '{}/en-gb'.format(TARGET_BASE_URL)

    MATCH_BETS_PAGE = 0
    FORBIDDEN_XPATH = '//*[contains(text(), "Error 403: Location Forbidden")]'

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)

    def get_html_pages(self) -> Iterator[Dict[str, Any]]:
        try:
            self._setup_webdriver()
            LOGGER.debug('Loading url: %s', self.TARGET_FIRST_URL)
            self.driver.get(self.TARGET_FIRST_URL)
            LOGGER.debug('Done loading url: %s', self.TARGET_FIRST_URL)

            LOGGER.debug('Checking if we get a forbidden page')
            if self._is_forbidden():
                return

            LOGGER.debug('Moving to esports home...')
            self._move_to_esports_home()
            LOGGER.debug('Done moving to esports home')

            for _ in self._move_to_each_upcoming_bets_page():
                self._switch_to_esports_iframe()
                yield {
                    'type': self.MATCH_BETS_PAGE,
                    'url': self.driver.current_url,
                    'html': self.driver.page_source
                }

        finally:
            if self.driver:
                self.driver.quit()

    def get_html_page_from_url(self, url: str) -> Iterator[Dict[str, Any]]:
        if not url or not url.startswith(self.TARGET_BASE_URL):
            return

        try:
            self._setup_webdriver()
            self.driver.get(url)

            if self._is_forbidden():
                return

            self._move_to_esports_home()

            self._switch_to_esports_iframe()
            yield {
                'type': self.MATCH_BETS_PAGE,
                'url': self.driver.current_url,
                'html': self.driver.page_source
            }
        finally:
            if self.driver:
                self.driver.quit()

    def _move_to_esports_home(self) -> None:
        esports_menu_element = self.webdriverext.get_visible_element_by_xpath(
            '//li[contains(@ng-repeat, "prod in menuProds")]'
            '/a[contains(text(), "eSports")]',
            wait=5,
            is_clickable=True
        )
        if not esports_menu_element:
            self.webdriverext.create_screenshot()
            raise RuntimeError('Unable to find esports in menu bar')
        esports_menu_element.click()

    def _move_to_each_upcoming_bets_page(self) -> Iterator[None]:
        self._switch_to_esports_iframe()

        match_link_xpath = (
            # '//div[contains(@class, "match__row")]'
            # '/div[contains(@class, "match__tournament")]//a'
            '(//app-match-table/app-box)[2]//div[contains(@class, "match")]'
            '/div/div[contains(@class, "match__table")]'
            '//div[contains(@class, "match__row")]'
            '/div[contains(@class, "match__tournament-block")]/a'
        )
        match_bets_xpath = (
            '//div[contains(@class, "ng-trigger")]'
            '//div[contains(@class, "app-box__title") '
            'and contains(text(), "MATCH BETS")]'
        )
        starts_in_xpath = (
            '//div[contains(@class, "matchboard__starts-in-time")]'
        )

        self.webdriverext.get_visible_element_by_xpath(
            match_link_xpath,
            wait=60,
            is_clickable=True
        )

        match_link_list = [
            elem.get_attribute('href') for elem in
            self.driver.find_elements_by_xpath(match_link_xpath)
        ]

        LOGGER.debug('Got match urls: %s', match_link_list)
        for match_url in match_link_list:
            LOGGER.debug('Browsing match url: %s', match_url)
            self.driver.get(match_url)
            self._switch_to_esports_iframe()

            # wait for match bets header
            match_bets_elem = self.webdriverext.get_visible_element_by_xpath(
                match_bets_xpath,
                wait=30
            )
            if not match_bets_elem:
                LOGGER.warning(
                    'Unable to enter match bets page after 30 retries: %s',
                    match_url
                )
                self.webdriverext.create_screenshot()
                continue

            starts_in_elem = self.webdriverext.get_visible_element_by_xpath(
                starts_in_xpath,
                wait=30
            )
            if not starts_in_elem:
                LOGGER.warning(
                    'Unable to locate starts in elem after 30 retries : %s',
                    match_url
                )
                self.webdriverext.create_screenshot()
                continue

            yield None

        if not match_link_list:
            self.webdriverext.create_screenshot()
            LOGGER.warning('Got no match url from the page.')

    def _switch_to_esports_iframe(self) -> None:
        self.driver.switch_to_default_content()
        iframe = self.webdriverext.get_visible_element_by_xpath(
            '//iframe[@name="esportsGame"]',
            wait=60
        )
        if not iframe:
            msg = 'Unable to get embedded iframe element'
            LOGGER.warning(msg)
            raise ValueError(msg)
        self.driver.switch_to_frame(iframe)

    def _is_forbidden(self) -> bool:
        try:
            if self.webdriverext.get_element_by_xpath(
                self.FORBIDDEN_XPATH, wait=1
            ):
                LOGGER.error(
                    'Got a geo forbidden page. '
                    'Are you in an allowed location or using proper proxy?'
                )
                return True
        except NoSuchElementException:
            pass
        return False
