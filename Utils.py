from pygame import Vector2
from enum import Enum, auto

class Interval(Enum):
    """Enum desctibing Interval types."""
    CLOSED = auto()
    LEFTOPEN = auto()
    RIGHTOPEN = auto()
    OPEN = auto()

def clamp(value: float, min_val: float, max_val: float):
    """
    Clamps the value between minimal and maximal values.
    Raises ValueError if max is less than min.
    """
    if (max_val < min_val):
        raise ValueError("Maximum value can't be less than minimum value.")
    return min(max_val, max(min_val, value))

def direction(statement: bool) -> int:
    """Returns 1 if the statement is true and -1 if it's false"""
    return 2 * statement - 1

def in_interval(value: float, min: float, max: float, interval: Interval) -> bool:
    """
    Checks if the value is in interval of a certain type.
    Raises ValueError if max is less than min.
    """
    if (max < min):
        raise ValueError("Maximum value can't be less than minimum value.")
    result: bool = None
    match (interval):
        case Interval.CLOSED:
            result = min <= value and value <= max
        case Interval.LEFTOPEN:
            result = min < value and value <= max
        case Interval.RIGHTOPEN:
            result = min <= value and value < max
        case Interval.OPEN:
            result = min < value and value < max
    return result

def in_rect(value: Vector2, topleft: Vector2, botright: Vector2, interval: Interval) -> bool:
    """
    Checks if the point is inside the rect.
    Interval types define if rect borders are included in rect.
    Raises ValueError if one of the elements of bottom right point is less then elements of top left point respectively.
    """
    result_x: bool = in_interval(value.x, topleft.x, botright.x, interval)
    result_y: bool = in_interval(value.y, topleft.y, botright.y, interval)
    return result_x and result_y

def vector2_div(dividend_vector: Vector2, divisor_vector: Vector2) -> Vector2:
    """
    Divides vectors elementwise.
    Raises ValueError if one of the elements of divisor_vector equals 0.
    """
    if (divisor_vector.x == 0 or divisor_vector.y == 0):
        raise ValueError("Divisor vector can't have elements equal to 0.")
    return Vector2(dividend_vector.x / divisor_vector.x, dividend_vector.y / divisor_vector.y)

def vector2_mult(first_vector: Vector2, second_vector: Vector2) -> Vector2:
    """Multiplies vectors elementwise."""
    return Vector2(first_vector.x * second_vector.x, first_vector.y * second_vector.y)

def trunc_vector2(vector: Vector2) -> Vector2:
    """Truncates elements of the vector."""
    return Vector2(int(vector.x), int(vector.y))

def abs_vector2(vector: Vector2) -> Vector2:
    """Returns a vector with absolute values as elements."""
    return Vector2(abs(vector.x), abs(vector.y))

def round_vector2(vector: Vector2, digits: int = 0) -> Vector2:
    """Rounds the vector elementwise."""
    return Vector2(round(vector.x, digits), round(vector.y, digits))

def check_vector(vector: Vector2, can_be_zero: bool, is_float: bool) -> bool:
    """
    Checks if vector doesn't have negative values.
    Also checks for zeroes and type of values according to parameters.
    """
    not_negative: bool = vector.x >= 0 and vector.y >= 0
    is_zero: bool = vector.x == 0 or vector.y == 0
    is_int: bool = (vector.x - int(vector.x)) == 0 and (vector.y - int(vector.y)) == 0
    return not_negative and (can_be_zero or not is_zero) and (is_float or is_int)

def point_to_vector(point: tuple[float, float] | list[float]) -> Vector2:
    """
    Converts tuple or a list to a vector.
    Raises ValueError if length of the tuple or list isn't equal to 2
    """
    if (len(point) != 2):
        raise ValueError("Size of point must be at least 2.")
    return Vector2(point[0], point[1])

