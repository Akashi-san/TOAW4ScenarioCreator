"""Rules, single-record round trips and read-only checks. No scenario builds."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from src import counter_colors as cc, sce
from src.north import ROOT, check_counter_ids
from src.north_colors import audit
from src.north_region import counter_service


class CounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = cc.load_rules()

    def test_reference_keys(self):
        self.assertEqual([cc.resolve(self.rules, 'US', k).id
                          for k in ('army','air','marines','special','navy')], [15,16,17,18,19])
        self.assertEqual([cc.resolve(self.rules, 'CN', k).id
                          for k in ('army','navy','air','missile','armed_police')], [39,37,38,35,36])
        with self.assertRaises(ValueError):
            cc.resolve(self.rules, '???', 'army')

    def test_service_not_terrain(self):
        row = dict(Country='FRG', Role='air', Name='Marineflieger')
        self.assertEqual(counter_service(row, 'Strike'), 'navy')
        row.update(Country='US', Name='Flights')
        self.assertEqual(counter_service(row, 'Cobra'), 'army')
        self.assertEqual(counter_service(row, 'CAP'), 'air')
        row.update(Service='navy')
        self.assertEqual(counter_service(row, 'Cobra'), 'navy')

    def test_collision_includes_opposite_sides(self):
        picks = [(1, 'RU', self.rules['RU','army']), (2, 'SU', self.rules['SU','air'])]
        self.assertEqual(cc.conflicts(picks)[0][:2], ('family','深红'))
        self.assertFalse(cc.conflicts([(1,'US',self.rules['US',s]) for s in ('navy','air')]))

    def test_bad_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'bad.csv'
            head, first = cc.RULES.read_text('utf8').splitlines()[:2]
            for lines in ([first,first],[first.replace(',39,',',110,')]):
                path.write_text('\n'.join([head,*lines]), encoding='utf8')
                with self.assertRaises(ValueError):
                    cc.load_rules(path)

    @patch.object(sce, 'UNIT', 0)
    def test_single_slot(self):
        doc = ET.fromstring('<GAME><OOB><FORCE ID="1"><FORMATION>'
                            '<UNIT ID="1" NAME="Mock" ICON="Infantry" SIZE="Company" '
                            'EXPERIENCE="untried" PROFICIENCY="60" READINESS="90" SUPPLY="85" '
                            'EMPHASIS="Limit Losses" STATUS="8" X="1" Y="2">'
                            '<EQUIPMENT ID="1" NAME="Mock gear" NUMBER="7" MAX="10"/>'
                            '</UNIT></FORMATION></FORCE></OOB></GAME>')
        unit = doc.find('.//UNIT')
        slot = bytearray(500)
        for rule in self.rules.values():
            unit.set('COLOR', str(rule.id))
            sce.write_unit(slot, unit, 1, 0, (4,4), {}, {'Mock gear':[1]}, {})
            check_counter_ids(doc, slot)
            slot[408] ^= 1
            with self.assertRaises(ValueError):
                check_counter_ids(doc, slot)
            slot[408] ^= 129
            with self.assertRaises(ValueError):
                check_counter_ids(doc, slot)

    @unittest.skipUnless((ROOT/'v03/OOB.csv').is_file(), 'Local reference data required')
    def test_audit_existing_archive(self):
        sample = audit(ROOT/'v03')
        self.assertEqual(len(sample), 239)
        self.assertEqual(len({c.family for *_, c in sample}), 6)
        self.assertEqual(len({c.country for *_, c in sample}), 6)
        self.assertEqual(len({c.id for *_, c in sample}), 14)
