from typing import Optional

from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


class WebDriverExt:
    def __init__(self, webdriver: WebDriver) -> None:
        self._webdriver = webdriver

    def is_xpath_exist(self, xpath: str) -> bool:
        try:
            elem = self._webdriver.find_element_by_xpath(xpath)
            return elem is not None
        except NoSuchElementException:
            return False

    def get_element_by_xpath(
            self,
            xpath: str,
            wait: Optional[int] = None,
    ) -> Optional[WebElement]:
        if not wait:
            try:
                return self._webdriver.find_element_by_xpath(xpath)
            except NoSuchElementException:
                return None
        else:
            try:
                return WebDriverWait(self._webdriver, wait).until(
                    EC.presence_of_element_located((By.XPATH, xpath))
                )
            except TimeoutException:
                return None

    def get_visible_element_by_xpath(
            self,
            xpath: str,
            wait: int = 0,
            is_clickable: bool = False
    ) -> Optional[WebElement]:
        try:
            wait = WebDriverWait(self._webdriver, wait)
            element = None
            if is_clickable:
                element = wait.until(
                    EC.element_to_be_clickable((By.XPATH, xpath))
                )
            else:
                element = wait.until(
                    EC.visibility_of_element_located((By.XPATH, xpath))
                )

            if element:
               actions = ActionChains(self._webdriver)
               actions.move_to_element(element).perform()
            return element
        except TimeoutException:
            return None

    @property
    def webdriver(self) -> WebDriver:
        return self._webdriver
