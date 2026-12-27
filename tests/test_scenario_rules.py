"""No scenario build. Synthetic cases and optional checks on a read-only historical map."""
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from xml.etree import ElementTree as ET
from src import coast, sce, scenario_rules as rules
from src.north import ROOT, main
from src.scenario_review import release_allowed


class Design(TestCase):
    def test_command(self):
        index = {'Command Group':[167]}
        for size, count in zip(('Battalion','Regiment','Brigade','Division','Corps','Army',
                                'Army Group','Theater','Supreme Command'), (2,2,2,4,8,16,32,32,32), strict=True):
            self.assertEqual(rules.headquarters(size, index), (167, count))
        for bad in ({}, {'Command Group':[1,2]}):
            with self.assertRaises(ValueError):
                rules.headquarters('Army', bad)
        with self.assertRaises(ValueError):
            rules.headquarters('Unknown', index)
        self.assertEqual(rules.FLAGS, {'Warsaw Pact':105, 'NATO':114})

    def test_isolated_formation(self):
        from collections import Counter
        from src import counter_colors
        from src.north_region import Army
        from src.north_view import review_data
        from unittest.mock import patch
        # Isolated formation only. No map generator, historical shell or SCE build.
        army=Army.__new__(Army)
        a=[bytearray(48) for _ in range(6)]
        army.m=SimpleNamespace(loc={'A':0},xy=lambda i:(i,0),labels={},a=a)
        army.doc=ET.fromstring('<GAME><OOB><FORCE ID="1"/></OOB></GAME>')
        army.forces={1:army.doc.find('OOB/FORCE')}
        army.config=dict(briefs=[['plan','red','blue']]*5,notes='',air=[10,10],sea=[10,10])
        army.fixed={(1,'Group'):[1,4]}
        army.plans={1:[{}]*5}
        army.identities={}
        army.identity_rows=[]
        army.lift=[]
        army.colors={}
        army.rules=counter_colors.load_rules()
        army.year=1989
        army.arms=[]
        army.names={40:'Command Group',39:'Support Squad',3:'Police',810:'Truck'}
        army.index={v:[k] for k,v in army.names.items()}
        army.groups,army.serial=Counter(),Counter()
        army.units,army.equipment,army.decisions,army.deployed,army.tracks,army.manifest=[],[],[],[],[],[]
        row=dict(Side='1',Name='Group',Mission='cover',Role='guard',Order='Defend',Anchor='A',
                 Country='SU',Turn='1',Units='HQ SIG',HQSize='Army')
        army.formation(row)
        hq,sig=army.doc.findall('.//UNIT')
        self.assertEqual([hq.get('STATUS'),sig.get('STATUS')],['4','4'])
        self.assertEqual([hq.get('X'),sig.get('X')],['1','4'])
        self.assertEqual(hq[0].get('NAME'),'Command Group')
        self.assertEqual([hq[0].get(k) for k in ('NUMBER','MAX')],['16','16'])
        self.assertIsNone(sig.find('EQUIPMENT[@NAME="Command Group"]'))
        slot=bytearray(500)
        with patch.object(sce,'UNIT',0):
            sce.write_unit(slot,hq,1,0,(6,1),{},army.index,{})
        self.assertEqual(sce.read(slot,444,3),(1,0,4))
        self.assertEqual(sce.read(slot,20,3),(40,16,16))
        self.assertEqual(len(review_data(army.m,army)['tracks']),5)
        army.tracks.pop()
        with self.assertRaises(ValueError):
            review_data(army.m,army)

    def test_frontier(self):
        a = [bytearray(48) for _ in range(20)]
        for i, cell in enumerate(a):
            cell[39] = i//10
            cell[43] = 1
            cell[30] = 7
        m = SimpleNamespace(a=a, land=set(range(20)), nb=[[(i+10)%20] for i in range(20)],
                            loc={'N':0,'S':9})
        a[2][37] = 75
        groups = [dict(Name='g',Mission='cover',Units='1 2',Anchor='N',Side='1',Turn='1')]
        self.assertEqual(rules.allocate(m,groups,int)[1,'g'],[2,7])
        self.assertEqual((a[2][37],a[7][37],a[7][30],a[6][37]), (75,50,7,0))
        with self.assertRaises(ValueError):
            rules.allocate(m,[dict(groups[0],Turn='2')],int)
        with self.assertRaises(ValueError):
            rules.spread([1,2],3)

    def test_equipment_lift(self):
        from unittest.mock import patch
        import struct
        data=bytearray(312)
        with patch.object(sce,'EQ',56):
            self.assertEqual(rules.transport_kg(data,0,'landing'),1000)
            with self.assertRaises(ValueError):
                rules.transport_kg(data,0,'drop')
            data[156]=2
            data[161]=1
            struct.pack_into('<i',data,200,6700)
            self.assertEqual(rules.transport_kg(data,1,'drop'),6700)

    def test_transfer_guards(self):
        m = SimpleNamespace(a=[bytearray(48) for _ in range(6)], nb=coast.neighbors(1,6),
                            air={0},ports={0,4},land={0,4,5},loc={'A':0},
                            access=SimpleNamespace(deep={1,2,3}))
        row = dict(Side='1',Name='test',Mission='landing',Anchor='A',Units='HQ 1')
        rules.validate_transfer(m,row,[0,4,5],1)
        for route, amount in [([0,4,5],0),([0,5,4],1),([4,0,5],1),([0,4],1)]:
            with self.assertRaises(ValueError):
                rules.validate_transfer(m,row,route,amount)
        m.access.deep.remove(2)
        with self.assertRaises(ValueError):
            rules.validate_transfer(m,row,[0,4,5],1)
        row['Mission']='drop'
        rules.validate_transfer(m,row,[0,5,4],1)
        with self.assertRaises(ValueError):
            rules.allocate(m,[dict(row,Units='A '*10)],int)
        m.a[0][39]=1
        with self.assertRaises(ValueError):
            rules.validate_transfer(m,row,[0,5,4],1)

    def test_mode_required_before_output(self):
        with redirect_stderr(StringIO()) as message, self.assertRaises(SystemExit):
            main(['build','example'])
        self.assertIn('two-step',message.getvalue())

    def test_gated_review(self):
        with TemporaryDirectory() as work:
            def demo(name):
                folder = Path(work)/name
                folder.mkdir()
                for fn in ('preview.html','OOB.csv','Objectives.csv'):
                    (folder/fn).write_text('demo')
                return folder
            source=Path(work)/'input'
            source.write_text('a')
            review=demo('draft')
            self.assertFalse(release_allowed(review,'two-step',None,[source]))
            self.assertTrue(release_allowed(demo('final'),'two-step',review,[source]))
            self.assertTrue(release_allowed(demo('one'),'one-step',None,[source]))
            with self.assertRaises(ValueError):
                release_allowed(demo('stale'),'two-step',review,[source],fixed_end=True)
            source.write_text('b')
            with self.assertRaises(ValueError):
                release_allowed(demo('drift'),'two-step',review,[source])
            source.write_text('a')
            (review/'Objectives.csv').write_text('changed')
            with self.assertRaises(ValueError):
                release_allowed(demo('altered'),'two-step',review,[source])

    @skipUnless((ROOT/'inputs/orders.json').exists() and (ROOT/'inputs/formations.csv').exists()
                and (ROOT.parent/'Lab1224/Event Lab L.sce').exists(), 'Private inputs required')
    def test_transport_templates(self):
        from src.north_region import orders, infantry_rules, unit_kit, SHELL, INPUT, rows
        image = sce.load(SHELL)
        index = sce.equipment_index(image)
        arms = infantry_rules(INPUT)
        loads = {}
        for row in rows('formations'):
            mission = row.get('Mission')
            if mission not in ('drop','landing'):
                continue
            kg = 0
            for spec in row['Units'].split():
                _,kit,_ = unit_kit(row,spec,1989,arms,index)
                kg += sum(n * rules.transport_kg(image,i,mission) for i,n in kit.items())
            loads[row['Name']] = kg
        self.assertEqual(loads, {'76 Gd VDD':3645600,'35 DShB':393000,'7 Desant Div':3413000})
        self.assertGreaterEqual(orders()['air'][0]*1000, loads['76 Gd VDD'] + loads['35 DShB'])
        self.assertGreaterEqual(orders()['sea'][0]*1000, loads['7 Desant Div'])

    @staticmethod
    def archive():
        from src.north_map import DX, H, W, front, line
        from shapely.geometry import Point
        from src.north_region import rows, orders
        gam, = (ROOT/'v03').glob('*.gam')
        old=ET.parse(gam).find('MAP')
        a=[bytearray(sce.cell(c)) for c in old.findall('CELL')]
        loc={p.get('name')[2:]:sum(int(n)*k for n,k in zip(p.get('loc').split(','),(H,1)))
             for p in old.findall('PLACE')}
        m=SimpleNamespace(a=a,loc=loc,nb=coast.neighbors(W,H),
                          air={i for i,v in enumerate(a) if v[38]&2},
                          ports={i for i,v in enumerate(a) if v[38]&1},
                          land={i for i,v in enumerate(a) if not (v[10] or v[11])},
                          access=SimpleNamespace(deep={i for i,v in enumerate(a) if v[11]}))
        boundary=line(front)
        def measure(i):
            x,y=divmod(i,H)
            return boundary.project(Point(393000+x*DX,6148000-5000*y+2500*(x%2)))
        return m,rows('formations'),orders(),measure

    @skipUnless((ROOT/'inputs/orders.json').exists() and
                                      (ROOT/'v03/OOB.csv').exists(), 'Private inputs required')
    def test_archived_map_only(self):
        m, roster, config, measure = self.archive()
        slots=rules.allocate(m,roster,measure)
        for side in (1,2):
            frontier=rules.frontier(m,side,measure)
            positions=[i for row in roster if int(row['Side'])==side and row.get('Mission')=='border'
                       for i in slots[side,row['Name']]]
            self.assertEqual(sorted(positions),sorted(rules.spread(frontier,8)))
            self.assertTrue(all(m.a[i][37]>=50 for i in positions))
        for name, routes in config['routes'].items():
            row, = [r for r in roster if r['Name']==name]
            side=int(row['Side'])
            kind='air' if row['Mission']=='drop' else 'sea'
            self.assertEqual(len({tuple(route) for route in routes}),5)
            for route in routes:
                coords=[m.loc[place] for place in route]
                self.assertEqual(set(slots[side,name]),{coords[0]})
                rules.validate_transfer(m,row,coords,config[kind][side-1])
