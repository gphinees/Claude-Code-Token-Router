from dataclasses import dataclass, asdict


@dataclass
class Item:
    name: str
    price: float
    stock: int = 0

    def to_dict(self):
        return asdict(self)


class Inventory:
    def __init__(self):
        self._items = {}

    def add(self, item):
        self._items[item.name] = item

    def get(self, name):
        return self._items.get(name)

    def remove_stock(self, name, qty):
        item = self._items[name]
        if qty > item.stock:
            raise ValueError("insufficient stock")
        item.stock -= qty
