import unittest
from xml.etree.ElementTree import Element

from src import coast, sce
from src.network_review import connect, inspect_network, ROAD, RAIL, WATERWAY
from src.scenario_rules import headquarters_icon, set_formation_hq


class NetworkReviewTests(unittest.TestCase):
    def setUp(self):
        self.n = coast.neighbors(4, 4)
        self.cells = [bytearray(48) for _ in self.n]

    def test_gap_between_reciprocal_branches(self):
        for a, b in [(4, 5), (9, 10)]:
            connect(self.n, self.cells, a, b, RAIL, 33)
        report = inspect_network(self.n, self.cells, RAIL)
        self.assertFalse(report.unmatched)
        self.assertIn((5, 9), report.adjacent_ends)
        connect(self.n, self.cells, 5, 9, RAIL, 33)
        self.assertFalse(inspect_network(self.n, self.cells, RAIL).adjacent_ends)

    def test_water_mouth_and_mixed_grade(self):
        connect(self.n, self.cells, 4, 5, WATERWAY, 22)
        self.cells[6][11] = 63
        self.assertEqual(inspect_network(self.n, self.cells, WATERWAY).shore_ends, {5})
        connect(self.n, self.cells, 5, 6, WATERWAY, 23)
        result = inspect_network(self.n, self.cells, WATERWAY)
        self.assertEqual(result.water_contacts, {(5, 6)})
        self.assertFalse(result.shore_ends or result.unmatched)
        self.assertEqual(self.cells[5][23], 0)
        self.assertEqual(self.cells[6][23], 1)
        with self.assertRaises(ValueError):
            connect(self.n, self.cells, 5, 6, ROAD, 31)
        self.assertEqual(self.cells[5][31], 0)

    def test_grade_transition_and_bad_reverse(self):
        self.cells[5][32] = 64
        connect(self.n, self.cells, 5, 6, ROAD, 31)
        self.assertEqual(self.cells[5][32], 8)
        self.cells[6][31] = 0
        self.assertEqual(inspect_network(self.n, self.cells, ROAD).unmatched, {(5, 3)})
        self.cells[5][31] = 1
        with self.assertRaises(ValueError):
            inspect_network(self.n, self.cells, ROAD)

    def test_roles_round_trip_and_retain_colour(self):
        from src.scenario_rules import set_role_icon
        u = Element('UNIT', ICON='Infantry', ICONID='10', COLOR='5')
        for role, icon in [('internal_troops', 97), ('fortified_area', 101),
                           ('garrison_division', 101), ('jet_fighter_bomber', 71),
                           ('jet_front_bomber', 71)]:
            set_role_icon(u, role)
            self.assertEqual((sce.icon(u), u.get('COLOR')), (icon, '5'))
        with self.assertRaises(ValueError):
            set_role_icon(u, 'unspecified')

    def test_command_role_and_secondary(self):
        for size in ('Corps', 'Army'):
            hq = Element('UNIT', SIZE=size, ICON='Headquarters', ICONID='1',
                         SECONDARYICON='Ferry Engineer', SECONDARYICONID='84')
            set_formation_hq(hq)
            self.assertEqual((sce.icon(hq), sce.icon(hq, 'SECONDARY')), (0, -1))
            self.assertEqual(headquarters_icon(size, role='higher'), 1)
        with self.assertRaises(ValueError):
            headquarters_icon('Army', role='unknown')
        with self.assertRaises(ValueError):
            set_formation_hq(Element('UNIT', SIZE='Corps', ICON='Infantry'))
