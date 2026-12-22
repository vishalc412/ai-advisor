import unittest

from app.rates import quote


class Quote(unittest.TestCase):
    def test_base_price(self):
        self.assertEqual(quote("north", 1), 1200)

    def test_weight(self):
        self.assertEqual(quote("west", 3), 1580 + 2 * 85)

    def test_unknown_zone(self):
        with self.assertRaises(ValueError):
            quote("moon", 1)


if __name__ == "__main__":
    unittest.main()
