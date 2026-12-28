import unittest

from pricing import order_total


class PricingTests(unittest.TestCase):
    def test_small_order(self):
        self.assertEqual(order_total(2000), 2599)

    def test_member_discount(self):
        self.assertEqual(order_total(12000, True), 10800)

    def test_negative_subtotal(self):
        with self.assertRaises(ValueError):
            order_total(-1)

    def test_zero_subtotal(self):
        self.assertEqual(order_total(0), 599)

    def test_shipping_boundary(self):
        self.assertEqual(order_total(4999), 5598)
        self.assertEqual(order_total(5000), 5000)
        self.assertEqual(order_total(5001), 5001)

    def test_discount_boundary(self):
        self.assertEqual(order_total(9999, True), 9999)
        self.assertEqual(order_total(10000, True), 9000)

    def test_non_member_above_discount_threshold(self):
        self.assertEqual(order_total(12000), 12000)
        self.assertEqual(order_total(12000, False), 12000)

    def test_discount_rounding(self):
        result = order_total(10001, True)
        self.assertEqual(result, 9001)
        self.assertIs(type(result), int)


if __name__ == "__main__":
    unittest.main()
