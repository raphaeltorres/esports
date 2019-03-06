from typing import Callable
import logging


LOGGER = logging.getLogger(__name__)


def exception_catcher(func):
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except:
            LOGGER.exception(
                'An error occured while calling %s', func.__name__
            )
        return None
    wrapper.__name__ = '{}.exception_catcher'.format(func.__name__)
    return wrapper
