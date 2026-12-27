"""Isolated establishments and checks on authorized strength. No scenario build."""
import json
import unittest
from collections import Counter

from src import cold_war_oob as cw, infantry
from src.north_region import unit_kit, replacement_plan
from pathlib import Path

RULES = infantry.load_rules(Path(infantry.__file__).with_name('north_infantry.csv'))


def totals(country, kind, variant=None, **opts):
    result = Counter()
    profile = dict(type=variant, **opts) if variant else None
    for part in cw.components(country, kind, 1989, profile):
        for item, q in part.kit.items():
            result[item] += part.count*q
    return result


class NationalTables(unittest.TestCase):
    def test_bmp_and_tank_organic_elements(self):
        for kind, n in [('MR',3),('TR',1)]:
            a = totals('SU', kind)
            self.assertEqual([a[k] for k in (cw.LINE, cw.AGS, cw.SAM, cw.M120, cw.BMP2)],
                             [27*n,6*n,9*n,8*n,42*n])
            self.assertEqual([a[k] for k in (cw.BRM,cw.BMP1,cw.BRDM,cw.ZSU,'SA-13 SPSAM',cw.SP)],
                             [1,3,4,4,4,18])
            self.assertEqual(a[cw.AT5], 9 if kind=='MR' else 0)
            self.assertNotIn(cw.AT4, a)
            self.assertNotIn('AT-5 Spandrel ATGM', a)

    def test_btr_has_extra_antitank_platoons(self):
        a = totals('SU','MR','BTR')
        self.assertEqual([a[k] for k in (cw.AT4,cw.SPG,cw.AGS,cw.GUN,'BTR-80 APC')], [12,6,18,18,141])
        self.assertNotIn(cw.SP, a)

    def test_inventory_replaces_norm_and_preserves_detail(self):
        profile = dict(type='BMP', inventory=[42,99,7,3])
        parts = cw.components('SU','MR',1989,profile)
        labels = sorted({k for p in parts for k in p.kit if isinstance(k,str)})
        index = {k:[i] for i,k in enumerate(labels,301)}
        index.update({'Reconnaissance Assault Team':[32],'Assault AT+ Squad':[30]})
        row = dict(Country='SU', Role='front', Name='Example', Profiles=json.dumps({'2:MR':profile}))
        rows = []
        _, kit, choices = unit_kit(row,'2:MR',1989,RULES,index,breakdown=rows)
        self.assertEqual([kit[index[k][0]] for k in (cw.BMP1,cw.BMP2,cw.BRM,cw.M120)], [42,99,7,18])
        self.assertEqual((kit[30],kit[32],len(choices),len(kit)), (81,3,2,18))
        sums = Counter()
        for name,n,i,each,full,basis in rows:
            self.assertTrue(name and basis)
            self.assertEqual(n*each,full)
            sums[i] += full
        self.assertEqual(sums,kit)
        pools = replacement_plan([(1,i,q) for i,q in kit.items()]*2,23)
        self.assertEqual(pools[1,index[cw.BMP2][0]][0],9)
        self.assertNotIn((2,32),pools)

    def test_polish_variants(self):
        bwp = totals('PL','MR','BWP')
        skot = totals('PL','MR','SKOT')
        light = totals('PL','MR','SKOT-light')
        self.assertEqual([bwp[k] for k in (cw.BMP1,cw.SP,cw.ZSU,cw.SA7,cw.AT4)], [93,12,4,12,0])
        self.assertEqual([skot[k] for k in (cw.SKOT,cw.GUN,cw.ZU,cw.AT4,cw.SPG)], [102,18,6,18,9])
        self.assertEqual([light[k] for k in (cw.M82,cw.M120,'85mm AT Gun')], [9,9,6])
        for a in (skot,bwp,light):
            self.assertEqual((a['T-55'],a[cw.BRDM],a[cw.AGS]),(40,6,0))
        self.assertEqual(totals('PL','TR','T55')['T-55'],81)
        self.assertEqual(totals('PL','TR','T55-bn')['T-55'],94)
        self.assertEqual(totals('PL','TR','T72')['T-72'],94)
        self.assertNotIn(cw.LINE,totals('PL','TR','T55-DZ'))

    def test_air_and_sea(self):
        self.assertEqual(totals('SU','Para')[cw.AGS],18)
        self.assertEqual(totals('SU','Asslt')[cw.AGS],6)
        self.assertEqual(totals('PL','Marine')[cw.TOPAS],40)

    def test_incompatible_profiles_and_overflow(self):
        self.assertFalse(cw.components('SU','MR',1960))
        self.assertFalse(cw.components('DDR','Border',1989))
        for bad in [dict(type='BMP', inventory=[1,1,1,0]),dict(type='BWP'),dict(type='BMP',extra=1)]:
            with self.assertRaises(ValueError):
                cw.components('SU','MR',1989,bad)
        index = {str(i):[i] for i in range(1,26)}
        with self.assertRaisesRegex(ValueError, '24'):
            cw.aggregate([cw.Component('test',1,dict.fromkeys(index,1),'test')],index)
        with self.assertRaisesRegex(ValueError, 'alias'):
            cw.aggregate([cw.Component('test',1,{'a':1,'b':1},'test')],{'a':[3],'b':[3]})
