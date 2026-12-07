from typing import Any

class Node:
    def __init__(self, type: type | tuple[type, ...]) -> None:
        self.type: type | tuple[type, ...] = type

    def validate(self, value: Any) -> bool:
        return isinstance(value, self.type)

class StringNode(Node):
    def __init__(self, can_be_none: bool = True) -> None:
        super().__init__(str)
        self.can_be_none: bool = can_be_none

    def validate(self, value) -> bool:
        return super().validate(value) or (self.can_be_none and value == None)

class NumberNode(Node):
    def __init__(self, is_float: bool) -> None:
        types: int | tuple[int, float] = int
        if (is_float):
            types = (int, float)
        super().__init__(types)

    def validate(self, value: Any) -> bool:
        return super().validate(value)

class DictNode(Node):
    def __init__(self) -> None:
        super().__init__(dict)
        self.values: dict[str, type[Node]] = dict()

    def __getitem__(self, key: str) -> type[Node]:
        return self.values[key]

    def __setitem__(self, key: str, value: type[Node]) -> None:
        self.values[key] = value
    
    def validate(self, value: Any) -> bool:
        if (not super().validate(value)):
            return False
        for key, node in self.values.items():
            if (not (key in value and node.validate(value[key]))):
                return False
        return True

class ListNode(Node):
    def __init__(self, node: type[Node], size: int = 0) -> None:
        super().__init__(list)
        self.node: type[Node] = node
        self.size: int = size
    
    def validate(self, value: Any) -> bool:
        if (not (super().validate(value) and (self.size == 0 or self.size == len(value)))):
            return False
        for item in value:
            if (not self.node.validate(item)):
                return False
        return True

class VectorNode(ListNode):
    def __init__(self, is_float: bool) -> None:
        super().__init__(NumberNode(is_float), 2)

