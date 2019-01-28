from datetime import datetime
import math
import random
import string


def generate_bet_id(member_id: int, timestamp: datetime) -> str:
    year_tens_value = math.floor((timestamp.year % 100)/10)
    yr1 = string.ascii_uppercase[year_tens_value]
    year_ones_value = timestamp.year % 10
    yr2 = string.ascii_uppercase[year_ones_value]
    mo1 = string.ascii_uppercase[timestamp.month+12]

    day_tens_value = math.floor(timestamp.day/10)
    day_ones_value = timestamp.day % 10
    day1 = string.ascii_uppercase[day_tens_value]
    day2 = string.ascii_uppercase[day_ones_value]

    r_gen = random.SystemRandom()

    return '{yr1}{yr2}{mo1}{day1}{day2}{m_id}{hr}{min:02d}{sec:02d}{r}'.format(
        yr1=yr1, yr2=yr2,
        mo1=mo1,
        day1=day1, day2=day2,
        m_id=member_id,
        hr=string.ascii_uppercase[timestamp.hour],
        min=timestamp.minute,
        sec=timestamp.second,
        r=''.join(r_gen.sample(string.ascii_uppercase, 2))
    )
