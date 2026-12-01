from pygame import Vector2
from Utils import vector2_div, vector2_mult
from EventSystem import EventType, EventBus
from BasicObjects import Transform
from UIObjects import UIScreen
from os import listdir
from math import ceil
from collections.abc import Callable

def __close_game() -> None:
    EventBus.publish_event(EventType.GAME_CLOSE, None)

def __switch_to(screen: UIScreen) -> Callable[[], None]:
    def change() -> None:
        EventBus.publish_event(EventType.UI_SWITCH, screen)
    return change

def __open_main_menu() -> None:
    EventBus.publish_event(EventType.UI_SWITCH, get_start_menu())

def __load_level(level_path: str) -> Callable[[], None]:
    def start_level() -> None:
        EventBus.publish_event(EventType.LEVEL_OPEN, level_path)
    return start_level

def __level_selection() -> UIScreen:
    files: list[str] = list(filter(lambda file: file.endswith(".json"), listdir("Levels")))
    grid: Vector2 = Vector2(5, 3)
    levels_per_page: int = int(grid.x * (grid.y - 1))
    pages_count: int = max(1, ceil(len(files) / levels_per_page))
    button_size: Vector2 = Vector2(0.1, 0.1 / 9 * 16)
    gaps: Vector2 = grid + Vector2(1, 1)
    buttons_area: Vector2 = vector2_mult(button_size, grid)
    gap: Vector2 = vector2_div(Vector2(1, 1) - buttons_area, gaps)
    grid_offset: Vector2 = button_size + gap
    text_size: Vector2 = Vector2(button_size.x, 0) + gap / 2
    pages: list[UIScreen] = []
    def calc_pos(grid_pos: Vector2) -> Vector2:
        return vector2_mult(grid_pos, grid_offset) + gap + button_size / 2

    for page in range(pages_count):
        pages.append(UIScreen())
        for level_number in range(min(levels_per_page, len(files) - page * levels_per_page)):
            level: int = level_number + page * levels_per_page
            grid_pos: Vector2 = Vector2(level_number % grid.x, level_number // grid.x)
            open_pos: Vector2 = calc_pos(grid_pos)
            pages[page].add_button("", Transform(button_size, open_pos), __load_level(files[level]))

            level_name: str = files[level].replace(".json", "")
            text_pos: Vector2 = open_pos + Vector2(0, button_size.y / 2 + gap.y / 4)
            pages[page].add_text(level_name, Transform(text_size, text_pos))
        return_pos: Vector2 = Vector2(0.5, calc_pos(Vector2(0, grid.y - 1)).y)
        pages[page].add_button("", Transform(button_size, return_pos), __open_main_menu)
    if (pages_count > 1):
        for page in range(len(pages)):
            if (page < len(pages) - 1):
                grid_pos: Vector2 = grid - Vector2(1, 1)
                next_pos: Vector2 = calc_pos(grid_pos)
                pages[page].add_button("", Transform(button_size, next_pos), __switch_to(pages[page+1]))
            if (page > 0):
                grid_pos: Vector2 = Vector2(0, grid.y - 1)
                back_pos: Vector2 = calc_pos(grid_pos)
                pages[page].add_button("", Transform(button_size, back_pos), __switch_to(pages[page-1]))
    return pages[0]

def __open_level_selection() -> None:
    EventBus.publish_event(EventType.UI_SWITCH, __level_selection())

def get_start_menu() -> UIScreen:
    start_menu = UIScreen()
    start_menu.add_button("CharBlock.png", Transform(Vector2(0.5, 0.2), Vector2(0.5, 0.3)), __open_level_selection)
    start_menu.add_button("HazardBlock.png", Transform(Vector2(0.5, 0.2), Vector2(0.5, 0.7)), __close_game)
    return start_menu

