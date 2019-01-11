from typing import Any, Callable, Dict
import logging

from data_source_client.events.bus import EventBus


LOGGER = logging.getLogger(__name__)
REGISTERED_SOURCES = []


def register_source(
        func: Callable[[EventBus], None]
) -> Callable[[EventBus], None]:
    REGISTERED_SOURCES.append(func)
    return func


def run_sources(event_bus: EventBus) -> None:
    for source in REGISTERED_SOURCES:
        try:
            source(event_bus)
        except Exception:
            LOGGER.exception('An error occured after running a source')
