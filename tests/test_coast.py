"""Independent map audit uses offset coordinates and reads the delivered MML."""
from pathlib import Path
import csv
import unittest
from xml.etree import ElementTree as ET
from src.coast import inspect, neighbors


class AccessRules(unittest.TestCase):
    def test_shallow_break_is_not_access(self):
        nb=neighbors(1,5)
        with self.assertRaises(ValueError):
            inspect(nb,{1},{0,2},{3},{0})

    def test_distinguish_enclosed_water(self):
        nb=neighbors(1,6)
        result=inspect(nb,{1,4},{0},set(),{0})
        self.assertEqual(result.amphibious_only,{2})
        self.assertNotIn(4,result.ocean)

    def test_one_direction_is_enough(self):
        nb=neighbors(3,3)
        for j in nb[4]:
            result=inspect(nb,set(nb[4])-{j},{j},{4},{j})
            self.assertIn(4,result.normal)
            self.assertNotIn(4,result.amphibious_only)


OUT=Path(__file__).resolve().parents[1]/'out/Iceland-1960-v02'


def around(cell):
    x,y=cell
    dy=1 if x%2==0 else -1
    return {(x,y-1),(x,y+1),(x-1,y),(x+1,y),(x-1,y+dy),(x+1,y+dy)}


def reachable(pool):
    visited=set()
    stack=[(0,0)]
    while stack:
        c=stack.pop()
        if c in visited or c not in pool:
            continue
        visited.add(c)
        stack.extend(around(c)-visited)
    return visited


@unittest.skipUnless(OUT.is_dir(),'Run atlas.py iceland1960-v02 for map checks')
class Iceland(unittest.TestCase):
    def test_export(self):
        def loc(s):
            return tuple(map(int,s.split(',')))
        def table(file):
            with (OUT/file).open(encoding='utf-8-sig') as stream:
                return list(csv.reader(stream))[1:]
        m=ET.parse(OUT/'Iceland 1960 5km v02.mml').find('MAP')
        cells={loc(c.get('loc')):list(map(int,c.get('b')[1:].split('/'))) for c in m.findall('CELL')}
        labels={loc(t.get('loc')):t.get('name') for t in m.findall('PLACE')}
        ports={c for c,v in cells.items() if v[38]&1}
        deep={c for c,v in cells.items() if v[11]}
        shallows={c for c,v in cells.items() if v[10]}
        sea=reachable(deep|shallows)
        self.assertEqual(deep,reachable(deep))
        self.assertFalse(deep & shallows)
        self.assertEqual(len(ports),26)
        self.assertEqual(ports,{(int(r[1]),int(r[2])) for r in table('Ports.csv')})
        for label,x,y,count,length,path in table('Ports.csv'):
            port=int(x),int(y)
            self.assertIn(labels[port],{'#0'+label,'#1'+label})
            self.assertEqual(len(around(port)&deep),int(count))
            steps=[loc(s) for s in path.split(' → ')]
            self.assertEqual(int(length),len(steps))
            self.assertTrue(set(steps)<=deep)
            for u,v in zip([port]+steps,steps):
                self.assertIn(v,around(u))
            x,y=steps[-1]
            self.assertTrue(x in (0,138) or y in (0,84))
        coast={c for c in cells if c not in sea and around(c)&sea}
        sites={c:'普通可登陆' if around(c)&deep else '仅两栖' for c in coast}
        self.assertEqual(sites,{(int(r[0]),int(r[1])):r[3] for r in table('Landings.csv')})
        self.assertEqual(len(coast),672)
        self.assertEqual(sum(t=='普通可登陆' for t in sites.values()),189)
        self.assertEqual(sites[(69,75)],'仅两栖')
        self.assertTrue({(124,32),(125,32),(126,31)}<=deep)
        for c,v in cells.items():
            self.assertEqual(bool(v[35]),c not in deep|shallows and bool(around(c)&shallows))
            self.assertEqual(bool(v[36]),c not in deep and bool(around(c)&deep))
