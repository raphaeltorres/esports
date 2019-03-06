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


class Bet365OddsPageRetriever(BasePageRetriever):
    TARGET_BASE_URL = 'https://www.bet365.com'
    TARGET_FIRST_URL = '{}/en'.format(TARGET_BASE_URL)
    MAIN_MARKET_DETAIL_PAGE = 0
    TOURNAMENT_MATCH_LINES_PAGE = 1
    MATCH_MARKETS_PAGE = 2

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)

    def get_html_pages(self) -> Iterator[Dict[str, Any]]:
        with_error = True
        try:
            self._setup_webdriver()
            self.driver.get(self.TARGET_FIRST_URL)
            self._move_to_sports_home()
            self._move_to_esports_list()

            for _ in self._move_to_match_line_detail_page():
                for page_type in self._move_to_match_main_market_detail_page():
                    yield {
                        'type': page_type,
                        'url': self.driver.current_url,
                        'html': self.driver.page_source
                    }
            with_error = False
        finally:
            if self.driver:
                if with_error:
                    self.driver.save_screenshot('/tmp/last_error.png')
                self.driver.quit()

    def get_html_page_from_url(self, url: str) -> Iterator[Dict[str, Any]]:
        if not url or not url.startswith(self.TARGET_BASE_URL):
            return
        try:
            self._setup_webdriver()

            # make sure to go through the home page first
            self.driver.get(self.TARGET_FIRST_URL)
            self._move_to_sports_home()

            self.driver.get(url)

            page_type = None

            match_market_bt_selected = (
                self.webdriverext.get_visible_element_by_xpath(
                    '//div[contains(@class, '
                    '"wl-ScrollableHorizontalNavBar_ButtonContainer")]'
                    '/div[contains(@class, "cl-MarketGroupNavBarButton") '
                    'and contains(@class, '
                    '"cl-MarketGroupNavBarButton_Selected") '
                    'and text()="Match Markets"]'
                )
            )
            if not match_market_bt_selected:
                closed_group_markets = self.driver.find_elements_by_xpath(
                    '//div[contains(@class, "gl-MarketGroup")]'
                    '/div[contains(@class, "gl-MarketGroupButton") '
                    'and not(contains(@class, "gl-MarketGroup_Open"))]'
                )

                for group in closed_group_markets:
                    group.click()
                page_type = self.MATCH_MARKETS_PAGE

            if not page_type:
                page_type = (
                    self.MAIN_MARKET_DETAIL_PAGE
                    if self.webdriverext.is_xpath_exist(
                        '//div[contains(@class, '
                        '"wl-ScrollableHorizontalNavBar_ButtonContainer")]'
                        '/div[contains(@class, "cl-MarketGroupNavBarButton") '
                        'and contains(@class, '
                        '"cl-MarketGroupNavBarButton_Selected") '
                        'and text()="Match Markets"]'
                    ) else None
                )

            if not page_type:
                page_type = (
                    self.TOURNAMENT_MATCH_LINES_PAGE
                    if self.webdriverext.is_xpath_exist(
                        '//div[contains(@class, "gl-MarketGrid")]'
                        '//div[contains(text(), "Match Lines")]'
                    ) else None
                )

            if not page_type:
                raise RuntimeError(
                    'Got a url with an unknown page type: {}'.format(url)
                )

            data = {
                'type': page_type,
                'url': self.driver.current_url,
                'html': self.driver.page_source
            }
            if not data['url']:
                LOGGER.warning('Got an invalid url %s', url)
                return
            if not data['html']:
                LOGGER.warning('Got an invalid html from url %s', url)
                return
            yield data
        finally:
            if self.driver:
                self.driver.quit()

    def _move_to_sports_home(self) -> None:
        elem = self.webdriverext.get_visible_element_by_xpath(
            '//div[@id="dv1"]/a[@title="Sports Betting"]',
            wait=10,
            is_clickable=True
        )
        if not elem:
            msg = 'Unable to get clickable elem to home in landing page'
            LOGGER.error(msg)
            self.webdriverext.create_screenshot()
            raise ValueError(msg)
        elem.click()

    def _move_to_esports_list(self) -> None:
        elem = self.webdriverext.get_visible_element_by_xpath(
            '//div[text()="Esports"]',
            wait=15,
            is_clickable=True
        )
        if not elem:
            msg = 'Unable to get clickable elem for esports page in home page'
            LOGGER.error(msg)
            self.webdriverext.create_screenshot()
            raise ValueError(msg)
        elem.click()

    def _move_to_match_line_detail_page(self):
        lines_xpath = (
            '//div[text()="Lines" and contains(@class,"sm-Market_GroupName")]'
        )
        match_line_xpath = '/../..//div[text()="Match Lines"]'

        self.webdriverext.get_visible_element_by_xpath(lines_xpath, wait=10)

        num_lines = len(self.driver.find_elements_by_xpath(lines_xpath))
        current_url = self.driver.current_url
        for index in range(1, num_lines+1):
            if self.driver.current_url != current_url:
                self.driver.get(current_url)

            current_line_elem_xpath = '({})[{}]'.format(
                lines_xpath, index
            )
            line_elem = self.webdriverext.get_visible_element_by_xpath(
                current_line_elem_xpath, wait=10, is_clickable=True
            )
            if not line_elem:
                LOGGER.warning(
                    'Unable to get clickable line elem: %s',
                    current_line_elem_xpath
                )
                continue
            line_elem.click()

            match_line_elem_xpath = '({})[{}]{}'.format(
                lines_xpath, index, match_line_xpath
            )
            match_line_elem = self.webdriverext.get_visible_element_by_xpath(
                match_line_elem_xpath, wait=10, is_clickable=True
            )
            if not match_line_elem:
                LOGGER.warning(
                    'Unable to find match line element index: %s', index
                )
                continue
            match_line_elem.click()

            yield None

    def _move_to_match_main_market_detail_page(self):
        match_line_bt_elem = self.webdriverext.get_visible_element_by_xpath(
            '//div[contains(@class, "gl-Market_LastInRow")]'
            '/div[text()="Match Lines" and '
            'contains(@class, "cl-RelatedCouponButton")]',
            wait=5,
            is_clickable=True
        )
        if not match_line_bt_elem:
            LOGGER.warning(
                'Unable to get clickable element to go to market detail page '
                'in %s',
                self.driver.current_url
            )
            return

        match_line_bt_elem.click()

        current_url = self.driver.current_url
        match_xpath = (
            '//div[contains(@class, "sl-CouponParticipantGameLineTwoWay")]'
            '/div[contains(@class, "sl-CouponParticipantGameLineTwoWay_Time")]'
            '/../..//div'
            '[contains(@class, "sl-CouponParticipantGameLineTwoWay_NameText")]'
        )
        self.webdriverext.get_visible_element_by_xpath(match_xpath, wait=5)
        num_matches = len(self.driver.find_elements_by_xpath(match_xpath))
        for index in range(1, num_matches+1):
            if current_url != self.driver.current_url:
                self.driver.get(current_url)

            match_home_elem_xpath = '({})[{}]'.format(
                match_xpath, index
            )
            match_home_elem = self.webdriverext.get_visible_element_by_xpath(
                match_home_elem_xpath,
                wait=5,
                is_clickable=True
            )
            if not match_home_elem:
                LOGGER.warning(
                    'Unable to get clickable match home element: %s, %s',
                    match_home_elem, self.driver.current_url
                )
                continue

            match_home_elem.click()

            try:
                match_main_market_bt_elem = self.driver.find_element_by_xpath(
                    '//div[text()="Main Markets"]'
                )
                match_main_market_bt_elem.click()

                # wait until we see the timestamp before yielding
                # to make sure we're already at the main market
                self.webdriverext.get_visible_element_by_xpath(
                    '//div[contains(@class, '
                    '"MarketGroupExtraData_TimeStamp")]',
                    wait=10
                )
                yield self.MAIN_MARKET_DETAIL_PAGE

                yield from self._move_to_match_markets()
            except NoSuchElementException:
                try:
                    match_home_elem = self.driver.find_element_by_xpath(
                        '({})[{}]'.format(
                            match_xpath, index
                        )
                    )
                    yield self.TOURNAMENT_MATCH_LINES_PAGE
                except NoSuchElementException:
                    pass

    def _move_to_tournament_match_lines(self, match_lines):
        elem = self.driver.find_element_by_xpath(
            '//div[text()="Lines"]/../..//div[text()="Match Lines"]'
        )
        elem.click()

    def _get_matches(self):
        return self.driver.find_elements_by_xpath(
            '//div[contains(@class, "sl-CouponParticipantGameLineTwoWay")]'
            '/div[contains(@class, "sl-CouponParticipantGameLineTwoWay_Time")]'
            '/../..'
            '//div[contains(@class, '
            '"sl-CouponParticipantGameLineTwoWay_NameText")]'
        )

    def _move_to_match_markets(self) -> Iterator[int]:
        match_market_bt = self.driver.find_element_by_xpath(
            '//div[contains(@class, '
            '"wl-ScrollableHorizontalNavBar_ButtonContainer")]'
            '/div[contains(@class, "cl-MarketGroupNavBarButton") '
            'and text()="Match Markets"]'
        )
        if not match_market_bt:
            return
        match_market_bt.click()

        match_market_bt_selected = self.driver.find_element_by_xpath(
            '//div[contains(@class, '
            '"wl-ScrollableHorizontalNavBar_ButtonContainer")]'
            '/div[contains(@class, "cl-MarketGroupNavBarButton") '
            'and contains(@class, "cl-MarketGroupNavBarButton_Selected") '
            'and text()="Match Markets"]'
        )
        if not match_market_bt_selected:
            return

        closed_group_markets = self.driver.find_elements_by_xpath(
            '//div[contains(@class, "gl-MarketGroup")]'
            '/div[contains(@class, "gl-MarketGroupButton") '
            'and not(contains(@class, "gl-MarketGroup_Open"))]'
        )

        for group in closed_group_markets:
            group.click()

        time.sleep(1.5)
        yield self.MATCH_MARKETS_PAGE
