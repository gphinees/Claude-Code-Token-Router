from _common import ok
from shopkit.inventory import Item
i = Item("pen", 1.0, 3)
ok(hasattr(i, "sku") and i.sku == "", "sku default")
ok(Item("a", 1.0, 1, "X1").sku == "X1" or Item("a", 1.0, 1, sku="X1").sku == "X1", "sku positional/keyword")
ok(i.to_dict().get("sku") == "" and i.to_dict()["name"] == "pen", "to_dict")
print("PASS")
