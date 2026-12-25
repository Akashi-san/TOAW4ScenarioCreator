import unittest
from xml.etree import ElementTree as ET
from src import sce

class Tracks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b=bytearray(sce.EVENT+180*12)

    def setUp(self):
        self.doc=ET.fromstring('<GAME><EVENTS/></GAME>')

    def event(self,side,v,tr='Turn',**args):
        t=self.doc.find('EVENTS')
        return ET.SubElement(t,'EVENT',ID=str(len(t)+1),TRIGGER=tr,
                             EFFECT=f'Force {side} track',VALUE=str(v),**args)

    def run_writer(self):
        sce.write_events(self.b,self.doc,(37,23))

    def test_both_sides_all_tracks(self):
        for side in (1,2):
            for v in range(5):
                self.event(side,v,f'{3-side} occupies',X=str(v),Y='22')
        self.run_writer()
        for i in range(10):
            a=sce.read(self.b,sce.EVENT+180*i,10)
            self.assertEqual(a,(2-i//5,i%5,22,i%5,10000,0,100,0,4,62+i//5))

    def test_chain(self):
        self.event(1,1,'1 occupies',Y='4')
        self.event(2,3,'Event activated',CONTINGENCY='1',TURN='2')
        self.run_writer()
        self.assertEqual(sce.read(self.b,sce.EVENT+180,10),(6,0,0,3,0,2,100,0,4,63))

    def test_limits(self):
        e=self.event(1,5,'2 occupies',X='1',Y='4')
        for v,x in [(5,1),(-1,1),(3,37)]:
            e.attrib.update(VALUE=str(v),X=str(x))
            with self.assertRaises(ValueError): self.run_writer()

    def test_cycle(self):
        self.event(1,0,'Event activated',CONTINGENCY='2')
        self.event(2,1,'Event activated',CONTINGENCY='1')
        with self.assertRaisesRegex(ValueError,'Cyclic'): self.run_writer()
