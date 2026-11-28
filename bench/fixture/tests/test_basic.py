import unittest

from shopkit.inventory import Inventory, Item
from shopkit.tax import vat_amount


class Basic(unittest.TestCase):
    def test_vat(self):
        self.assertEqual(vat_amount(100, "FR"), 20.0)

    def test_inventory(self):
        inv = Inventory()
        inv.add(Item("pen", 1.5, 10))
        inv.remove_stock("pen", 3)
        self.assertEqual(inv.get("pen").stock, 7)


if __name__ == "__main__":
    unittest.main()
