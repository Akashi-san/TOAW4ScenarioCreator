"""Structural tests with invented map data and equipment names, no game assets."""
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from src import sce as s


def grid(w, h, with_name=False):
    m = ET.Element('MAP', version='100', offsetx='0', offsety='0', minx='0', miny='0',
                   maxx=str(w-1), maxy=str(h-1))
    for x in range(w):
        for y in range(h):
            ET.SubElement(m,'CELL',loc=f'{x},{y}',b='/1'*47+f'/{(x+2*y)%256}')
    if with_name:
        ET.SubElement(m,'PLACE',ID='4000',loc=f'{w-1},{h-1}',name='#2Test Lake')
    return m


def example():
    root = ET.Element('OOB')
    for side,x in [(1,0),(2,9)]:
        force = ET.SubElement(root,'FORCE',ID=str(side))
        form = ET.SubElement(force,'FORMATION',ID='1',NAME='Test',PROFICIENCY='60',
                             SUPPLY='95',SUPPORTSCOPE='Army Support',ORDERS='Defend',
                             EMPHASIS='Limit Losses')
        for uid in range(1,4):
            u = ET.SubElement(form,'UNIT',ID=str(uid),NAME=f'Test {uid}',COLOR='7',ICON='Infantry',
                              SIZE='Company',EXPERIENCE='veteran',PROFICIENCY='60',
                              READINESS='90',SUPPLY='85',EMPHASIS='Limit Losses',STATUS='8')
            if uid==3:
                u.attrib.update(STATUS='2',GOINGTOX=str(x),GOINGTOY='5',ENTRY='2')
            else:
                u.attrib.update(X=str(x),Y='3')
            ET.SubElement(u,'EQUIPMENT',ID='24',NAME='Test rifle',NUMBER='7',MAX='10')
    return root


class Writer(unittest.TestCase):
    def test_scenario_line_endings(self):
        raw = 'HQ\r\nA\n\nB\rC'
        expected = 'HQ\r\nA\r\n\r\nB\r\nC'
        self.assertEqual(s.scenario_text(raw), expected)
        self.assertEqual(s.scenario_text(expected), expected)
        buf = bytearray(66000)
        s.header(buf, 'Title', raw, [])
        self.assertEqual(s.text(buf, 292, 16384), expected)
        with self.assertRaises(ValueError):
            s.header(buf, 'Title', 'x' * 16381 + '\nY', [])

    @classmethod
    def setUpClass(cls):
        cls.data = bytearray(s.SIZE)
        s.name(cls.data,s.EQ+156,36,'Test rifle')
        s.put(cls.data,66020,2)

    def setUp(self):
        self.b = self.data
        s.map_data(self.b,grid(10,10))
        s.clear_oob(self.b)
        self.forces = example()

    def write(self, bindings=None):
        s.write_oob(self.b,list(self.forces),(10,10),{2:True},bindings or {})

    def test_expand_shrink(self):
        for m in (grid(25,71,True),grid(700,1,True),grid(1,700),grid(11,8)):
            s.map_data(self.b,m)
            s.map_data(self.b,m,True)
        self.assertEqual(s.read(self.b,s.PLACE+3999*36,2),(999,0))

    def test_bad_grid(self):
        for key in ('duplicate','short','missing','outside','big','name'):
            m = grid(4,4,True)
            if key=='duplicate':m[1].set('loc','0,0')
            if key=='short':m[0].set('b','/1/2')
            if key=='missing':m.remove(m[0])
            if key=='outside':m[-1].set('loc','4,0')
            if key=='big':m.set('maxx','700')
            if key=='name':m[-1].set('name','A'*25)
            with self.subTest(key=key),self.assertRaises(ValueError):
                s.map_data(self.b,m)

    def test_new_forces(self):
        self.forces[1][0][1].set('NEXT','1')
        self.write()
        self.assertEqual(s.audit_links(self.b,(10,10)),(4,2))
        self.assertEqual(s.read(self.b,s.FORM+6140*2000+20,4),(10000,10001,10002,20000))
        k = s.UNIT+500*10001
        self.assertEqual(s.read(self.b,k+440),(10000,))
        self.assertEqual(s.read(self.b,k+20+16*23,4),(1,7,10,0))
        self.assertEqual(s.read(self.b,k+500+444,6),(999,999,2,1,9,5))
        s.put(self.b,k+440,10001)
        with self.assertRaises(ValueError):
            s.audit_links(self.b,(10,10))

    def test_bad_links(self):
        for i,k,v in [(0,'NEXT','1'),(0,'X','10'),(1,'ID','1'),(2,'ENTRY','3'),
                      (0,'ICON','Headquarters'),(0,'CHARACTERISTICS','0'),(2,'GOINGTOY','-1')]:
            self.forces=example()
            self.forces[0][0][i].set(k,v)
            with self.subTest(k=k,v=v),self.assertRaises(ValueError):
                self.write()

    def test_catalog(self):
        s.name(self.b,s.EQ+312,36,'Test rifle')
        try:
            with self.assertRaises(ValueError):
                self.write()
            self.write({f'{side}/{u}/24':2 for side in (1,2) for u in (1,2,3)})
            self.assertEqual(s.read(self.b,s.UNIT+388),(2,))
        finally:
            s.name(self.b,s.EQ+312,36,'')

    def test_equipment_limits(self):
        for key,v in [('NUMBER','11'),('MAX','0'),('ID','25'),('NAME','Missing')]:
            self.forces=example()
            self.forces[0][0][0][0].set(key,v)
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.write()

    def test_unknown_shell(self):
        with self.assertRaises(ValueError):
            s.base_image(bytes(self.data),grid(1,1))

    def test_shrink_clears_entities(self):
        self.write()
        s.put(self.b,s.SUP,3,3,90)
        s.put(self.b,s.REP,7,3)
        s.put(self.b,s.EVENT,3)
        s.put(self.b,s.CACHE,1234)
        s.map_data(self.b,grid(3,3))
        s.clear_oob(self.b)
        s.reset_events(self.b)
        self.assertEqual(s.read(self.b,s.REP,5),(0,0,0,1999,0))
        self.assertEqual(s.read(self.b,s.SUP,3),(999,999,0))
        self.assertEqual(s.read(self.b,s.CACHE),(0,))
        self.assertEqual(s.read(self.b,s.EVENT),(0,))
        self.assertEqual(s.read(self.b,66008,2),(0,0))
        self.assertEqual(s.audit_links(self.b,(3,3)),(0,0))

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'case.sce'
            p.write_bytes(b'old')
            with self.assertRaises(FileExistsError):
                s.publish(p,self.b,grid(10,10))
            self.assertEqual(p.read_bytes(),b'old')
