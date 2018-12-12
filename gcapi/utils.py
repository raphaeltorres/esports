from datetime import datetime

import pytz
from django.utils import timezone


def get_sgt_time_today_at_0hrs() -> datetime:
    current_dt = timezone.now()
    sgt = pytz.timezone('Asia/Singapore')
    sgt_dt = current_dt.astimezone(tz=sgt)
    sgt_dt = sgt_dt.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )
    return sgt_dt

def get_sgt_time_today_at_0hrs_in_utc() -> datetime:
    return get_sgt_time_today_at_0hrs().astimezone(pytz.utc)
