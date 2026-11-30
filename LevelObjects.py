import pygame
from pygame import Vector2
from BasicObjects import BasicSprite, Transform, InterpolationSystem, Interpolatable, Frame
from EventSystem import EventType, Event, EventBus
from Utils import in_rect, direction, trunc_vector2, vector2_div, vector2_mult, abs_vector2, Interval
from math import ceil
from collections.abc import Callable
from typing import Any
from enum import Enum, auto
from dataclasses import dataclass

class LevelState(Enum):
    BUILDING = auto(),
    RUNNING = auto(),
    RESETTING = auto(),
    FINISHED = auto()
    
class Level:
    __DEF_TILEMAP_LAYERS: list[str] = ["ground", "hazard"]

    def __init__(self, generator: Callable[[Level], None], tilemap_size: Vector2) -> None:
        self.__SPRITES: pygame.sprite.Group = pygame.sprite.Group()
        self.__GENERATOR: Callable[[Level], None] = generator
        self.__TILEMAP: Tilemap = Tilemap(tilemap_size, self.__SPRITES)
        self.__OBJECTS: list[type[BasicSprite]] = []
        self.__INTERPOLATED: list[Interpolatable] = []
        self.__PLAYER: Player = None
        self.__state: LevelState = LevelState.BUILDING
        self.__build_level()

    @property
    def SPRITES(self) -> pygame.sprite.Group:
        return self.__SPRITES

    @property
    def state(self) -> LevelState:
        return self.__state

    @classmethod
    def parse_level(cls, level_struct: dict[str, Any]) -> Callable[[Level], None]:
        def has_keys(keys: list[str] | str, where: dict[str, Any], type: type | tuple[type, ...]) -> bool:
            has: bool = None
            if (isinstance(keys, str)):
                has = keys in where and isinstance(where[keys], type)
            else:
                has = True
                for key in keys:
                    if (not (key in where and isinstance(where[key], type))):
                        has = False
                        break
            return has

        def has_sprite(where: dict[str, Any]):
            return has_keys("spr", where, str)

        def validate_list(arr: list[Any], size: int, type: type | tuple[type, ...]) -> bool:
            valid: bool = False
            if (len(arr) == size or size == 0):
                valid = True
                for element in arr:
                    if (not isinstance(element, type)):
                        valid = False
                        break
            return valid

        def validate_point(pos: list[Any], is_int: bool = False) -> bool:
            pos_type: type | tuple[type, ...] = None
            if (is_int):
                pos_type = int
            else:
                pos_type = (int, float)
            return validate_list(pos, 2, pos_type)

        def validate_poses(poses: list[Any], is_int: bool = False, include_lines: bool = False) -> bool:
            valid: bool = validate_list(poses, 0, list)
            if (valid):
                for pos in poses:
                    valid_point: bool = validate_point(pos, is_int)
                    valid_line: bool = include_lines and validate_list(pos, 2, list) and validate_point(pos[0], is_int) and validate_point(pos[1], is_int)
                    if (not (valid_point or valid_line)):
                        valid = False
                        break
            return valid

        def has_valid_pos(where: dict[str, Any]) -> bool:
            return has_keys("pos", where, list) and validate_point(where["pos"])

        def has_valid_poses(where: dict[str, Any]) -> bool:
            return has_keys("pos", where, list) and validate_poses(where["pos"])

        def has_valid_size(where: dict[str, Any]) -> bool:
            return has_keys("size", where, list) and validate_point(where["size"])

        def validate_tilemap(tilemap: list[Any]) -> bool:
            valid_tilemap: bool = True
            for tile in tilemap:
                valid_sprite: bool = has_sprite(tile)
                valid_pos: bool = has_keys("pos", tile, list) and validate_poses(tile["pos"], True, True)
                valid_tilemap = valid_sprite and valid_pos
                if (not valid_tilemap):
                    break
            return valid_tilemap

        def generator(level: Level) -> None:
            def point_to_vector(point: list[float | int]) -> Vector2:
                return Vector2(point[0], point[1])

            def build_tilemap(tilemap: list[dict[str, Any]], add_tile: Callable[[str, Vector2], None]) -> None:
                for tile in tilemap:
                    for pos in tile["pos"]:
                        if (isinstance(pos[0], list)):
                            first_pos: Vector2 = point_to_vector(pos[0])
                            second_pos: Vector2 = point_to_vector(pos[1])
                            leftop: Vector2 = Vector2(min(first_pos.x, second_pos.x), min(first_pos.y, second_pos.y))
                            botright: Vector2 = Vector2(max(first_pos.x, second_pos.x), max(first_pos.y, second_pos.y))
                            size: Vector2 = botright - leftop + Vector2(1, 1)
                            for i in range(int(size.x)):
                                for j in range(int(size.y)):
                                    offset = Vector2(i, j)
                                    add_tile(tile["spr"], leftop + offset)
                        else:
                            tile_pos: Vector2 = point_to_vector(pos)
                            add_tile(tile["spr"], tile_pos)

            level_size: Vector2 = point_to_vector(level_struct["level_size"])
            def to_screen_vector(level_vector: Vector2) -> Vector2:
                return vector2_div(level_vector, level_size)

            player: dict[str, Any] = level_struct["player"]
            jump: dict[str, Any] = player["jump"]
            dash: dict[str, Any] = player["dash"]
            ground: dict[str, Any] = level_struct["tiles"]["grnd"]
            hazard: dict[str, Any] = level_struct["tiles"]["hzrd"]
            finishes: dict[str, Any] = level_struct["finishes"]
            static_items: dict[str, Any] = level_struct["items"]["stc"]
            moving_items: dict[str, Any] = level_struct["items"]["mov"]

            player_pos: Vector2 = to_screen_vector(point_to_vector(player["pos"]))
            player_size: Vector2 = to_screen_vector(point_to_vector(player["size"]))
            jump: JumpParams = JumpParams(jump["dist"] / level_size.x, jump["height"] / level_size.y, jump["time"])
            dash: DashParams = DashParams(dash["dist"] / level_size.x, dash["time"])
            level.add_player(player["spr"], Transform(player_size, player_pos), jump, dash)

            for finish in finishes:
                for pos in finish["pos"]:
                    finish_pos: Vector2 = to_screen_vector(point_to_vector(pos))
                    finish_size: Vector2 = to_screen_vector(point_to_vector(finish["size"]))
                    level.add_finish(finish["spr"], Transform(finish_size, finish_pos))

            build_tilemap(ground, level.add_ground_tile)

            build_tilemap(hazard, level.add_hazard_tile)

            for item in static_items:
                for pos in item["pos"]:
                    item_size: Vector2 = to_screen_vector(point_to_vector(item["size"]))
                    item_pos: Vector2 = to_screen_vector(point_to_vector(pos))
                    item_diff: PlayerDiff = PlayerDiff(item["diff"][0], item["diff"][1], item["diff"][2], item["diff"][3])
                    level.add_static_item(item["spr"], Transform(item_size, item_pos), item_diff)

            for item in moving_items:
                for i in range(len(item["pos"])):
                    item_size: Vector2 = to_screen_vector(point_to_vector(item["size"]))
                    item_pos: Vector2 = to_screen_vector(point_to_vector(item["pos"][i]))
                    item_dest: Vector2 = to_screen_vector(point_to_vector(item["dest"][i]))
                    item_speed: float = (item_dest - item_pos).length() / item["time"]
                    item_diff: PlayerDiff = PlayerDiff(item["diff"][0], item["diff"][1], item["diff"][2], item["diff"][3])
                    level.add_moving_item(item["spr"], Transform(item_size, item_pos), item_diff, item_speed, item_dest)

        valid_level_size: bool = has_keys("level_size", level_struct, list) and validate_point(level_struct["level_size"], True)

        valid_tiles: bool = has_keys("tilemap_size", level_struct, list) and validate_point(level_struct["tilemap_size"], True)

        valid_player: bool = has_keys("player", level_struct, dict)
        if (valid_player):
            player: dict[str, Any] = level_struct["player"]
            valid_sprite: bool = has_sprite(player)
            valid_size: bool = has_valid_size(player)
            valid_pos: bool = has_valid_pos(player)
            valid_jump: bool = has_keys("jump", player, dict) and has_keys(["height", "dist", "time", "temp", "def"], player["jump"], (int, float))
            valid_dash: bool = has_keys("dash", player, dict) and has_keys(["dist", "time", "temp", "def"], player["dash"], (int, float))
            valid_player: bool = valid_sprite and valid_size and valid_pos and valid_jump and valid_dash

        tiles: dict[str, Any] = dict()
        if (has_keys("tiles", level_struct, dict)):
            tiles = level_struct["tiles"]
        valid_ground: bool = has_keys("grnd", tiles, list) and validate_list(tiles["grnd"], 0, dict) and validate_tilemap(tiles["grnd"])
        valid_hazard: bool = has_keys("hzrd", tiles, list) and validate_list(tiles["hzrd"], 0, dict) and validate_tilemap(tiles["hzrd"])

        valid_finishes: bool = has_keys("finishes", level_struct, list) and validate_list(level_struct["finishes"], 0, dict)
        valid_finishes: bool = valid_finishes and len(level_struct["finishes"]) > 0
        if (valid_finishes):
            for finish in level_struct["finishes"]:
                valid_spr: bool = has_sprite(finish)
                valid_size: bool = has_valid_size(finish)
                valid_pos: bool = has_valid_poses(finish)
                valid_finishes: bool = valid_spr and valid_size and valid_pos
                if (not valid_finishes):
                    break

        items: dict[str, Any] = dict()
        if (has_keys("items", level_struct, dict)):
            items = level_struct["items"]

        valid_static_items: bool = has_keys("stc", items, list) and validate_list(items["stc"], 0, dict)
        if (valid_static_items):
            for item in items["stc"]:
                valid_sprite: bool = has_sprite(item)
                valid_size: bool = has_valid_size(item)
                valid_diff: bool = has_keys("diff", item, list) and validate_list(item["diff"], 4, int)
                valid_pos: bool = has_valid_poses(item)
                valid_static_items: bool = valid_sprite and valid_size and valid_diff and valid_pos
                if (not valid_static_items):
                    break

        valid_moving_items: bool = has_keys("mov", items, list) and validate_list(items["mov"], 0, dict)
        if (valid_moving_items):
            for item in items["mov"]:
                valid_sprite: bool = has_sprite(item)
                valid_size: bool = has_valid_size(item)
                valid_diff: bool = has_keys("diff", item, list) and validate_list(item["diff"], 4, int)
                valid_time: bool = has_keys("time", item, (int, float))
                valid_pos: bool = has_valid_poses(item)
                valid_dest: bool = valid_pos and has_keys("dest", item, list) and len(item["dest"]) == len(item["pos"]) and validate_poses(item["dest"])
                valid_moving_items: bool = valid_sprite and valid_diff and valid_pos and valid_time and valid_dest
                if (not valid_moving_items):
                    break

        valid_tilemaps: bool = valid_tiles and valid_ground and valid_hazard
        valid_items: bool = valid_static_items and valid_moving_items
        if (not (valid_level_size and valid_player and valid_tilemaps and valid_finishes and valid_items)):
            raise RuntimeError("Not valid structure of a level")

        return generator

    def __reset_level(self) -> None:
        self.__set_state(LevelState.BUILDING)
        self.__SPRITES.empty()
        self.__TILEMAP = Tilemap(self.__TILEMAP.SIZE, self.__SPRITES)
        self.__OBJECTS.clear()
        self.__INTERPOLATED.clear()
        self.__PLAYER = None
        self.__build_level()

    def __build_level(self) -> None:
        for name in Level.__DEF_TILEMAP_LAYERS:
            self.__TILEMAP.add_layer(name)
        self.__GENERATOR(self)
        self.__set_state(LevelState.RUNNING)

    def __set_state(self, new_state: LevelState) -> None:
        match (new_state):
            case LevelState.RUNNING:
                if (self.__state == LevelState.BUILDING):
                    self.__state = new_state
            case LevelState.RESETTING:
                if (self.__state == LevelState.RUNNING):
                    self.__state = new_state
            case LevelState.FINISHED:
                if (self.__state == LevelState.RUNNING):
                    self.__state = new_state
            case LevelState.BUILDING:
                if (self.__state == LevelState.RESETTING or self.__state == LevelState.FINISHED):
                    self.__state = new_state

    def __interpolate_sprite_poses(self) -> None:
        for object in self.__INTERPOLATED:
            object.interpolate_sprite_pos()

    def logic(self, fixed_steps: int) -> None:
        match (self.__state):
            case LevelState.RUNNING:
                for object in self.__OBJECTS:
                    object.update()
                for i in range(fixed_steps):
                    for object in self.__OBJECTS:
                        object.fixed_update()
                self.__collect_items()
                self.__interpolate_sprite_poses()
                if (len(EventBus.get_events(EventType.DIED)) > 0):
                        self.__set_state(LevelState.RESETTING)
                if (len(EventBus.get_events(EventType.FINISHED)) > 0):
                    self.__set_state(LevelState.FINISHED)
            case LevelState.RESETTING:
                self.__reset_level()

    def add_ground_tile(self, sprite_path: str, tile_pos: Vector2) -> None:
        self.__TILEMAP.add_tile(sprite_path, "ground", tile_pos)

    def add_hazard_tile(self, sprite_path: str, tile_pos: Vector2) -> None:
        self.__TILEMAP.add_tile(sprite_path, "hazard", tile_pos)

    def add_player(self, sprite_path: str, transform: Transform, jump: JumpParams, dash: DashParams) -> None:
        if (self.__PLAYER != None):
            raise RuntimeError("More than one player can't be spawned")
        self.__PLAYER = Player(sprite_path, transform, jump, dash, self.__TILEMAP)
        self.__OBJECTS.append(self.__PLAYER)
        self.__INTERPOLATED.append(self.__PLAYER)
        self.__SPRITES.add(self.__PLAYER)

    def add_finish(self, sprite_path: str, transform: Transform) -> None:
        finish: Collectable = Collectable(sprite_path, transform, self.__PLAYER, EventType.FINISHED)
        self.__OBJECTS.append(finish)
        self.__SPRITES.add(finish)

    def add_static_item(self, sprite_path: str, transform: Transform, diff: PlayerDiff) -> None:
        power_up: PowerUp = PowerUp(sprite_path, transform, self.__PLAYER, diff)
        self.__OBJECTS.append(power_up)
        self.__SPRITES.add(power_up)

    def add_moving_item(self, sprite_path: str, transform: Transform, diff: PlayerDiff, speed: float, destination: Vector2) -> None:
        power_up: MovingPowerUp = MovingPowerUp(sprite_path, transform, self.__PLAYER, diff, speed, destination)
        self.__OBJECTS.append(power_up)
        self.__INTERPOLATED.append(power_up)
        self.__SPRITES.add(power_up)

    def __collect_items(self) -> None:
        collected_events: list[Event] = EventBus.get_events(EventType.POWERED_UP)
        for event in collected_events:
            power_up: PowerUp = event.parameter
            self.__PLAYER.apply_diff(power_up.DIFF)
            self.__OBJECTS.remove(power_up)
            self.__SPRITES.remove(power_up)

class Player(BasicSprite, Interpolatable):
    def __init__(self, sprite_path: str, transform: Transform, jump: JumpParams, dash: DashParams, tilemap: Tilemap) -> None:
        super().__init__(sprite_path, transform)
        FIXED_DT: float = Frame.FIXED_DT()
        jump_force: float = 2 * jump.height / jump.time * FIXED_DT
        gravity: float = jump_force / jump.time * FIXED_DT
        speed: float = jump.dist / (2 * jump.time) * FIXED_DT
        dash_speed: float = dash.dist / dash.time * FIXED_DT

        self.__PHYSICS: PhysicsSystem = PhysicsSystem(speed, jump_force, gravity, dash.dist, dash_speed)
        self.__TILEMAP: Tilemap = tilemap
        self.__INTERPOLATOR: InterpolationSystem = InterpolationSystem(self.pos)
        self.__dead: bool = False

    def interpolate_sprite_pos(self) -> None:
        self._set_center(self.__INTERPOLATOR.interpolate_pos(self.pos))

    def update(self) -> None:
        keys: list[bool] = pygame.key.get_pressed()
        new_keys: list[bool] = pygame.key.get_just_pressed()

        if (new_keys[pygame.K_LSHIFT]):
            self.__PHYSICS.dash()

        dir: int = 1 * keys[pygame.K_d] - 1 * keys[pygame.K_a]
        self.__PHYSICS.run(dir)

        if (keys[pygame.K_w] and self.__PHYSICS.on_ground or new_keys[pygame.K_w]):
            self.__PHYSICS.jump()

        self.__debug()

    def fixed_update(self) -> None:
        self.__PHYSICS.apply_grav()

        keys: list[bool] = pygame.key.get_pressed()
        dir: int = 1 * keys[pygame.K_d] - 1 * keys[pygame.K_a]
        self.__PHYSICS.run(dir)

        if (keys[pygame.K_w] and self.__PHYSICS.on_ground):
            self.__PHYSICS.jump()

        self.__PHYSICS.collide(self, self.__TILEMAP, "ground")
        self.__INTERPOLATOR.update_last_pos(self.pos)
        self._move_by(self.__PHYSICS.move())
        self.death_check()

    def death_check(self) -> None:
        hazard_contacts: list[BasicSprite] = self.__TILEMAP.collides("hazard", self, False)
        if (len(hazard_contacts) > 0 and not self.__dead):
            self.__dead = True
            EventBus.publish_event(Event(EventType.DIED, None))

    def apply_diff(self, diff: PlayerDiff) -> None:
        self.__PHYSICS.apply_diff(diff)

    def __debug(self) -> None:
        keys: list[bool] = pygame.key.get_pressed()
        new_keys: list[bool] = pygame.key.get_just_pressed()
        if (keys[pygame.K_UP]):
            self.__PHYSICS._PhysicsSystem__VELOCITY.y = -self.__PHYSICS._PhysicsSystem__JUMP.force
        if (keys[pygame.K_DOWN]):
            self.__PHYSICS._PhysicsSystem__VELOCITY.y = self.__PHYSICS._PhysicsSystem__JUMP.force
        if (new_keys[pygame.K_1]):
            self.__PHYSICS._PhysicsSystem__JUMP.def_air_jumps += 1
        if (new_keys[pygame.K_2]):
            self.__PHYSICS._PhysicsSystem__DASH.def_count += 1

class Tilemap:
    def __init__(self, size: Vector2, sprite_group: pygame.sprite.Group) -> None:
        self.__SIZE: Vector2 = size
        self.__TILESIZE: Vector2 = vector2_div(Vector2(1, 1), self.__SIZE)
        self.__SPRITES: pygame.sprite.Group = sprite_group
        self.__LAYERS: dict[str, list[list[BasicSprite]]] = dict()

    @property
    def SIZE(self) -> Vector2:
        return self.__SIZE

    def __convert_to_screen(self, pos: Vector2) -> Vector2:
        return vector2_div(pos, self.__SIZE)

    def __convert_to_tilemap(self, pos: Vector2) -> Vector2:
        return vector2_mult(pos, self.__SIZE)

    def add_layer(self, layer_name: str) -> None:
        layer: list[list[BasicSprite]] = []
        for i in range(int(self.__SIZE.x)):
            layer.append([])
            for j in range(int(self.__SIZE.y)):
                layer[i].append(None)
        self.__LAYERS[layer_name] = layer

    def add_tile(self, sprite_path: str, layer_name: str, tile_pos: Vector2) -> None:
        layer: list[list[BasicSprite]] = self.__LAYERS[layer_name]
        if (layer[int(tile_pos.x)][int(tile_pos.y)] == None):
            pos: Vector2 = self.__convert_to_screen(tile_pos + Vector2(0.5, 0.5))
            tile: BasicSprite = BasicSprite(sprite_path, Transform(self.__TILESIZE, pos))
            self.__SPRITES.add(tile)
            layer[int(tile_pos.x)][int(tile_pos.y)] = tile

    def get_tile(self, layer_name: str, tile_pos: Vector2, pseudo_tile: bool) -> BasicSprite | None:
        layer: list[list[BasicSprite]] = self.__LAYERS[layer_name]
        if (in_rect(tile_pos, Vector2(0, 0), self.__SIZE, Interval.RIGHTOPEN)):
            return layer[int(tile_pos.x)][int(tile_pos.y)]
        else:
            if (pseudo_tile):
                pos: Vector2 = self.__convert_to_screen(tile_pos + Vector2(0.5, 0.5))
                return BasicSprite(None, Transform(self.__TILESIZE, pos))
            else:
                return None

    def collides(self, layer_name: str, object: type[BasicSprite], pseudo_tiles: bool) -> list[BasicSprite]:
        tilemap_pos: Vector2 = trunc_vector2(self.__convert_to_tilemap(object.pos))
        border_offset: Vector2 = self.__convert_to_tilemap(object.edge_offset)
        tile_offset: Vector2 = Vector2(ceil(border_offset.x), ceil(border_offset.y))
        collisions: list[BasicSprite] = []
        for i in range(int(-tile_offset.x), int(tile_offset.x) + 1):
            for j in range(int(-tile_offset.y), int(tile_offset.y) + 1):
                offset = Vector2(i, j)
                tile = self.get_tile(layer_name, tilemap_pos + offset, pseudo_tiles)
                if (tile != None and tile.overlap(object)):
                    collisions.append(tile)
        return collisions

class Collectable(BasicSprite):
    def __init__(self, sprite_path: str | None, transform: Transform, player: type[BasicSprite], collect_event: EventType) -> None:
        super().__init__(sprite_path, transform)
        self.__collect_event: Event = Event(collect_event, self)
        self.__is_collected: bool = False
        self.__PLAYER: type[BasicSprite] = player

    def _collect(self) -> None:
        if (self.overlap(self.__PLAYER)):
            self.__is_collected = True
            EventBus.publish_event(self.__collect_event)

    def fixed_update(self) -> None:
        self._collect()

class PowerUp(Collectable):
    def __init__(self, sprite_path: str | None, transform: Transform, player: type[BasicSprite], diff: PlayerDiff) -> None:
        super().__init__(sprite_path, transform, player, EventType.POWERED_UP)
        self.__DIFF: PlayerDiff = diff

    @property
    def DIFF(self) -> PlayerDiff:
        return self.__DIFF

class MovingPowerUp(PowerUp, Interpolatable):
    def __init__(self, sprite_path: str | None, transform: Transform, player: type[BasicSprite], diff: PlayerDiff, speed: float, destination: Vector2) -> None:
        super().__init__(sprite_path, transform, player, diff)
        self.__SPEED: float = speed * Frame.FIXED_DT()
        self.__START: Vector2 = self.pos.copy()
        self.__DESTINATION: Vector2 = destination
        self.__DIR: Vector2 = (self.__DESTINATION - self.__START).normalize()
        self.__INTERPOLATOR: InterpolationSystem = InterpolationSystem(self.pos)
        self.__to_end: bool = True

    def interpolate_sprite_pos(self) -> None:
        self._set_center(self.__INTERPOLATOR.interpolate_pos(self.pos))

    def fixed_update(self) -> None:
        target: Vector2 = None
        if (self.__to_end):
            target = self.__DESTINATION
        else:
            target = self.__START
        left: float = (target - self.pos).length()
        offset: Vector2 = self.__DIR.copy() * direction(self.__to_end)
        if (self.__SPEED < left):
            offset *= self.__SPEED
        else:
            offset *= left
            self.__to_end = not self.__to_end
        self.__INTERPOLATOR.update_last_pos(self.pos)
        self._move_by(offset)
        super().fixed_update()

@dataclass
class JumpInfo:
    on_ground: bool = False
    force: int = 0
    air_jumps: int = 0
    def_air_jumps: int = 0

@dataclass
class DashInfo:
    is_active: bool = False
    speed: float = 0
    distance: float = 0
    left: float = 0
    count: int = 0
    def_count: int = 0

@dataclass
class PlayerDiff:
    air_jumps: int
    def_air_jumps: int
    dashes: int
    def_dashes: int

@dataclass
class JumpParams:
    dist: float
    height: float
    time: float

@dataclass
class DashParams:
    dist: float
    time: float

class PhysicsSystem:
    def __init__(self, speed: float, jump_force: float, gravity: float, dash_dist: float, dash_speed: float) -> None:
        self.__VELOCITY: Vector2 = Vector2(0, 0)
        self.__GRAVITY: float = gravity
        self.__JUMP: JumpInfo = JumpInfo(force=jump_force)
        self.__DASH: DashInfo = DashInfo(distance=dash_dist, speed=dash_speed)
        self.__SPEED: float = speed
        self.__dir: float = 1

    @property
    def on_ground(self) -> bool:
        return self.__JUMP.on_ground

    def apply_diff(self, diff: PlayerDiff) -> None:
        self.__JUMP.air_jumps += diff.air_jumps
        self.__JUMP.def_air_jumps += diff.def_air_jumps
        self.__DASH.count += diff.dashes
        self.__DASH.def_count += diff.def_dashes

    def collide(self, obj: type[BasicSprite], tilemap: Tilemap, layer_name: str) -> None:
        def hit_floor() -> None:
            if (self.__VELOCITY.y > 0):
                self.__JUMP.on_ground = True
                if (self.__JUMP.air_jumps < self.__JUMP.def_air_jumps):
                    self.__JUMP.air_jumps = self.__JUMP.def_air_jumps
                if (self.__DASH.count < self.__DASH.def_count):
                    self.__DASH.count = self.__DASH.def_count

        def hit_wall() -> None:
            self.__DASH.is_active = False
            self.__DASH.destination = None

        def next_state() -> BasicSprite:
            return BasicSprite(None, Transform(obj.size, obj.pos + self.__VELOCITY))

        if (self.__VELOCITY.y != 0):
            self.__JUMP.on_ground = False
        new_state: BasicSprite = next_state()
        tiles: list[BasicSprite] = tilemap.collides(layer_name, new_state, True)
        tiles.sort(key = (lambda tile: (tile.pos - obj.pos).length()))
        for tile in tiles:
            min_dist: Vector2 = new_state.edge_offset + tile.edge_offset
            current_disp: Vector2 = tile.pos - obj.pos
            new_dist: Vector2 = abs_vector2(tile.pos - new_state.pos)
            if (new_dist.x < min_dist.x and new_dist.y < min_dist.y):
                epsilon: float = 2 ** (-53)
                overlap: Vector2 = min_dist - new_dist + Vector2(epsilon, epsilon)
                offset: Vector2 = Vector2(0, 0)
                if (abs(current_disp.x) < min_dist.x or (overlap.x >= overlap.y and not abs(current_disp.y) < min_dist.y)):
                    offset.y = overlap.y * direction(current_disp.y < 0)
                    hit_floor()
                else:
                    offset.x = overlap.x * direction(current_disp.x < 0)
                    hit_wall()
                self.__VELOCITY += offset
                new_state = next_state()

    def apply_grav(self) -> None:
        if (not self.__DASH.is_active):
            self.__VELOCITY.y += self.__GRAVITY
        else:
            self.__VELOCITY.y = 0
            self.__JUMP.on_ground = False

    def run(self, dir: float) -> None:
        if (not self.__DASH.is_active):
            self.__VELOCITY.x = self.__SPEED * dir

    def dash(self) -> None:
        dash = self.__DASH
        if (not dash.is_active and dash.count > 0):
            dash.is_active = True
            dash.left = dash.distance
            dash.count -= 1
            self.__VELOCITY.x = dash.speed * self.__dir

    def jump(self) -> None:
        if (not self.__DASH.is_active):
            if (self.__JUMP.on_ground or self.__JUMP.air_jumps > 0):
                self.__VELOCITY.y = -self.__JUMP.force
                if (not self.__JUMP.on_ground):
                    self.__JUMP.air_jumps -= 1

    def move(self) -> Vector2:
        if (self.__VELOCITY.x != 0):
            self.__dir = direction(self.__VELOCITY.x > 0)
            dash: DashInfo = self.__DASH
            if (dash.is_active):
                if (abs(self.__VELOCITY.x) >= dash.left):
                    self.__VELOCITY.x = dash.left * self.__dir
                    dash.is_active = False
                dash.left -= abs(self.__VELOCITY.x)
        return self.__VELOCITY

