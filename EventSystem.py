from enum import Enum, auto
from dataclasses import dataclass
from typing import Any

class EventType(Enum):
    """Enum describing possible events"""
    POWERED_UP = auto()
    FINISHED = auto()
    UI_SWITCH = auto()
    MAIN_MENU_OPEN = auto()
    LEVEL_OPEN = auto()
    GAME_CLOSE = auto()

@dataclass
class Event:
    """Event struct containing type of the event and arbitrary information."""
    type: EventType
    parameter: Any = None

class EventBus:
    """
    Class which is used to pass events around.
    Can have only one instance.
    Raises RuntimeError if more than 1 instance created.
    """
    __EVENTS: list[Event] = []
    __was_created: bool = False

    def __new__(cls) -> EventBus:
        if (cls.__was_created):
            raise RuntimeError("Can't have more than one instance of EventBus.")
        cls.__was_created = True
        return super().__new__(cls)

    @classmethod
    def publish_event(cls, event_type: EventType, parameter: Any) -> None:
        """Publish an event of certain type and with arbitrary information"""
        cls.__EVENTS.append(Event(event_type, parameter))

    @classmethod
    def get_events(cls, types: list[EventType]) -> list[Event]:
        """Get list of events of certain types."""
        return list(filter(lambda event: event.type in types, cls.__EVENTS))

    def clear(cls) -> None:
        """Clear published events."""
        cls.__EVENTS.clear()

