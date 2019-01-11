from typing import Any, Dict, Iterator
from datetime import datetime


class BaseDataSource:
    def get_competitions(
            self,
            start_dt: datetime,
            end_dt: datetime
    ) -> Iterator[Dict[str, Any]]:
        raise NotImplementedError('Implement get_competitions')
