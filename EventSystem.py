from typing import Any
from dataclasses import dataclass
from enum import Enum, auto

class EventType(Enum):
    POWERED_UP = auto()
    FINISHED = auto()
    UI_SWITCH = auto()
    MAIN_MENU_OPEN = auto()
    LEVEL_OPEN = auto()
    GAME_CLOSE = auto()

@dataclass
class Event:
    type: EventType
    parameter: Any = None

class EventBus:
    __EVENTS: list[Event] = []

    @classmethod
    def publish_event(cls, event_type: EventType, parameter: Any) -> None:
        cls.__EVENTS.append(Event(event_type, parameter))

    @classmethod
    def get_events(cls, types: list[EventType]) -> list[Event]:
        return list(filter(lambda event: event.type in types, cls.__EVENTS))

    @classmethod
    def next(cls) -> None:
        cls.__EVENTS.clear()

