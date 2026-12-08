import pygame
from pygame import Vector2
from Utils import vector2_mult, round_vector2, abs_vector2, clamp
from os import path
from dataclasses import dataclass
from abc import ABC, abstractmethod

class Config:
    """Class containing settings' values"""
    FIXED_DT: float = 1 / 50
    MAX_DT: float = 1 / 20
    MAX_FPS: int = 1000
    screen_size: Vector2 = Vector2(1920, 1080)

class Frame:
    """
    Class which contains and manipulates frame data: screen resolution, delta time (time between start of frames), etc.
    Only 1 instance can be created.
    Raises RuntimeError if more than 1 instance is created.
    """
    __dt: float = 0
    __fixed_steps: float = 0
    __SCREEN: pygame.Surface = None
    __CLOCK: pygame.Clock = None
    __RENDER_GROUPS: list[pygame.sprite.Group] = []
    __was_created: bool = False

    def __new__(cls) -> Frame:
        if (cls.__was_created):
            raise RuntimeError("Can't have more than 1 instance of Frame.")
        cls.__was_created = True
        return super().__new__(cls)

    def __init__(self) -> None:
        screen_flags = pygame.FULLSCREEN | pygame.SCALED
        Frame.__SCREEN = pygame.display.set_mode(Config.screen_size, screen_flags)
        Frame.__CLOCK = pygame.time.Clock()

    @classmethod
    def dt(cls) -> float:
        return cls.__dt

    @classmethod
    def FIXED_DT(cls) -> float:
        return Config.FIXED_DT

    @classmethod
    def fixed_steps(cls) -> float:
        return cls.__fixed_steps

    @classmethod
    def screen_size(cls) -> Vector2:
        return Vector2(cls.__SCREEN.size)

    def next(self) -> None:
        """Updates delta time and fixed_steps. Should be called at the end of the frame."""
        Frame.__fixed_steps -= int(Frame.__fixed_steps)
        Frame.__dt = clamp(Frame.__CLOCK.tick(Config.MAX_FPS) / 1000, 0, Config.MAX_DT)
        Frame.__fixed_steps += Frame.__dt / Config.FIXED_DT

    def render(self) -> None:
        """Draws sprite groups."""
        self.__SCREEN.fill("#333333")
        for render_group in self.__RENDER_GROUPS:
            render_group.draw(self.__SCREEN)
        pygame.display.flip()

    def add_sprite_group(self, group: pygame.sprite.Group) -> None:
        """
        Tries to add sprite group which will be drawn in render function.
        If it was added already, function does nothing.
        """
        if (group not in self.__RENDER_GROUPS):
            self.__RENDER_GROUPS.append(group)

    def remove_sprite_group(self, group: pygame.sprite.Group) -> None:
        """
        Tries to removes sprite group from rendered groups.
        If it wasn't added before, function does nothing.
        """
        if (group in self.__RENDER_GROUPS):
            self.__RENDER_GROUPS.remove(group)

    def clear_sprite_group(self) -> None:
        """Removes all sprite groups from rendered groups"""
        self.__RENDER_GROUPS.clear()

class BasicSprite(pygame.sprite.Sprite):
    """The simplest object which can be drawn and moved on the screen."""
    def __init__(self, sprite_path: str | None, transform: Transform) -> None:
        super().__init__()
        self.__transform: Transform = transform
        self._load_image(sprite_path)

    @property
    def size(self) -> Vector2:
        return self.__transform.size

    @property
    def pos(self) -> Vector2:
        return self.__transform.pos

    @property
    def edge_offset(self) -> Vector2:
        return self.size / 2

    @property
    def topleft(self) -> Vector2:
        return self.pos - self.edge_offset

    @property
    def botright(self) -> Vector2:
        return self.pos + self.edge_offset

    def _set_center(self, pos: Vector2) -> None:
        """Centers sprite's image on the certain point."""
        assert self.rect != None
        pos: Vector2 = round_vector2(vector2_mult(pos, Frame.screen_size()))
        self.rect = self.rect.move_to(center=pos)

    def _move_to(self, new_pos: Vector2) -> None:
        """Sets sprite's pos on the certain point."""
        self.__transform.pos = new_pos
        self._set_center(self.pos)

    def _move_by(self, offset: Vector2) -> None:
        """Shifts sprite's pos by the certain offset."""
        self._move_to(self.pos + offset)

    def __rescale(self) -> None:
        """Scales image's size to a screen resolution."""
        assert self.image != None
        size: Vector2 = round_vector2(vector2_mult(self.size, Frame.screen_size()))
        self.image = pygame.transform.scale(self.image, size)
        self.rect = self.image.get_rect()
        self._set_center(self.pos)

    def _set_size(self, new_size: Vector2) -> None:
        """Sets sprite's size."""
        self.__transform.size = new_size
        self.__rescale()

    def _set_image(self, image: pygame.Surface) -> None:
        """Sets sprite's image."""
        self.image = image
        self.__rescale()

    def _load_image(self, sprite_path: str | None) -> None:
        """
        Tries to load an image from file and set it as sprite's image.
        If the file can't be loaded, it fills sprite's image with black colour.
        If sprite_path is None, it sets sprite's image fully transparent.
        """
        img: pygame.Surface = None
        try:
            if (sprite_path != None):
                img = pygame.image.load(path.join("Assets", sprite_path))
            else:
                img = pygame.Surface(Vector2(0, 0), pygame.SRCALPHA)
                img.fill((0, 0, 0, 0))
        except (pygame.error, FileNotFoundError):
            img = pygame.Surface(Vector2(0, 0))
            img.fill("black")
        self._set_image(img)

    def overlap(self, other: type[BasicSprite]) -> bool:
        """Checks if two BasicSprites overlap."""
        dist: Vector2 = abs_vector2(self.pos - other.pos)
        min_dist: Vector2 = self.edge_offset + other.edge_offset
        return dist.x < min_dist.x and dist.y < min_dist.y

    def update(self) -> None:
        """Contains sprite's logic which should be called every frame."""
        pass

    def fixed_update(self) -> None:
        """Contain sprite's logic which should be called every FIXED_DT seconds."""
        pass

@dataclass
class Transform:
    """Struct for size and position."""
    size: Vector2
    pos: Vector2

class InterpolationSystem:
    """System which can be used for position interpolation."""
    def __init__(self, pos: Vector2) -> None:
        self.__last_pos: Vector2 = pos

    def update_last_pos(self, pos: Vector2) -> None:
        """Saves last position"""
        self.__last_pos: Vector2 = pos

    def interpolate_pos(self, pos: Vector2) -> Vector2:
        """Interpolates position between last position and current one depending on fixed_steps."""
        step: Vector2 = pos - self.__last_pos
        fixed_steps: float = Frame.fixed_steps()
        progress: float = fixed_steps - int(fixed_steps)
        return self.__last_pos + step * progress

class Interpolatable(ABC):
    """Interface for objects whose position can be interpolated."""
    @abstractmethod
    def interpolate_sprite_pos(self) -> None:
        pass
