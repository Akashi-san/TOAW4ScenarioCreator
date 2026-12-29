"""Synthetic fixtures for event slots, two-sided ports and equipment variants."""
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from src import sce, scenario_rules, sce_variants


class Options(unittest.TestCase):
    def encode(self, *rows):
        doc = ET.fromstring('<GAME><OOB><FORCE ID="2"><FORMATION><UNIT ID="3"/>'
                            '</FORMATION></FORCE></OOB><EVENTS/></GAME>')
        for i, attrs in enumerate(rows, 1):
            ET.SubElement(doc.find('EVENTS'), 'EVENT', ID=str(i), **attrs)
        with patch.object(sce, 'EVENT', 66024):
            raw = bytearray(66024 + 180*len(rows))
            sce.write_events(raw, doc, (20, 20))
            return [sce.read(raw,66024+180*i,10) for i in range(len(rows))]

    def test_option_relay_and_cancellation(self):
        rows = self.encode(
            dict(TRIGGER='Turn', EFFECT='Theater Option 2', VALUE='1', NEWS='Call reserve'),
            dict(TRIGGER='Event activated', CONTINGENCY='2', EFFECT='News only'),
            dict(TRIGGER='Event activated', CONTINGENCY='2', EFFECT='Theater Option 2',
                 VALUE='9999', NEWS='Call reserve'),
            dict(TRIGGER='Event cancelled', CONTINGENCY='1', EFFECT='PO 2 Activate', VALUE='1'))
        self.assertEqual(rows[0][3:10], (1,10000,0,100,0,4,61))
        self.assertEqual(rows[1][4], 1)
        self.assertEqual(rows[2][3],9999)
        self.assertEqual(rows[3], (7,0,0,1,0,0,100,0,4,66))

    def test_reject_orphans_and_cycles(self):
        for effect in ('Activate event','Cancel event','Theater Option 1','PO 1 Activate'):
            with self.assertRaises(ValueError):
                self.encode(dict(TRIGGER='Turn', EFFECT=effect, VALUE='1', NEWS='Test'))
        with self.assertRaises(ValueError):
            self.encode(dict(TRIGGER='Event activated', CONTINGENCY='1', EFFECT='News only'))
        with self.assertRaises(ValueError):
            self.encode(dict(TRIGGER='Event activated', CONTINGENCY='2', EFFECT='News only'),
                        dict(TRIGGER='Event cancelled', CONTINGENCY='1', EFFECT='News only'))

    def test_unit_slot_and_variable(self):
        records = self.encode(
            dict(TRIGGER='Unit destroyed', EFFECT='News only', VALUE='10002'),
            dict(TRIGGER='Event activated', CONTINGENCY='1', EFFECT='Variable +', VALUE='1'),
            dict(TRIGGER='Variable value', EFFECT='News only', VALUE='4'),
            dict(TRIGGER='1 uses nuclear', EFFECT='Nuclear OK 2', VALUE='3'),
            dict(TRIGGER='2 uses nuclear', EFFECT='Nuclear OK 1', VALUE='2'))
        self.assertEqual([(r[0],r[9]) for r in records],[(15,11),(6,58),(14,11),(10,16),(11,15)])
        with self.assertRaises(ValueError):
            self.encode(dict(TRIGGER='Unit destroyed', EFFECT='News only', VALUE='2'))
        with self.assertRaises(ValueError):
            self.encode(dict(TRIGGER='Turn', EFFECT='Nuclear OK 1', VALUE='100'))

    def test_shared_port_requires_opt_in_and_both_nodes(self):
        doc = ET.fromstring('<GAME><MAP><CELL loc="1,2"/></MAP><SUPPLIES/></GAME>')
        points = {(1,1,2):35, (2,1,2):40}
        for (s,x,y),v in points.items():
            node = ET.SubElement(doc.find('SUPPLIES'),'FORCE',ID=str(s))
            ET.SubElement(node,'NODE',ID='1',x='1',y='2',supply=str(v))
        def set_hex(flags=1, zone=0):
            cell = [0]*48
            cell[38],cell[41] = flags,zone
            doc.find('MAP/CELL').set('b','/'+ '/'.join(map(str,cell)))
        set_hex()
        with self.assertRaises(ValueError):
            scenario_rules.check_supply_map(doc, points)
        scenario_rules.check_supply_map(doc,points,shared_ports={(1,2)})
        for flags,zone in [(0,0),(17,0),(1,16)]:
            set_hex(flags,zone)
            with self.assertRaises(ValueError):
                scenario_rules.check_supply_map(doc,points,shared_ports={(1,2)})
        set_hex()
        with self.assertRaises(ValueError):
            scenario_rules.check_supply_map(doc, {(1,1,2):35},shared_ports={(1,2)})

    def test_equipment_is_atomic(self):
        data = bytearray(5000*156)
        db = ET.Element('UNITS_DATABASE')
        for i in range(5000):
            ET.SubElement(db,'ITEM_'+str(i))
        for i,label in [(1,'Original'),(2,'New')]:
            ET.SubElement(db[i],'NAME').text = label
            ET.SubElement(db[i],'COUNTRY').text = 'Example'
        with patch.object(sce,'SIZE',len(data)), patch.object(sce,'EQ',64), \
                patch.object(sce_variants,'weapon_row',return_value=bytes(64)):
            sce.name(data,220,36,'Original')
            sce.name(data,376,36,'Spare Equipment')
            sce.name(data,412,28,'Do not use')
            before = data[:]
            for invalid in [{2:(1,{'AA':8})}, {2:(1,{'AP':1})}, {2:(1,{}),3:(1,{})}]:
                with self.assertRaises(ValueError):
                    sce_variants.install(data,db,invalid)
                self.assertEqual(data,before)
            sce_variants.install(data,db,{2:(1,{})})
            self.assertEqual(sce.text(data,376,36),'New')
            self.assertEqual(data[:312],before[:312])
            self.assertEqual(data[460:],before[460:])

    def test_ship_defense_caches(self):
        data = bytearray(5000 * 156)
        db = ET.Element('UNITS_DATABASE')
        for i in range(5000):
            ET.SubElement(db, 'ITEM_' + str(i))
        for i, label in [(1, 'Other'), (1341, 'Ship'), (3000, 'Variant')]:
            ET.SubElement(db[i], 'NAME').text = label
            ET.SubElement(db[i], 'COUNTRY').text = 'Example'
            sce.name(data, i * 156 + 64, 36, label if i != 3000 else 'Spare Equipment')
        start = 3000 * 156
        sce.name(data, start + 100, 28, 'Do not use')
        for offset in (28, 136, 144):
            sce.put(data, 1341 * 156 + offset, 120)
        sce.put(data, 1341 * 156 + 140, 30)
        def row(item):
            if item is db[3000]:
                result = bytearray(64)
                sce.put(result, 28, 38)
                return result
            pos = int(item.tag[5:]) * 156
            return data[pos:pos+64]
        with patch.object(sce, 'SIZE', len(data)), patch.object(sce, 'EQ', 64), \
                patch.object(sce_variants, 'weapon_row', side_effect=row):
            with self.assertRaises(ValueError):
                sce_variants.install(data, db, {3000: (1, {'DF': 38})})
            sce_variants.install(data, db, {3000: (1341, {'DF': 38})})
            self.assertEqual(sce.read(data, start + 136, 3), (38, 30, 38))
            self.assertEqual(sce.read(data, 1341 * 156 + 136, 3), (120, 30, 120))
