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
        self.driver.switch_to_default_content()
        self.driver.switch_to_frame(
            self.driver.find_element_by_xpath('//iframe[@name="esportsGame"]')
        )
        match_xpath = (
            '//div[contains(@class, "table-div")]/table/tbody/tr'
            '//a/p[contains(text(), "Starts In:")]'
        )

        self.webdriverext.get_visible_element_by_xpath(
            match_xpath,
            wait=15,
            is_clickable=True
        )

        match_count = 0
        for _ in range(10):
            match_count = len(self.driver.find_elements_by_xpath(match_xpath))
            if match_count != 0:
                break

        esports_url = self.driver.current_url
        for index in range(1, match_count+1):
            if self.driver.current_url != esports_url:
                self.driver.get(esports_url)

            self._switch_to_esports_iframe()

            success = False
            for retry in range(0, 10):
                current_match_elem_xpath = '({})[{}]'.format(
                    match_xpath, index
                )

                match_elem = self.webdriverext.get_visible_element_by_xpath(
                    current_match_elem_xpath,
                    wait=5,
                    is_clickable=True
                )
                if not match_elem:
                    LOGGER.warning(
                        'Unable to find match elem: %s',
                        current_match_elem_xpath
                    )
                    continue
                match_elem.click()

                self._switch_to_esports_iframe()

                # wait for match bets header
                try:
                    self.webdriverext.get_visible_element_by_xpath(
                        '//h3/span[contains(@class, "uppercase") '
                        'and contains(text(), "MATCH BETS")]',
                        wait=5
                    )
                    success = True
                    yield None
                    break
                except NoSuchElementException:
                    LOGGER.debug(
                        'Unable to enter match bets page on %s retries', retry
                    )
                    pass
            if not success:
                LOGGER.warning(
                    'Unable to enter match bets page after 10 retries'
                )

        if match_count == 0:
            self.driver.save_screenshot('/tmp/188bet-match-count-0.png')
            LOGGER.warning('Got no match from the page.')

    def _switch_to_esports_iframe(self) -> None:
        self.driver.switch_to_default_content()
        iframe = self.webdriverext.get_visible_element_by_xpath(
            '//iframe[@name="esportsGame"]',
            wait=10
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
