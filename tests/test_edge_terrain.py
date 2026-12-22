"""Run via atlas.py edge-tests. Frozen examples are read only."""
import unittest
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import numpy as np
import shapely as sh
from src.coast import neighbors
from src.edge_terrain import (HYDRO,ROAD,RAIL,GROUPS,mask,validate,trace_sides,
                              write_terminals,choose_side,escarpments,VECTORS)

ROOT=Path(__file__).resolve().parents[1]

def cells(path):
    m=ET.parse(path).getroot().find('MAP')
    return {tuple(map(int,c.get('loc').split(','))):list(map(int,c.get('b')[1:].split('/'))) for c in m.findall('CELL')}

class EndRules(unittest.TestCase):
    def test_haiti_example(self):
        path=ROOT/'out/Hispaniola-1962-v01/Hispaniola 1962 5km v01.mml'
        if not path.exists():self.skipTest('Local 1962 example absent')
        f=cells(path)
        z=ROOT/'out/HispaniolaInputs/HT.zip'
        with ZipFile(z) as stream:
            record=next(l for l in stream.read('HT.txt').decode().splitlines() if l.startswith('3724218\t')).split('\t')
        lat,lon=map(float,record[4:6])
        self.assertTrue(f[58,44][10] and f[58,45][11])
        self.assertEqual(f[59,45][22],2)
        def distance(x,y):return np.hypot(.95*(lon-x),lat-y)
        options={5:-100*distance(-72.363789,18.626582),4:-100*distance(-72.363539,18.581412)}
        d=choose_side(2,options)
        self.assertEqual(d,5)
        i=59*77+45
        a=[f[divmod(k,77)] for k in range(len(f))]
        nb=neighbors(163,77)
        terms=write_terminals(a,nb,{(HYDRO,i,d):{'Riviere Grise':1}}, {})
        self.assertEqual(a[i][22],34)
        validate(a,nb,terms)
        print('Riviere Grise',lat,lon,'(59,45) mask 2 -> 34, NW (58,44)')

    def test_germany_crop(self):
        f=cells(ROOT/'releases/Germany-1985/Germany 1985 15km.gam')
        W,H=19,15
        a=[f[x+2,y+2] for x in range(W) for y in range(H)]
        nb=neighbors(W,H)
        inherited={}
        for i,v in enumerate(a):
            for group in GROUPS:
                exits={d for d,j in enumerate(nb[i]) if j<0 and mask(v,group)>>d&1}
                if exits:inherited[i,group]=exits
        terms=write_terminals(a,nb,{},inherited)
        validate(a,nb,terms)
        for group in GROUPS:
            n=sum(k==group for i,k in terms)
            self.assertGreater(n,0)
            print('Germany crop group',group[0],'exits',n)

    def test_dry_and_water(self):
        for k in HYDRO:
            for wet in (10,11):
                nb=neighbors(3,3)
                a=[[0]*48 for i in nb]
                a[4][k]=2
                a[nb[4][1]][22]=16
                a[nb[4][4]][wet]=63
                self.assertFalse(write_terminals(a,nb,{},{}))
                t=write_terminals(a,nb,{(HYDRO,4,4):{'line':1}}, {})
                self.assertEqual(a[4][k],18)
                validate(a,nb,t)
                a[4][k]|=8
                with self.assertRaises(AssertionError):validate(a,nb,t)

    def test_frame_no_fan(self):
        nb=neighbors(3,3)
        p=np.array([(x*np.sqrt(3)/2,x%2*.5-y) for x in range(3) for y in range(3)])
        for group in GROUPS:
            for scale in (2.5,5,15):
                a=[[0]*48 for _ in nb]
                i=3
                a[i][group[0]]=8
                a[i+1][group[-1]]=1
                line=sh.LineString(scale*np.array([p[i+1],p[i],p[i]+VECTORS[1]]))
                votes=trace_sides(p*scale,scale,nb,[(group,'line',line)])
                t=write_terminals(a,nb,votes,{})
                self.assertEqual(a[i][group[0]],10)
                validate(a,nb,t)

    def test_directional_cliff(self):
        for drop,slot in ((120,0),(220,19),(410,20)):
            a=[[0]*48 for i in range(2)]
            a[0][6]=64
            nb=neighbors(1,2)
            p=np.array([[0,1.25],[0,-1.25]])
            cuts=escarpments(a,nb,p,2.5,lambda p:drop*(p[:,1]<0))
            if slot:
                self.assertEqual(a[1][slot],1)
                self.assertFalse(a[0][slot])
            else:self.assertFalse(cuts)
            validate(a,nb,{})
