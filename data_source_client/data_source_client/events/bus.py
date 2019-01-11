from typing import Any, Callable, Dict, List, Optional, Tuple
import logging
import queue

from marshmallow import ValidationError

from .types import EVENT_SCHEMA_MAP


LOGGER = logging.getLogger(__name__)

REGISTERED_LISTENERS = {}


def register_listener(event_types: List[str]) -> Callable:
    def wrapper_register_listener(
            func: Callable[[str, Dict[str, Any]], None]
    ) -> Callable[[str, Dict[str, Any]], None]:
        for event_type in event_types:
            if event_type not in REGISTERED_LISTENERS:
                REGISTERED_LISTENERS[event_type] = []
            REGISTERED_LISTENERS[event_type].append(func)
        return func
    return wrapper_register_listener


class EventBus:
    def __init__(self) -> None:
        self._events = queue.Queue()
        self._event_listener_map = {}
        self._setup_event_listener_map()
        LOGGER.info(
            'Registered event listeners: %s',
            {
                event: [f.__name__ for f in self._event_listener_map[event]]
                for event in self._event_listener_map
            }
        )


    def on_event(
            self,
            event_type: str,
            event_data: Dict[str, Any]
    ) -> None:
        if event_type not in self._event_listener_map:
            LOGGER.warning(
                'Got %s but no listener registered for it.',
                event_type
            )
            return

        is_valid, validated_data = self._validate_data(event_type, event_data)
        if not is_valid:
            LOGGER.error(
                'Got an invalid data %s: %s',
                event_type, event_data
            )
            return

        self._events.put((event_type, validated_data))

    def consume(
            self,
            num_event: Optional[int] = None,
            timeout: Optional[int] = None
    ) -> None:
        try:
            if num_event:
                for _ in range(num_event):
                    event_type, event_data = self._events.get(timeout=timeout)
                    self._handle_event(event_type, event_data)
            else:
                while True:
                    event_type, event_data = self._events.get(timeout=timeout)
                    LOGGER.info(
                        'Consuming event %s :%s',
                        event_type, event_data
                    )
                    self._handle_event(event_type, event_data)
        except queue.Empty:
            pass

    def _handle_event(
            self,
            event_type: str,
            event_data: Dict[str, Any]
    ) -> None:
        for listener in self._event_listener_map[event_type]:
            listener(event_type, event_data)

    @staticmethod
    def _validate_data(
            event_type: str,
            event_data: Dict[str, Any]
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        if event_type not in EVENT_SCHEMA_MAP:
            LOGGER.warning('Unknown event %s', event_type)
            return False, None

        try:
            result = EVENT_SCHEMA_MAP[event_type](strict=True).load(event_data)
            return True, result.data
        except ValidationError as error:
            LOGGER.warning(
                'Invalid event data: %s | %s', error.messages, event_data
            )
            return False, None

    def _setup_event_listener_map(self):
        for event_type in REGISTERED_LISTENERS:
            for listener in REGISTERED_LISTENERS[event_type]:
                if event_type not in self._event_listener_map:
                    self._event_listener_map[event_type] = []
                self._event_listener_map[event_type].append(
                    self._create_listener_wrapper(listener)
                )

    def _create_listener_wrapper(
            self,
            func: Callable[[str, Dict[str, Any]], None]
    ) -> Callable[[str, Dict[str, Any]], bool]:
        def wrapper(event_type: str, event_data: Dict[str, Any]) -> bool:
            try:
                func(event_type, event_data)
                return True
            except Exception as e:
                LOGGER.exception(
                    'An error occured while calling an event listener'
                )
                return False
        wrapper.__name__ = 'wrapped_{0}'.format(func.__name__)
        return wrapper
