"""Integration checks use the local, private scene from the transfer when present."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from src import sce,coast,edge_terrain
from src.north import FIX, SHELL, lab, ROOT

@unittest.skipUnless(SHELL.is_file() and FIX.is_file() and (ROOT/'inputs/formations.csv').is_file(),
                     'Local test inputs required (see README.md)')
class NorthernPassage(unittest.TestCase):
    def test_schwerin_diagnostic_preserves_plans(self):
        from src.north import occupation_probe
        probe=occupation_probe()
        self.assertEqual(probe.find('HEADER').get('name'),'Hamburg Probe')
        self.assertEqual(ET.tostring(probe.find('EVENTS')),ET.tostring(self.doc.find('EVENTS')))
        self.assertEqual([ET.tostring(v) for v in probe.findall('.//OBJECTIVES')],
                         [ET.tostring(v) for v in self.doc.findall('.//OBJECTIVES')])
        def units(doc):
            return {(f.get('ID'),u.get('ID')):u for f in doc.findall('OOB/FORCE')
                    for u in f.findall('FORMATION/UNIT')}
        orig,other=units(self.doc),units(probe)
        self.assertEqual(orig.keys(),other.keys())
        shifted={('1',u.get('ID')) for u in self.doc.find('OOB/FORCE/FORMATION').findall('UNIT')}
        self.assertEqual(len(shifted),8)
        for key,u in orig.items():
            expected=dict(u.attrib)
            if key in shifted:
                expected['X']=str(int(u.get('X'))+4)
            if key==('2','11'):
                expected.update(X='60',Y='40',STATUS='8')
            self.assertEqual(expected,other[key].attrib)
            self.assertEqual(list(map(ET.tostring,u)),list(map(ET.tostring,other[key])))
        changes=[]
        for a,b in zip(self.doc.findall('MAP/CELL'),probe.findall('MAP/CELL'),strict=True):
            self.assertEqual(a.get('loc'),b.get('loc'))
            changes.extend((a.get('loc'),idx,x,y) for idx,(x,y) in
                           enumerate(zip(sce.cell(a),sce.cell(b),strict=True)) if x!=y)
        self.assertEqual(changes,[('60,40',39,0,1)])

    def test_native_last_turn(self):
        self.assertEqual(len(self.doc.findall('EVENTS/EVENT')),41)
        self.assertEqual(self.doc.findall('EVENTS/EVENT[@EFFECT="End normal"]'),[])
        self.assertEqual(self.doc.find('CALENDAR').get('finalTurn'),'23')
        self.assertEqual(self.doc.find('HEADER').get('name'),'Hamburg 1989')

    def test_optional_end_after_last_day(self):
        from src.north_region import init, plans_and_events
        fixed=init(fixed_end=True)
        with TemporaryDirectory() as tmp:
            plans_and_events(fixed,self.map,Path(tmp),fixed_end=True)
        self.assertEqual(fixed.find('CALENDAR').attrib,self.doc.find('CALENDAR').attrib)
        self.assertEqual([e.attrib for e in fixed.find('EVENTS')][:-1],
                         [e.attrib for e in self.doc.find('EVENTS')])
        image=bytearray(sce.EVENT+180*42)
        sce.write_events(image,fixed,(80,60))
        final=fixed.findall('EVENTS/EVENT[@EFFECT="End normal"]')
        self.assertEqual(len(final),1)
        self.assertEqual((final[0].get('TRIGGER'),final[0].get('TURN')),('Turn','24'))
        self.assertEqual(sce.read(image,sce.EVENT+180*(int(final[0].get('ID'))-1),10),
                         (3,0,0,0,10000,24,100,0,4,10))
    @classmethod
    def setUpClass(cls):
        from src.north_region import Region, Army, init, rows
        cls.work=TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        cls.base=sce.load(SHELL)
        cls.map=Region()
        cls.doc=init()
        cls.map.export(cls.doc,Path(cls.work.name))
        cls.army=Army(cls.doc,cls.map,Path(cls.work.name))
        for row in rows('formations'):cls.army.formation(row)
        cls.army.finish()
        cls.data=sce.build(cls.base,cls.doc)
    def test_five_routes(self):
        routes={}
        for s,f,t,role,path,xy in self.army.tracks:
            if role not in ('guard','air','sea'):
                routes.setdefault((s,f),set()).add(xy)
        self.assertTrue(routes)
        self.assertEqual({len(v) for v in routes.values()},{5})
        for side in (1,2):
            evs=self.doc.findall(f'EVENTS/EVENT[@EFFECT="Force {side} track"]')
            self.assertEqual(sorted(int(e.get('VALUE')) for e in evs),list(range(5)))
            for e in evs[1:]:
                parent=self.doc.find('EVENTS/EVENT[@ID="'+e.get('CONTINGENCY')+'"]')
                self.assertEqual(parent.get('TRIGGER'),f'{3-side} occupies')
                cell=self.doc.find('MAP/CELL[@loc="'+parent.get('X')+','+parent.get('Y')+'"]')
                self.assertEqual(sce.cell(cell)[39],side-1)
    def test_gates(self):
        for mode in ('Clock','Gate','Race','Hold','Empty','Control','Cross','Clash'):
            d=lab(mode)
            b=sce.build(self.base,d)
            self.assertEqual(sce.audit_links(b,(37,23)),(14,2))
            for f in d.findall('.//FORMATION'):
                self.assertEqual(len({tuple((o.get('X'),o.get('Y')) for o in t) for t in f.findall('OBJECTIVES')}),5)
    def test_map_links_and_ports(self):
        grid=self.map
        self.assertEqual(sce.map_data(self.data,self.doc.find('MAP'),True),(80,60))
        edge_terrain.validate(grid.a,grid.nb,grid.term)
        self.assertEqual(len(grid.access.routes),12)
        for port,path in grid.access.routes.items():
            self.assertTrue(grid.a[port][38]&1)
            self.assertIn(-1,grid.nb[path[-1]])
            for origin,dest in zip([port]+path,path):
                self.assertIn(dest,grid.nb[origin])
                self.assertTrue(grid.a[dest][11])
        for i,r in enumerate(grid.a):
            for d,j in enumerate(grid.nb[i]):
                if r[43]>>d&1:
                    self.assertGreaterEqual(j,0)
                    self.assertTrue(grid.a[j][43]>>((d+3)%6)&1)
    def test_fresh_formation_and_unit_slots(self):
        self.assertEqual(sce.read(self.data,66008,2),(122,117))
        self.assertEqual(sce.audit_links(self.data,(80,60)),(139,100))
        self.assertEqual(sce.read(self.data,sce.CAL,8),(2,0,0,8,1988,0,23,1))
        self.assertEqual(len(self.army.units),239)
        self.assertEqual(len(self.army.equipment),1062)
        self.assertEqual(len({(u[0],u[4]) for u in self.army.units}),239)
        for s,uid,n,key,name,actual,full in self.army.equipment:
            off=sce.UNIT+500*((s-1)*10000+uid-1)+20+16*(n-1)
            self.assertEqual(sce.read(self.data,off,4),(key,actual,full,0))
            self.assertTrue(0<actual<=full)
    def test_arrivals_and_bases(self):
        for u in self.army.units:
            s,c,f,uid,label,icon,size,turn,x,y=u[:10]
            i=x*60+y
            k=sce.UNIT+500*((s-1)*10000+uid-1)
            if turn>1:
                self.assertEqual(sce.read(self.data,k+444,6),(999,999,1,turn-1,x,y))
            if 'Naval' in icon:self.assertIn(i,self.map.access.deep)
            else:
                self.assertIn(i,self.map.land)
                self.assertEqual(self.map.a[i][39],s-1)
            if icon.startswith('Jet') or 'Helicopter' in icon:self.assertIn(i,self.map.air)
        self.assertEqual({t for s,c,f,i,n,ic,sz,t,*_ in self.army.units if c=='US' and f=='2 AD Fwd'},{2})
        self.assertEqual({t for s,c,f,i,n,ic,sz,t,*_ in self.army.units if c=='DK' and 'Jyske' in f},{3,5,6})
