import unittest

import widgets


class WidgetTests(unittest.TestCase):
    def test_catalog_loads(self):
        self.assertEqual(len(widgets.load()), 4)

    def test_heaviest(self):
        self.assertEqual(widgets.heaviest(widgets.load()), "flange")
        self.assertIsNone(widgets.heaviest([]))

    def test_by_colour(self):
        self.assertEqual(widgets.by_colour(widgets.load(), "red"), ["sprocket", "grommet"])


if __name__ == "__main__":
    unittest.main()
