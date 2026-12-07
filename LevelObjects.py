import pygame
from pygame import Vector2
from StructValidator import DictNode, ListNode, VectorNode, StringNode, NumberNode
from Utils import in_rect, direction, trunc_vector2, vector2_div, vector2_mult, abs_vector2, Interval, check_vector, point_to_vector
from EventSystem import EventType, Event, EventBus
from BasicObjects import BasicSprite, Transform, InterpolationSystem, Interpolatable, Frame
from math import ceil
from enum import Enum, auto
from dataclasses import dataclass
from collections.abc import Callable
from typing import Any

class LevelState(Enum):
    BUILDING = auto(),
    RUNNING = auto(),
    RESETTING = auto(),
    FINISHED = auto()
    
class Level:
    __DEF_TILEMAP_LAYERS: list[str] = ["ground", "hazard"]

    def __init__(self, level_params: LevelParams) -> None:
        self.__SPRITES: pygame.sprite.Group = pygame.sprite.Group()
        self.__LEVEL_PARAMS: LevelParams = level_params
        self.__TILEMAP: Tilemap = Tilemap(self.__LEVEL_PARAMS.tilemap.size, self.__SPRITES)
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
    def parse_level(cls, level_struct: dict[str, Any]) -> LevelParams | None:
        def build_tileset(struct: dict[str, Any]) -> TileSetParams:
            poses: list[Vector2] = []
            rects: list[tuple[Vector2, Vector2]] = []
            p_struct: list[Any] = struct["poses"]
            for pos in p_struct:
                if (isinstance(pos[0], list)):
                    rects.append((point_to_vector(pos[0]), point_to_vector(pos[1])))
                else:
                    poses.append(point_to_vector(pos))
            return TileSetParams(struct["spr"], poses, rects)

        p_struct: dict[str, Any] = level_struct["player"]
        j_struct: dict[str, Any] = p_struct["jump"]
        d_struct: dict[str, Any] = p_struct["dash"]
        jump: JumpParams = JumpParams(j_struct["air"], j_struct["def_air"], j_struct["dist"], j_struct["height"], j_struct["time"])
        dash: DashParams = DashParams(d_struct["temp"], d_struct["def"], d_struct["dist"], d_struct["time"])
        player: PlayerParams = PlayerParams(p_struct["spr"], point_to_vector(p_struct["size"]), point_to_vector(p_struct["pos"]), jump, dash)

        tm_struct: dict[str, Any] = level_struct["tilemap"]
        g_struct: list[dict[str, Any]] = tm_struct["ground"]
        h_struct: list[dict[str, Any]] = tm_struct["hazard"]
        ground: list[TileSetParams] = list(map(lambda obj: build_tileset(obj), g_struct))
        hazard: list[TileSetParams] = list(map(lambda obj: build_tileset(obj), h_struct))
        tilemap: TilemapParams = TilemapParams(point_to_vector(tm_struct["size"]), ground, hazard)

        f_structs: list[dict[str, Any]] = level_struct["finishes"]
        finishes: list[FinishParams] = []
        for f_struct in f_structs:
            poses: list[Vector2] = []
            for pos in f_struct["poses"]:
                poses.append(point_to_vector(pos[0]))
            finishes.append(FinishParams(f_struct["spr"], point_to_vector(f_struct["size"]), poses))

        pu_structs: list[dict[str, Any]] = level_struct["pow_ups"]
        power_ups: list[PowerUpParams] = []
        for pu_struct in pu_structs:
            poses: list[Vector2] = []
            for pos in pu_struct["poses"]:
                poses.append(point_to_vector(pos[0]))
            di_struct: dict[str, int] = pu_struct["diff"]
            diff: PlayerDiff = PlayerDiff(di_struct["air"], di_struct["def_air"], di_struct["dash"], di_struct["def_dash"])
            power_ups.append(PowerUpParams(pu_struct["spr"], point_to_vector(pu_struct["size"]), poses, diff))

        mpu_structs: list[dict[str, Any]] = level_struct["mov_pow_ups"]
        moving_power_ups: list[MovingPowerUpParams] = []
        for mpu_struct in mpu_structs:
            poses: list[Vector2] = []
            for pos in mpu_struct["poses"]:
                poses.append(point_to_vector(pos))
            dests: list[Vector2] = []
            for dest in mpu_struct["dest"]:
                dests.append(point_to_vector(dest))
            di_struct: dict[str, int] = mpu_struct["diff"]
            diff: PlayerDiff = PlayerDiff(di_struct["air"], di_struct["def_air"], di_struct["dash"], di_struct["def_dash"])
            moving_power_ups.append(PowerUpParams(mpu_struct["spr"], point_to_vector(mpu_struct["size"]), poses, diff, mpu_struct["time"], dests))

        return LevelParams(point_to_vector(level_struct["size"]), player, tilemap, finishes, power_ups, moving_power_ups)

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
                    if (self.__PLAYER.dead):
                        self.__set_state(LevelState.RESETTING)
                    elif (len(EventBus.get_events([EventType.FINISHED])) > 0):
                        self.__set_state(LevelState.FINISHED)
                self.__collect_items()
                self.__interpolate_sprite_poses()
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
        collected_events: list[Event] = EventBus.get_events([EventType.POWERED_UP])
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

    @property
    def dead(self) -> bool:
        return self.__dead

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
        if (len(hazard_contacts) > 0):
            self.__dead = True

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
        self.__collect_event: EventType = collect_event
        self.__is_collected: bool = False
        self.__PLAYER: type[BasicSprite] = player

    def _collect(self) -> None:
        if (self.overlap(self.__PLAYER)):
            self.__is_collected = True
            EventBus.publish_event(self.__collect_event, self)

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

@dataclass(frozen=True)
class LevelParams:
    size: Vector2
    player: PlayerParams
    tilemap: TilemapParams
    finishes: list[FinishParams]
    power_ups: list[PowerUpParams]
    moving_power_ups: list[MovingPowerUpParams]

    def __post_init__(self) -> None:
        if (not check_vector(self.size, False, True)):
            raise ValueError("Wrong size parameters.")
        if (self.player.pos.x > self.size.x or self.player.pos.y > self.size.y):
            raise ValueError("Player's postion can't be outside level.")
        if (self.player.size.x > self.size.x or self.player.size.y > self.size.y):
            raise ValueError("Player's size can't be more than level's.")
        for set in [self.finishes, self.moving_power_ups, self.power_ups]:
            for params in set:
                if (params.size.x > self.size.x or params.size.y > self.size.y):
                    raise ValueError("Object's size can't be more than level's.")
                for pos in params.poses:
                    if (pos.x > self.size.x or pos.y > self.size.y):
                        raise ValueError("Object's position can't be outside level.")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> PlayerParams | None:
        result: LevelParams | None = None
        d_node: DictNode = DictNode()
        d_node["size"] = NumberNode(True)
        d_node["player"] = DictNode()
        d_node["tilemap"] = DictNode()
        d_node["finishes"] = ListNode(DictNode())
        d_node["pow_ups"] = ListNode(DictNode())
        d_node["mov_pow_ups"] = ListNode(DictNode())
        if (d_node.validate(struct)):
            try:
                player: PlayerParams | None = PlayerParams.parse_dict(struct["player"])
                tilemap: TilemapParams | None = TilemapParams.parse_dict(struct["tilemap"])
                finishes: list[FinishParams] | None = []
                power_ups: list[PowerUpParams] | None = []
                moving_power_ups: list[MovingPowerUpParams] | None = []
                for finish in struct["finishes"]:
                    f_params: FinishParams | None = FinishParams.parse_dict(finish)
                    if (f_params != None):
                        finishes.append(f_params)
                    else:
                        finishes = None
                        break
                for power_up in struct["pow_ups"]:
                    pu_params: PowerUpParams | None = PowerUpParams.parse_dict(power_up)
                    if (pu_params != None):
                        power_ups.append(pu_params)
                    else:
                        power_ups = None
                        break
                for moving_power_up in struct["mov_pow_ups"]:
                    mpu_params: MovingPowerUpParams | None = MovingPowerUpParams.parse_dict(moving_power_up)
                    if (mpu_params != None):
                        moving_power_ups.append(mpu_params)
                    else:
                        moving_power_ups = None
                        break
                if (player != None and tilemap != None and finishes != None and power_ups != None and moving_power_ups != None):
                    size: Vector2 = point_to_vector(struct["size"])
                    result = LevelParams(size, player, tilemap, finishes, power_ups, moving_power_ups)
            except ValueError:
                pass
        return result

@dataclass(frozen=True)
class MovingPowerUpParams:
    sprite: str | None
    size: Vector2
    poses: list[Vector2]
    diff: PlayerDiff
    time: float
    destinations: list[Vector2]

    def __post_init__(self) -> None:
        if (not check_vector(self.size, False, True)):
            raise ValueError("Wrong size parameters.")
        for pos in self.poses:
            if (not check_vector(pos, True, True)):
                raise ValueError("Wrong pos parameters.")
        for pos in self.destinations:
            if (not check_vector(pos, True, True)):
                raise ValueError("Wrong pos parameters.")
        if (len(self.poses) != len(self.destinations)):
            raise ValueError("Start positions and destination positions must be the same length")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> PlayerParams | None:
        result: MovingPowerUpParams | None = None
        d_node: DictNode = DictNode()
        d_node["spr"] = StringNode()
        d_node["size"] = VectorNode(True)
        d_node["poses"] = ListNode(VectorNode(True))
        d_node["diff"] = DictNode()
        d_node["time"] = NumberNode(True)
        d_node["dest"] = ListNode(VectorNode(True))
        if (d_node.validate(struct)):
            try:
                diff: PlayerDiff | None = PlayerDiff.parse_dict(d_node["diff"])
                if (diff != None):
                    size: Vector2 = point_to_vector(struct["size"])
                    poses: list[Vector2] = []
                    destinations: list[Vector2] = []
                    for pos in struct["poses"]:
                        poses.append(point_to_vector(pos))
                    for dest in struct["dest"]:
                        destinations.append(point_to_vector(dest))
                    result = MovingPowerUpParams(struct["spr"], size, poses, diff, struct["time"], destinations)
            except ValueError:
                pass
        return result

@dataclass(frozen=True)
class PowerUpParams:
    sprite: str | None
    size: Vector2
    poses: list[Vector2]
    diff: PlayerDiff

    def __post_init__(self) -> None:
        if (not check_vector(self.size, False, True)):
            raise ValueError("Wrong size parameters.")
        for pos in self.poses:
            if (not check_vector(pos, True, True)):
                raise ValueError("Wrong pos parameters.")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> PlayerParams | None:
        result: PowerUpParams | None = None
        d_node: DictNode = DictNode()
        d_node["spr"] = StringNode()
        d_node["size"] = VectorNode(True)
        d_node["poses"] = ListNode(VectorNode(True))
        d_node["diff"] = DictNode()
        if (d_node.validate(struct)):
            try:
                diff: PlayerDiff | None = PlayerDiff.parse_dict(d_node["diff"])
                if (diff != None):
                    size: Vector2 = point_to_vector(struct["size"])
                    poses: list[Vector2] = []
                    for pos in struct["poses"]:
                        poses.append(point_to_vector(pos))
                    result = PowerUpParams(struct["spr"], size, poses, diff)
            except ValueError:
                pass
        return result

@dataclass(frozen=True)
class PlayerDiff:
    air_jumps: int
    def_air_jumps: int
    dashes: int
    def_dashes: int

    def __post_init__(self) -> None:
        if (self.air_jumps < 0 or self.def_air_jump < 0 or self.dashes < 0 or self.def_dashes < 0):
            raise ValueError("Wrong PlayerDiff parameters.")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> PlayerParams | None:
        result: PlayerDiff | None = None
        d_node: DictNode = DictNode()
        d_node["air"] = NumberNode(False)
        d_node["def_air"] = NumberNode(False)
        d_node["dash"] = NumberNode(False)
        d_node["def_dash"] = NumberNode(False)
        if (d_node.validate(struct)):
            try:
                result = PlayerDiff(struct["air"], struct["def_air"], struct["dash"], struct["def_dash"])
            except ValueError:
                pass
        return result    

@dataclass(frozen=True)
class FinishParams:
    sprite: str | None
    size: Vector2
    poses: list[Vector2]

    def __post_init__(self) -> None:
        if (not check_vector(self.size, False, True)):
            raise ValueError("Wrong size parameters.")
        for pos in self.poses:
            if (not check_vector(pos, True, True)):
                raise ValueError("Wrong pos parameters.")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> PlayerParams | None:
        result: FinishParams | None = None
        d_node: DictNode = DictNode()
        d_node["spr"] = StringNode()
        d_node["size"] = VectorNode(True)
        d_node["poses"] = ListNode(VectorNode(True))
        if (d_node.validate(struct)):
            try:
                size: Vector2 = point_to_vector(struct["size"])
                poses: list[Vector2] = []
                for pos in struct["poses"]:
                    poses.append(point_to_vector(pos))
                result = FinishParams(struct["spr"], size, poses)
            except ValueError:
                pass
        return result    

@dataclass(frozen=True)
class TilemapParams:
    size: Vector2
    ground: list[TileSetParams]
    hazard: list[TileSetParams]
    
    def __post_init__(self) -> None:
        if (not check_vector(self.size, False, False)):
            raise ValueError("Wrong size params.")
        for layer in [self.ground, self.hazard]:
            for tileset in layer:
                for pos in tileset.poses:
                    if (pos.x >= self.size.x or pos.y >= self.size.y):
                        raise ValueError("Tiles positions can't be outside of tilemap")
                for rect in tileset.rects:
                    for pos in rect:
                        if (pos.x >= self.size.x or pos.y >= self.size.y):
                            raise ValueError("Tiles positions can't be outside of tilemap")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> PlayerParams | None:
        result: DashParams | None = None
        d_node: DictNode = DictNode()
        d_node["size"] = VectorNode(False)
        d_node["ground"] = ListNode(DictNode())
        d_node["hazard"] = ListNode(DictNode())
        if (d_node.validate(struct)):
            try:
                # ground: TileSetParams | None = TileSetParams.parse_dict(struct["ground"])
                # hazard: TileSetParams | None = TileSetParams.parse_dict(struct["hazard"])
                # if (ground != None and hazard != None):
                #     size: Vector2 = point_to_vector(struct["size"])
                #     result = TilemapParams(size, ground, hazard)
            except ValueError:
                pass
        return result

@dataclass(frozen=True)
class TileSetParams:
    sprite: str | None
    poses: list[Vector2]
    rects: list[tuple[Vector2, Vector2]]

    def __post_init__(self) -> None:
        for pos in self.poses:
            if (not check_vector(pos, True, False)):
                raise ValueError("Wrong pos parameters.")
        for rect in self.rects:
            for pos in rect:
                if (not check_vector(pos, True, False)):
                    raise ValueError("Wrong pos parameters.")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> PlayerParams | None:
        result: TileSetParams | None = None
        d_node: DictNode = DictNode()
        d_node["spr"] = StringNode()
        d_node["poses"] = ListNode(VectorNode(False))
        d_node["rects"] = ListNode(ListNode(VectorNode(False), 2))
        if (d_node.validate(struct)):
            try:
                poses: list[Vector2] = []
                rects: list[tuple[Vector2, Vector2]] = []
                for pos in struct["poses"]:
                    poses.append(point_to_vector(pos))
                for rect in struct["rects"]:
                    rects.append((point_to_vector(rect[0]), point_to_vector(rect[1])))
                result = TileSetParams(struct["spr"], poses, rects)
            except ValueError:
                pass
        return result

@dataclass(frozen=True)
class PlayerParams:
    sprite_path: str | None
    pos: Vector2
    size: Vector2
    jump: JumpParams
    dash: DashParams

    def __post_init__(self) -> None:
        if (not check_vector(self.pos, True, True) or not check_vector(self.size, True, False)):
            raise ValueError("Wrong player parameters")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> PlayerParams | None:
        result: PlayerParams | None = None
        d_node: DictNode = DictNode()
        d_node["spr"] = StringNode()
        d_node["pos"] = VectorNode(True)
        d_node["size"] = VectorNode(True)
        d_node["jump"] = DictNode()
        d_node["dash"] = DictNode()
        if (d_node.validate(struct)):
            try:
                jump: JumpParams | None = JumpParams.parse_dict(struct["jump"])
                dash: DashParams | None = DashParams.parse_dict(struct["dash"])
                if (jump != None and dash != None):
                    pos: Vector2 = point_to_vector(struct["pos"])
                    size: Vector2 = point_to_vector(struct["size"])
                    result = PlayerParams(struct["spr"], pos, size, jump, dash)
            except ValueError:
                pass
        return result

@dataclass(frozen=True)
class JumpParams:
    air: int
    def_air: int
    dist: float
    height: float
    time: float

    def __post_init__(self) -> None:
        if (self.air < 0 or self.def_air < 0 or self.dist <=0 or self.height <= 0 or self.time <= 0):
            raise ValueError("Jump parameters are wrong.")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> JumpParams | None:
        result: JumpParams | None = None
        d_node: DictNode = DictNode()
        d_node["air"] = NumberNode(False)
        d_node["def_air"] = NumberNode(False)
        d_node["height"] = NumberNode(True)
        d_node["dist"] = NumberNode(True)
        d_node["time"] = NumberNode(True)
        if (d_node.validate(struct)):
            try:
                result = JumpParams(struct["temp"], struct["def"], struct["dist"], struct["height"], struct["time"])
            except ValueError:
                pass
        return result

@dataclass(frozen=True)
class DashParams:
    temp: int
    default: int
    dist: float
    time: float

    def __post_init__(self) -> None:
        if (self.temp < 0 or self.default < 0 or self.dist <= 0 or self.time <= 0):
            raise ValueError("Dash parameters are wrong.")

    @staticmethod
    def parse_dict(struct: dict[str, Any]) -> DashParams | None:
        result: DashParams | None = None
        d_node: DictNode = DictNode()
        d_node["temp"] = NumberNode(False)
        d_node["def"] = NumberNode(False)
        d_node["dist"] = NumberNode(True)
        d_node["time"] = NumberNode(True)
        if (d_node.validate(struct)):
            try:
                result = DashParams(struct["temp"], struct["def"], struct["dist"], struct["time"])
            except ValueError:
                pass
        return result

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

