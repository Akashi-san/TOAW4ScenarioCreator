
import unittest

from src.scenario_rules import check_fire_screen, check_major_ferry


class ScreenTests(unittest.TestCase):
    def test_hq_icon(self):
        from src.scenario_rules import headquarters_icon
        for level in ('Battalion', 'Regiment', 'Brigade', 'Division'):
            self.assertEqual(headquarters_icon(level), 0)
        for level in ('Corps', 'Army', 'Army Group', 'Theater', 'Supreme Command'):
            self.assertEqual(headquarters_icon(level), 1)
        with self.assertRaises(ValueError):
            headquarters_icon(None)

    def test_screen(self):
        rows = [(1, 5, 2, 'fire'), (2, 6, 3, 'fire'), (2, 7, 3, 'other'), (1, 8, 8, 'fire')]
        adjacent = lambda x: [x - 1, x + 1]
        self.assertEqual(check_fire_screen(rows, adjacent), [(1, 5), (2, 6)])
        rows.append((2, 9, 3, 'screen'))
        self.assertEqual(check_fire_screen(rows, adjacent, {(1, 8)}), [(1, 5), (1, 8)])

    def test_threshold(self):
        for n in (1, 2):
            with self.assertRaises(ValueError):
                check_major_ferry(n, 5)
        self.assertEqual(check_major_ferry(3, 5), 15)
