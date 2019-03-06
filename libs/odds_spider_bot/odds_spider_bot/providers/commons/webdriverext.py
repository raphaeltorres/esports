from typing import Optional
import datetime
import logging
import os

from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


LOGGER = logging.getLogger(__name__)


class WebDriverExt:
    SCREENSHOT_PATH = '/tmp/esports-crawl-screenshots/'

    def __init__(self, webdriver: WebDriver) -> None:
        self._webdriver = webdriver

    def is_xpath_exist(self, xpath: str) -> bool:
        try:
            elem = self._webdriver.find_element_by_xpath(xpath)
            return elem is not None
        except NoSuchElementException as exception:
            LOGGER.info(
                'NoSuchElementException while checking element: %s, %s',
                xpath, exception
            )
            return False

    def get_element_by_xpath(
            self,
            xpath: str,
            wait: Optional[int] = None,
    ) -> Optional[WebElement]:
        if not wait:
            try:
                return self._webdriver.find_element_by_xpath(xpath)
            except NoSuchElementException as exception:
                LOGGER.info(
                    'NoSuchElementException while locating element: %s, %s',
                    xpath, exception
                )
                return None
        else:
            try:
                return WebDriverWait(self._webdriver, wait).until(
                    EC.presence_of_element_located((By.XPATH, xpath))
                )
            except TimeoutException as exception:
                LOGGER.info(
                    'Timeout exception while waiting to locate element %s, %s',
                    xpath, exception
                )
                return None

    def get_visible_element_by_xpath(
            self,
            xpath: str,
            wait: int = 0,
            is_clickable: bool = False
    ) -> Optional[WebElement]:
        try:
            driver_wait = WebDriverWait(self._webdriver, wait)
            element = None
            if is_clickable:
                element = driver_wait.until(
                    EC.element_to_be_clickable((By.XPATH, xpath))
                )
            else:
                element = driver_wait.until(
                    EC.visibility_of_element_located((By.XPATH, xpath))
                )

            if element:
                actions = ActionChains(self._webdriver)
                actions.move_to_element(element).perform()
            return element
        except TimeoutException as exception:
            LOGGER.info(
                'Timeout exception while locating visible element: %s, %s',
                xpath, exception
            )
            return None

    @property
    def webdriver(self) -> WebDriver:
        return self._webdriver

    def create_screenshot(self) -> None:
        os.makedirs(self.SCREENSHOT_PATH, exist_ok=True)
        now = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        self._webdriver.save_screenshot(
            '{}{}.png'.format(self.SCREENSHOT_PATH, now)
        )
