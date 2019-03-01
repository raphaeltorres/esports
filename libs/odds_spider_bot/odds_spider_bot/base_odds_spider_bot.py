from typing import Any, Dict, Iterator, Optional


class BaseOddsSpiderBot:
    def __init__(
            self,
            use_proxy: Optional[bool] = None,
            proxy: Optional[str] = None,
            browser: str = "firefox"
    ) -> None:
        self._use_proxy = use_proxy
        self._proxy = proxy
        self._browser = browser

    def odds(self) -> Iterator[Dict[str, Any]]:
        raise NotImplementedError()

    def odds_from_page(self, url: str) -> Iterator[Dict[str, Any]]:
        raise NotImplementedError()
