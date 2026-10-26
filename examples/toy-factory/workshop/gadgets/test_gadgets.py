import unittest

import gadgets

GRAMS = {"sprocket": 40, "grommet": 12}


class GadgetTests(unittest.TestCase):
    def test_weight_and_price(self):
        self.assertEqual(gadgets.weight(["sprocket", "grommet", "grommet"], GRAMS), 64)
        self.assertEqual(gadgets.price(["sprocket"], GRAMS), 2.0)

    def test_unknown_part(self):
        with self.assertRaises(KeyError):
            gadgets.weight(["sprocket", "gizmo"], GRAMS)


if __name__ == "__main__":
    unittest.main()
