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


class PinnacleOddsPageRetriever(BasePageRetriever):
    TARGET_BASE_URL = 'https://www.pinnacle.com'
    TARGET_FIRST_URL = '{}/en/'.format(TARGET_BASE_URL)

    MATCH_RESULT_PAGE = 0
    TEAM_TOTALS_PAGE = 1
    MAP_PAGE = 2

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)

    def get_html_pages(self) -> Iterator[Dict[str, Any]]:
        try:
            self._setup_webdriver()
            LOGGER.debug(
                'Loading url: {}...'.format(self.TARGET_FIRST_URL)
            )
            self.driver.get(self.TARGET_FIRST_URL)
            LOGGER.debug(
                'Finished loading url: {}'.format(self.driver.current_url)
            )
            self._expand_esports_accordion()

            for game in self._expand_each_esports_game_accordion():
                for _ in self._click_each_tournaments(game):
                    for _ in self._click_each_market():
                        yield {
                            'type': self.MATCH_RESULT_PAGE,
                            'url': self.driver.current_url,
                            'html': self.driver.page_source
                        }
        except Exception as e:
            LOGGER.debug('Got %s in %s', e, self.driver.current_url)
            raise e
        finally:
            LOGGER.debug('Cleaning up & closing browser...')
            if self.driver:
                self.driver.quit()
            LOGGER.debug('Done cleaning up & closing browser')

    def get_html_page_from_url(self, url: str) -> Iterator[Dict[str, Any]]:
        if not url or not url.startswith(self.TARGET_BASE_URL):
            return
        try:
            self._setup_webdriver()
            LOGGER.debug('Loading url: {}...'.format(url))
            self.driver.get(url)
            LOGGER.debug('Loaded url: {}...'.format(url))

            for _ in self._click_each_market():
                LOGGER.debug('yielding: {}...'.format(self.driver.current_url))
                yield {
                    'type': self.MATCH_RESULT_PAGE,
                    'url': self.driver.current_url,
                    'html': self.driver.page_source
                }
        finally:
            LOGGER.debug('Cleaning up & closing browser...')
            if self.driver:
                self.driver.quit()
            LOGGER.debug('Done cleaning up & closing browser')

    def _expand_esports_accordion(self) -> None:
        LOGGER.debug('Locating esports accordion...')
        esports_bt = self.webdriverext.get_visible_element_by_xpath(
            '//ul/li/span[contains(text(), "Match Odds") and '
            'contains(@class, "text")]/..//li'
            '/span[contains(text(), "eSports") and contains(@class, "text")]'
            '/span[contains(@class, "sport-icon") and @title="eSports"]/..',
            wait=15,
            is_clickable=True
        )
        if not esports_bt:
            msg = 'Unable to get clickable element for esports accordion'
            LOGGER.error(msg)
            self.webdriverext.create_screenshot()
            raise ValueError(msg)
        LOGGER.debug('Located esports accordion')
        esports_bt.click()
        LOGGER.debug('Clicked on esports accordion to expand it')

    def _expand_each_esports_game_accordion(self) -> Iterator[str]:
        game_accordion_xpath = (
            '//ul/li/span[contains(text(), "Match Odds") '
            'and contains(@class, "text")]/..//li'
            '/span[contains(@class, "text") '
            'and contains(text(), "eSports")]/..//li'
            '/span[contains(@class, "text")]'
            '/span[contains(@class, "trigger")]/..'
        )

        LOGGER.debug('Locating game accordions...')
        # Make sure that game accordions are already interactable
        # before counting and iterating over them
        self.webdriverext.get_visible_element_by_xpath(
            game_accordion_xpath,
            wait=5,
            is_clickable=True
        )

        game_accordion_bt_count = len(self.driver.find_elements_by_xpath(
            game_accordion_xpath
        ))
        LOGGER.debug('Located game accordions: %s', game_accordion_bt_count)

        for index in range(1, game_accordion_bt_count+1):
            LOGGER.debug('Locating game accordion index: %s', index)
            game_accordion_bt = self.webdriverext.get_visible_element_by_xpath(
                '({})[{}]'.format(
                    game_accordion_xpath,
                    index
                ),
                wait=5,
                is_clickable=True
            )
            if not game_accordion_bt:
                LOGGER.error(
                    'Unable to get clickable element for game accordion btn: '
                    '%s',
                    index
                )
                continue

            LOGGER.debug('Located game accordion index: %s', index)
            game_accordion_bt.click()  # open accordion

            yield game_accordion_bt.text

            LOGGER.debug('Locating game accordion for close index: %s', index)
            game_accordion_bt = self.webdriverext.get_visible_element_by_xpath(
                '({})[{}]'.format(
                    game_accordion_xpath,
                    index
                ),
                wait=5,
                is_clickable=True
            )
            if not game_accordion_bt:
                LOGGER.error(
                    'Unable to close accordion because unable to get '
                    'clickable element for game accordion btn: %s',
                    index
                )
                continue
            LOGGER.debug('Located game accordion for close index: %s', index)
            game_accordion_bt.click()  # close accordion

    def _click_each_tournaments(self, game: str) -> Iterator[str]:
        LOGGER.debug('Locating game tournament accordion: %s', game)
        tournament_elem_xpath = (
            '//ul/li/span[contains(text(), "Match Odds") '
            'and contains(@class, "text")]/..//li'
            '/span[contains(@class, "text") '
            'and contains(text(), "eSports")]/..//li'
            '/span[contains(text(), "{0}")]/../ul/li'
            '/a[contains(@class, "text")]'
        ).format(game)
        tournament_h1_elem_xpath = (
            '//div[contains(@class, "main-placeholder")]'
            '/div/div/div/h1[contains(text(), "{}")]'
        )

        tournament_elem_count = len(self.driver.find_elements_by_xpath(
            tournament_elem_xpath
        ))
        LOGGER.debug(
            'Located game tournament accordion: %s, %s',
            game, tournament_elem_count
        )

        for index in range(1, tournament_elem_count+1):
            LOGGER.debug('Locating game tournament accordion index: %s', index)
            current_tournament_elem_xpath = '({0})[{1}]'.format(
                tournament_elem_xpath, index
            )
            tournament_elem = self.webdriverext.get_visible_element_by_xpath(
                current_tournament_elem_xpath,
                wait=10,
                is_clickable=True
            )
            if not tournament_elem:
                LOGGER.warning(
                    'Unable to get visible tournament element %s, %s',
                    index, current_tournament_elem_xpath
                )
                self.webdriverext.create_screenshot()
                continue
            tournament_name = tournament_elem.text
            LOGGER.debug('Located game tournament accordion index: %s', index)
            tournament_elem.click()

            LOGGER.debug('Locating game tournament table: %s', tournament_name)
            # wait for tournament name to be displayed as table title
            tournament_elem = self.webdriverext.get_visible_element_by_xpath(
                tournament_h1_elem_xpath.format(tournament_name),
                wait=10
            )
            if not tournament_elem:
                LOGGER.warning(
                    'Unable to get visible main table tournament element %s',
                    index
                )
                self.webdriverext.create_screenshot()
                continue

            LOGGER.debug('Located game tournament table: %s', tournament_name)
            yield tournament_name

    def _click_each_market(self) -> Iterator[str]:
        market_bt_xpath = (
            '//div/*[contains(@class, "sport-title")]/..'
            '/div[contains(@class, "tabs")]/ul[contains(@class, "tab-index")]'
            '/li/a/span/..'
        )
        market_bt_count = len(self.driver.find_elements_by_xpath(
            market_bt_xpath
        ))

        for index in range(1, market_bt_count+1):
            LOGGER.debug('Locating visible market index: %s', index)
            target_market_bt_xpath = '({0})[{1}]'.format(
                market_bt_xpath, index
            )
            market_bt = self.webdriverext.get_visible_element_by_xpath(
                target_market_bt_xpath,
                wait=5,
                is_clickable=True
            )
            if not market_bt:
                LOGGER.warning('Unable to get visible market index: %s', index)
                continue
            market_bt.click()

            if self.webdriverext.get_visible_element_by_xpath(
                '//div[not(contains(@class, "ng-hide"))]'
                '/div[contains(@class, "tabs")]/..'
                '/div[contains(@class, "error-message-container") and '
                'not(contains(@class, "ng-hide"))]',
                wait=2
            ):
                LOGGER.warning(
                    'Got an error message in: %s', target_market_bt_xpath
                )
                continue

            market_active_xpath = (
                '{}/parent::*[contains(@class, "active")]'
            ).format(
                target_market_bt_xpath
            )
            if not self.webdriverext.get_visible_element_by_xpath(
                market_active_xpath,
                wait=30
            ):
                LOGGER.warning(
                    'Unable to select market: %s, %s',
                    market_active_xpath, self.driver.current_url
                )
                self.webdriverext.create_screenshot()
                continue

            yield market_bt.text
