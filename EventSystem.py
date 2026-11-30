from typing import Any
from dataclasses import dataclass
from enum import Enum, auto

class EventType(Enum):
    POWERED_UP = auto()
    FINISHED = auto()
    DIED = auto()
    BUTTON_PRESSED = auto()

@dataclass
class Event:
    type: EventType
    parameter: Any = None

class EventBus:
    __EVENTS: list[Event] = []

    @classmethod
    def publish_event(cls, event: Event) -> None:
        cls.__EVENTS.append(event)

    @classmethod
    def get_events(cls, type: EventType) -> list[Event]:
        return list(filter(lambda event: event.type == type, cls.__EVENTS))

    @classmethod
    def next(cls) -> None:
        cls.__EVENTS.clear()

