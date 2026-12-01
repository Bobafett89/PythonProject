import pygame
from pygame import Vector2
from EventSystem import EventType, Event, EventBus
from BasicObjects import Frame
from UIObjects import UIScreen
from LevelObjects import Level, LevelState
from StartingMenu import get_start_menu
from os import path
from json import loads, decoder
from enum import Enum, auto
from typing import Any, TextIO
from collections.abc import Callable

class Action(Enum):
    WAIT = auto()
    SWITCH_UI = auto()
    OPEN_LEVEL = auto()
    CLOSE_LEVEL = auto()
    CLOSE_GAME = auto()

class Command:
    def __init__(self, command: Action, parameter: str | None):
        self.action: Action = command
        self.parameter: Any = parameter

    @property
    def value(self):
        return self.action.value

    @staticmethod
    def wait() -> Command:
        return Command(Action.WAIT, None)

    @staticmethod
    def open_menu() -> Command:
        return Command(Action.OPEN_MENU, None)

    @staticmethod
    def switch_ui(screen: UIScreen) -> Command:
        return Command(Action.SWITCH_UI, screen)

    @staticmethod
    def open_level(level_name: str) -> Command:
        return Command(Action.OPEN_LEVEL, level_name)

    @staticmethod
    def close_level() -> Command:
        return Command(Action.CLOSE_LEVEL, None)

    @staticmethod
    def close_game() -> Command:
        return Command(Action.CLOSE_GAME, None)

def parse_level_file(level_name: str) -> Level:
    level_name: str = path.join("Levels", level_name)
    try:
        level_file: TextIO = open(level_name)
    except FileNotFoundError:
        raise RuntimeError("File doesn't exist")
    else:
        json_str: str = level_file.read()
        level_file.close()
        try:
            level_structure: dict[str, Any] = loads(json_str)
        except decoder.JSONDecodeError:
            raise RuntimeError("Json has wrong formating")
        else:
            try:
                generator: Callable[[Level], None] = Level.parse_level(level_structure)
            except RuntimeError:
                raise RuntimeError("Json has wrong structure")
            else:
                return Level(generator, Vector2(level_structure["tilemap_size"]))

def set_command(old_command: Command, new_command: Command) -> None:
    if (new_command.value > old_command.value):
        old_command.action = new_command.action
        old_command.parameter = new_command.parameter

def handle_button_events(old_command: Command) -> None:
    button_events: list[Event] = EventBus.get_events([EventType.UI_SWITCH, EventType.LEVEL_OPEN,
                                                      EventType.GAME_CLOSE, EventType.MAIN_MENU_OPEN])
    for event in button_events:
        match (event.type):
            case EventType.UI_SWITCH:
                set_command(old_command, Command.switch_ui(event.parameter))
            case EventType.LEVEL_OPEN:
                set_command(old_command, Command.open_level(event.parameter))
            case EventType.GAME_CLOSE:
                set_command(old_command, Command.close_game())
            case EventType.MAIN_MENU_OPEN:
                set_command(old_command, Command.open_menu())

pygame.init()

Frame = Frame()
active: bool = True
start_ui: UIScreen = get_start_menu()
current_ui: UIScreen | None = start_ui
active_level: Level | None = None
next_command: Command = Command.wait()
Frame.add_sprite_group(current_ui.SPRITES)

while active:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            set_command(next_command, Command.close_game())
        if event.type == pygame.KEYDOWN:
            keys = pygame.key.get_pressed()
            if (keys[pygame.K_ESCAPE]):
                set_command(next_command, Command.close_level())
            if (keys[pygame.K_END]):
                set_command(next_command, Command.close_game())

    if (current_ui != None):
        current_ui.press_buttons()
        handle_button_events(next_command)

    if (active_level != None):
        active_level.logic(int(Frame.fixed_steps()))
        if (active_level.state == LevelState.FINISHED):
            set_command(next_command, Command.close_level())

    match next_command.action:
        case Action.WAIT:
            pass
        case Action.SWITCH_UI:
            Frame.remove_sprite_group(current_ui.SPRITES)
            current_ui = next_command.parameter
            Frame.add_sprite_group(current_ui.SPRITES)
        case Action.OPEN_LEVEL:
            try:
                level = parse_level_file(next_command.parameter)
            except RuntimeError:
                pass
            else:
                Frame.clear_sprite_group()
                active_level = level
                Frame.add_sprite_group(active_level.SPRITES)
        case Action.CLOSE_LEVEL:
            Frame.clear_sprite_group()
            active_level = None
            current_ui = start_ui
            Frame.add_sprite_group(current_ui.SPRITES)
        case Action.CLOSE_GAME:
            active = False
    next_command = Command.wait()
    EventBus.clear()
    Frame.render()
    Frame.next()

pygame.quit()
