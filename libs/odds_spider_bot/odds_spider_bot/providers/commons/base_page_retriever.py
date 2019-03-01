from typing import Any, Dict, Iterator, Optional
import logging

from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.common.proxy import Proxy, ProxyType
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.remote.webdriver import WebDriver as RemoteWebDriver

from odds_spider_bot import settings
from odds_spider_bot.providers.commons.webdriverext import WebDriverExt


LOGGER = logging.getLogger(__name__)


class BasePageRetriever:
    DEFAULT_IMPLICIT_WAIT = 1

    def __init__(
            self,
            use_proxy: Optional[bool] = None,
            proxy: Optional[str] = None,
            browser: str = "firefox"
    ) -> None:
        self._use_proxy = use_proxy
        self._proxy = proxy
        self._webdriverext = None
        self._webdriver = None
        self._browser = browser

    def get_html_pages(self) -> Iterator[Dict[str, Any]]:
        raise NotImplementedError()

    def get_html_page_from_url(self, url: str) -> Iterator[Dict[str, Any]]:
        raise NotImplementedError()

    def _setup_webdriver(self) -> None:
        self._webdriverext = self._create_web_driver()

    def _create_web_driver(self) -> WebDriverExt:
        return getattr(self, "_create_{}_web_driver".format(self._browser))()
        # return self._create_firefox_web_driver()
        # return self._create_chrome_web_driver()

    def _create_firefox_web_driver(self) -> WebDriverExt:
        options = FirefoxOptions()
        options.headless = True

        capabilities = webdriver.DesiredCapabilities.FIREFOX
        if self.use_proxy:
            if self._proxy:
                proxy = Proxy()
                proxy.proxy_type = ProxyType.MANUAL
                proxy.http_proxy = self._proxy
                proxy.ssl_proxy = self._proxy
                proxy.add_to_capabilities(capabilities)
                LOGGER.debug('Setting up proxy : %s', self._proxy)
            else:
                LOGGER.warning('use_proxy=True is set but no proxy provided')

        driver = webdriver.Firefox(
            options=options, desired_capabilities=capabilities
        )
        driver.set_window_size(1920, 1080)  # 1936, 1056)
        driver.implicitly_wait(
            getattr(self, 'implicit_wait', self.DEFAULT_IMPLICIT_WAIT)
        )
        return WebDriverExt(driver)

    def _create_phantomjs_web_driver(self) -> WebDriverExt:
        capabilities = webdriver.DesiredCapabilities.PHANTOMJS
        capabilities["phantomjs.page.settings.userAgent"] = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:65.0) "
            "Gecko/20100101 Firefox/65.0"
        )

        if self.use_proxy:
            if self._proxy:
                proxy = Proxy()
                proxy.proxy_type = ProxyType.MANUAL
                proxy.http_proxy = self._proxy
                proxy.ssl_proxy = self._proxy
                proxy.add_to_capabilities(capabilities)
                LOGGER.debug('Setting up proxy : %s', self._proxy)
            else:
                LOGGER.warning('use_proxy=True is set but no proxy provided')

        driver = webdriver.PhantomJS(desired_capabilities=capabilities)
        driver.set_window_size(1920, 1080)  # 1936, 1056)
        driver.implicitly_wait(
            getattr(self, 'implicit_wait', self.DEFAULT_IMPLICIT_WAIT)
        )
        return WebDriverExt(driver)

    def _create_chrome_web_driver(self) -> WebDriverExt:
        options = ChromeOptions()
        options.headless = True
        options.add_argument('--no-sandbox')

        capabilities = webdriver.DesiredCapabilities.CHROME
        if self.use_proxy:
            if self._proxy:
                proxy = Proxy()
                proxy.proxy_type = ProxyType.MANUAL
                proxy.http_proxy = self._proxy
                proxy.ssl_proxy = self._proxy
                #proxy.add_to_capabilities(capabilities)
                options.add_argument('--proxy-server={}'.format(self._proxy))
                LOGGER.debug('Setting up proxy : %s', self._proxy)
            else:
                LOGGER.warning('use_proxy=True is set but no proxy provided')

        driver = webdriver.Chrome(
            options=options, desired_capabilities=capabilities
        )
        driver.set_window_size(1920, 1080)  # 1936, 1056)
        driver.implicitly_wait(
            getattr(self, 'implicit_wait', self.DEFAULT_IMPLICIT_WAIT)
        )
        return WebDriverExt(driver)

    @property
    def driver(self) -> RemoteWebDriver:
        return self._webdriverext.webdriver

    @property
    def webdriverext(self) -> WebDriverExt:
        return self._webdriverext

    @property
    def use_proxy(self) -> bool:
        return self._use_proxy is True
