import logging

from data_source_client.events.bus import EventBus
from data_source_client.events.types import SOURCE_COMPETITION_CREATED
from data_source_client.data_source import run_sources


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(levelname)s %(asctime)s %(module)s: %(message)s'
    )


def main():
    setup_logging()
    event_bus = EventBus()

    data = {
        'name': 'test-name',
        'source_id': None,
        'start_date': 'test'
    }
    event_bus.on_event(SOURCE_COMPETITION_CREATED, data)

    while True:
        event_bus.consume(None, timeout=1)
        run_sources(event_bus)


if __name__ == '__main__':
    main()
