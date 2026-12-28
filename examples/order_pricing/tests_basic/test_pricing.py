import unittest

from pricing import order_total


class PricingTests(unittest.TestCase):
    def test_small_order(self):
        self.assertEqual(order_total(2000), 2599)

    def test_member_discount(self):
        self.assertEqual(order_total(12000, True), 10800)


if __name__ == "__main__":
    unittest.main()
