# План рефакторинга (модуль 1-7)

## Модуль 1
- [x] Настроить ENV и добавить Requirements
- [x] Сокрыть ненужные для внешнего пользования функции и свойства
- [ ] Добавить README.md

## Модуль 2
- [x] Попытаться выделить dataclass'ы

## Модуль 3
1) Single responsibility:
	- [x] UI знает о Frame и зависит от него - UI должен хранить, что надо рендерить, а GameManager передаёт это в Frame
	- [x] Level отслеживает фиксированные шаги сам вместо Frame - перенести фикс. шаги в Frame
	- [x] TilemapLayer и TilemapInfo хранятся отдельно, хотя отвечают оба отвечают за один концепт - объединить в один объект Tilemap
2) Dependancy inversion
	- [x] Объекты обращаются к уровню через GameManager - Нужные для взаимодействия объекты передаются в конструктор
	- [x] Character получает доступ к TilemapLayer через GameManager - См. предыдущий пункт
	- [x] Ещё сильнее ограничить доступ к объектам верхнего уровня (например, объект не отдаёт комманду игре, а владелец объекта отслеживает, когда надо отправить команду 

## Модуль 4
- [x] Добавить ограничение на delta_time
- [x] Выделить компоненты (например, местоположение)
- [x] Выделить системы
- [x] Добавить интерполяцию движения

## Модуль 5
- [x] Сделать FSM для Level

## Модуль 6
- [ ] Singleton Game
- [ ] Singleton Frame
- [x] Singleton Config
- [ ] Реализовать систему ивентов

## Модуль 7
- [ ] Перестроить классы под MVC

# Диаграмма классов
## Упрощённая
```mermaid
---
title: UML class diagram
config:
  layout: elk
  fontSize: 20
  elk:
    lineHops: false
  class:
    hideEmptyMembersBox: true
---
classDiagram
	Game --* Frame
	Game --* UI
	Game --* Level
	Game --o Control
	Level --* Tilemap
	Level --* Player
	Level --* PowerUp
	Level --* MovingPowerUp
	Level --* Collectable
	Player --|> BasicSprite
	Player --* PhysicsSystem
	Player --o InterpolationSystem
	Player ..> Tilemap
	Player ..|> Interpolatable
	Player ..> Config
	Tilemap --o BasicSprite
	Collectable --|> BasicSprite
	PowerUp --|> Collectable
	MovingPowerUp --|> PowerUp
	MovingPowerUp --o InterpolationSystem
	MovingPowerUp ..|> Interpolatable
	MovingPowerUp ..> Config
	UI --* UIScreen
	UIScreen --* Text
	UIScreen --* Button
	Text --|> BasicSprite
	Text ..> Config
	Button --|> BasicSprite
	Button ..> Control
	Button ..> Config
	Frame ..> Config
	BasicSprite --|> pygame.sprite.Sprite
	BasicSprite ..> Config
	PhysicsSystem ..> BasicSprite
	PhysicsSystem ..> Tilemap
	class Game {
		+active
		-FRAME
		-UI
		-level
		-control
		+start()
		+set_command()
		+execute_command()
		+update()
		+next_frame()
		-start_level_from_file()
		-start_level()
		-close_level()
		-open_main_menu()
		-close_game()
	}
	class Level {
		-DEF_LEVEL_SIZE
		-DEF_TILEMAP_LAYERS
		+SPRITES
		-GENERATOR
		-TILEMAP
		-OBJECTS
		-POWER_UPS
		-FINISHES
		-PLAYER
		+state
		+parse_level()
		-reset_level()
		-build_level()
		-set_state()
		+logic()
		+add_ground_tile()
		+add_hazard_tile()
		+add_player()
		+add_finish()
		+add_static_item()
		+add_moving_item()
		-collect_items()
	}
	class Player {
		-PHYSICS
		-TILEMAP
		-INTERPOLATOR
		+dead
		+death_check()
		+apply_diff()
	}
	class Tilemap {
		+SIZE
		-TILESIZE
		-SPRITES
		-LAYERS
		-convert_to_screen()
		-convert_to_tilemap()
		+add_layer()
		+add_tile()
		+get_tile()
		+collides()
	}
	class Collectable {
		-PLAYER
		+is_collected
		#collect()
	}
	class PowerUp {
		+DIFF
	}
	class MovingPowerUp {
		-SPEED
		-START
		-DESTINATION
		-DIR
		-to_end
		-INTERPOLATOR
	}
	class UI {
		-start_menu
		-current_screen
		+SPRITES
		+set_start_menu()
		+open_start_menu()
		+switch_ui()
		+clear_ui()
		+press_buttons()
	}
	class UIScreen {
		+SPRITES
		-BUTTONS
		+add_text()
		+add_button()
		+press_buttons()
	}
	class Text {
		-get_max_point_size()
	}
	class Button {
		-CALLBACK
		+update()
	}
	class Config {
		<<Singleton>>
		+FIXED_DT: float
		+MAX_DT: float
		+MAX_FPS: int
		+screen_size: Vector2
	}
	class Frame {
		-SCREEN
		-CLOCK
		-RENDER_GROUPS
		-dt
		-fixed_steps
		+dt()
		+fixed_steps()
		+next()
		+render()
		+add_sprite_group()
		+remove_sprite_group()
		+clear_sprite_group()
	}
	class BasicSprite {
		+transform
		+edge_offset
		+topleft
		+botright
		+screen_size
		+FIXED_DT
		#set_center()
		#move_to()
		#move_by()
		-rescale()
		#set_size()
		#set_image()
		#load_image()
		+overlap()
		+update()
		+fixed_update()
	}
	class Control {
		+command
		+parameter
		+wait()
		+open_menu()
		+switch_ui()
		+open_level()
		+close_level()
		+close_game()
	}
	class PhysicsSystem {
		-VELOCITY
		-GRAVITY
		-JUMP
		-DASH
		-SPEED
		-dir
		+on_ground
		+apply_diff()
		+collide()
		+apply_grav()
		+run()
		+dash()
		+jump()
		+move()
	}
	class InterpolationSystem {
		-last_pos
		+update_last_pos()
		+interpolate_pos()
	}
	class Interpolatable {
		<<Interface>>
		+interpolate_sprite_pos()
	}
```
## Полная
```mermaid
---
title: UML class diagram
config:
  layout: elk
  fontSize: 20
  elk:
    lineHops: false
  class:
    hideEmptyMembersBox: true
---
classDiagram
	Game --* Frame
	Game --* UI
	Game --* Level
	Game --o Control
	Level --* Tilemap
	Level --* Player
	Level --* PowerUp
	Level --* MovingPowerUp
	Level --* Collectable
	Level --* LevelState
	Player --|> BasicSprite
	Player --* PhysicsSystem
	Player --o InterpolationSystem
	Player ..> Tilemap
	Player ..> JumpParams
	Player ..> DashParams
	Player ..|> Interpolatable
	Player ..> Config
	Tilemap --o BasicSprite
	Collectable--|> BasicSprite
	PowerUp --|> Collectable
	MovingPowerUp --|> PowerUp
	MovingPowerUp --o InterpolationSystem
	MovingPowerUp ..|> Interpolatable
	MovingPowerUp ..> Config
	UI --* UIScreen
	UIScreen --* Text
	UIScreen --* Button
	Text --|> BasicSprite
	Text ..> Config
	Button --|> BasicSprite
	Button ..> Control
	Button ..> Config
	Frame ..> Config
	BasicSprite --|> pygame.sprite.Sprite
	BasicSprite --* Transform
	BasicSprite ..> Config
	Control --* Command
	PhysicsSystem --* JumpInfo
	PhysicsSystem --* DashInfo
	PhysicsSystem --* PlayerDiff
	PhysicsSystem ..> BasicSprite
	PhysicsSystem ..> Tilemap
	class Game {
		+active: bool
		-FRAME: Frame
		-UI: UI
		-level: Level
		-control: Control
		+start(start_menu: UIScreen) None
		+set_command(command: Control) None
		+execute_command() None
		+update() None
		+next_frame() None
		-start_level_from_file(level_name: str) None
		-start_level(generator: Callable[[Level], None], tilemap_size: Vector2) None
		-close_level() None
		-open_main_menu() None
		-close_game() None
	}
	class LevelState {
		<<Enum>>
		BUILDING
		RUNNING
		RESETTING
		FINISHED
	}
	class Level {
		-DEF_LEVEL_SIZE: Vector2
		-DEF_TILEMAP_LAYERS: list[str]
		+SPRITES: pygame.sprite.Group
		-GENERATOR: Callable[[Level], None]
		-TILEMAP: Tilemap
		-OBJECTS: list[type[BasicSprite]]
		-POWER_UPS: list[type[PowerUp]]
		-FINISHES: list[type[Collectable]]
		-PLAYER: Player
		+state: LevelState
		+parse_level(level_struct: dict[str, Any]) Callable[[Level], None]
		-reset_level() None
		-build_level() None
		-set_state(new_state: LevelState) None
		+logic(fixed_steps: int) None
		+add_ground_tile(sprite_path: str, tile_pos: Vector2) None
		+add_hazard_tile(sprite_path: str, tile_pos: Vector2) None
		+add_player(sprite_path: str, transform: Transform, jump: JumpParams, dash: DashParams) None
		+add_finish(sprite_path: str, transform: Transform) None
		+add_static_item(sprite_path: str, transform: Transform, diff: PlayerDiff) None
		+add_moving_item(sprite_path: str, transform: Transform, diff: PlayerDiff, speed: float, destination: Vector2) None
		-collect_items() None
	}
	class Player {
		-PHYSICS: PhysicsSystem
		-TILEMAP: Tilemap
		-INTERPOLATOR: InterpolationSystem
		+dead: bool
		+death_check() None
		+apply_diff(diff: PlayerDiff) None
	}
	class Tilemap {
		+SIZE: Vector2
		-TILESIZE: Vector2
		-SPRITES: pygame.sprite.Group
		-LAYERS: list[list[BasicSprite]]
		-convert_to_screen(pos: Vector2) Vector2
		-convert_to_tilemap(pos: Vector2) Vector2
		+add_layer(layer_name: str) None
		+add_tile(sprite_path: str, layer_name: str, tile_pos: Vector2) None
		+get_tile(layer_name: str, tile_pos: Vector2, pseudo_tile: bool) BasicSprite | None
		+collides(layer_name: str, object: type[BasicSprite], pseudo_tiles: bool) list[BasicSprite]
	}
	class Collectable {
		-PLAYER: type[BasicSprite]
		+is_collected: bool
		#collect() None
	}
	class PowerUp {
		+DIFF: PlayerDiff
	}
	class MovingPowerUp {
		-SPEED: float
		-START: Vector2
		-DESTINATION: Vector2
		-DIR: Vector2
		-to_end: bool
		-INTERPOLATOR: InterpolationSystem
	}
	class UI {
		-start_menu: UIScreen
		-current_screen: UIScreen
		+SPRITES: pygame.sprite.Group | None
		+set_start_menu(start_menu: UIScreen) None
		+open_start_menu() None
		+switch_ui(screen: UIScreen) None
		+clear_ui() None
		+press_buttons() Control
	}
	class UIScreen {
		+SPRITES: pygame.sprite.Group
		-BUTTONS: list[Button]
		+add_text(text: str, transform: Transform) None
		+add_button(sprite_path: str, transform: Transform, callback: Callable[[], Control]) None
		+press_buttons() Control | None
	}
	class Text {
		-get_max_point_size(text: str, max_size: Vector2) int
	}
	class Button {
		-CALLBACK: Callable[[], Control]
		+update() Control | None
	}
	class Config {
		<<Singleton>>
		+FIXED_DT: float
		+MAX_DT: float
		+MAX_FPS: int
		+screen_size: Vector2
	}
	class Frame {
		-MAX_DT: float
		-SCREEN: pygame.Surface
		-CLOCK: pygame.Clock
		-RENDER_GROUPS: list[pygame.sprite.Group]
		-dt: float
		-fixed_steps: float
		+dt() float
		+fixed_steps() float
		+next() None
		+render() None
		+add_sprite_group(group: pygame.sprite.Group) None
		+remove_sprite_group(group: pygame.sprite.Group) None
		+clear_sprite_group() None
	}
	class BasicSprite {
		+transform: Transform
		+edge_offset: Vector2
		+topleft: Vector2
		+botright: Vector2
		+screen_size: Vector2
		+FIXED_DT: float
		#set_center(pos: Vector2) None
		#move_to(new_pos: Vector2) None
		#move_by(offset: Vector2) None
		-rescale() None
		#set_size(new_size: Vector2) None
		#set_image(image: pygame.Surface) None
		#load_image(sprite_path: str | None) None
		+overlap(other: type[BasicSprite]) bool
		+update() None
		+fixed_update() None
	}
	class Command {
		<<Enum>>
		WAIT
		OPEN_MENU
		SWITCH_UI
		OPEN_LEVEL
		CLOSE_LEVEL
		CLOSE_GAME
	}
	class Control {
		+command: Command
		+parameter: Any
		+wait() Control
		+open_menu() Control
		+switch_ui(screen: UIScreen) Control
		+open_level(level_name: str) Control
		+close_level() Control
		+close_game() Control
	}
	class Transform {
		<<dataclass>>
		+size: Vector2
		+pos: Vector2
	}
	class JumpInfo {
		<<dataclass>>
		+on_ground: bool
		+force: int
		+air_jumps: int
		+def_air_jumps: int
	}
	class DashInfo {
		<<dataclass>>
		+is_active: bool
		+speed: float
		+distance: float
		+left: float
		+count: int
		+def_count: int
	}
	class PlayerDiff {
		<<dataclass>>
		+air_jumps: int
		+def_air_jumps: int
		+dashes: int
		+def_dashes: int
	}
	class JumpParams {
		<<dataclass>>
		+dist: float
		+height: float
		+time: float
	}
	class DashParams {
		<<dataclass>>
		+dist: float
		+time: float
	}
	class PhysicsSystem {
		-VELOCITY: Vector2
		-GRAVITY: float
		-JUMP: JumpInfo
		-DASH: DashInfo
		-SPEED: float
		-dir: float
		+on_ground: bool
		+apply_diff(diff: PlayerDiff) None
		+collide(obj: type[BasicSprite], ground: TilemapLayer) None
		+apply_grav() None
		+run(dir: float) None
		+dash() None
		+jump() None
		+move() Vector2
	}
	class InterpolationSystem {
		-last_pos: Vector2
		+update_last_pos(pos: Vector2) None
		+interpolate_pos(pos: Vector2) Vector2
	}
	class Interpolatable {
		<<Interface>>
		+interpolate_sprite_pos() None
	}
```
