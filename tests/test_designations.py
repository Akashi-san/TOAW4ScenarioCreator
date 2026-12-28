"""Only read inputs. Never build or modify a scenario."""
import csv
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from src import designations as ids
from src.north import ROOT, SHELL, sce


class HistoricalNames(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file=Path(tmp.name)/'cases.csv'
        self.forms=[dict(Side='1',Country='SU',Name='Division',Units='HQ 1:MR',Role='land',HQSize='Division')]
        self.data=[['1989-09-01','SU','Division','HQ','HQ Div','师部','Division','史料',ids.REFERENCE,'sample'],
                   ['1989-09-01','SU','Division','1:MR','723 MSP','第723团','Regiment','史料',ids.REFERENCE,'sample']]

    def load(self, data):
        with self.file.open('w',newline='',encoding='utf8') as f:
            w=csv.writer(f)
            w.writerow(ids.FIELDS.split())
            w.writerows(data)
        return ids.load(self.file,self.forms,date(1989,9,1),{'SU'})

    def test_no_placeholder(self):
        item=self.data[1]
        item[7]='待考'
        item[4]='Sapper'
        self.load(self.data)
        item[4]='Sapper?'
        self.assertEqual(self.load(self.data)['SU','Division','1:MR']['Short'],'Sapper')
        item[4]='Sapp?er'
        with self.assertRaises(ValueError):
            self.load(self.data)

    def test_names_survive_reordering(self):
        records=self.load(self.data[::-1])
        self.assertEqual(records['SU','Division','1:MR']['Short'],'723 MSP')

    def test_bad_names_dates_and_evidence(self):
        for col,value in [(0,'1988-09-01'),(3,'3:TR'),(4,'HQ div'),(4,'A'*17),(4,'部队'),
                          (6,'Unknown'),(7,'待考'),(8,'file:///invalid'),(9,'')]:
            with self.subTest(value=value),self.assertRaises(ValueError):
                item=self.data[1].copy()
                item[col]=value
                self.load([self.data[0],item])
        for bad in [self.data[:1],self.data+[self.data[1]]]:
            with self.assertRaises(ValueError):
                self.load(bad)
        self.data[0][6]='Brigade'
        with self.assertRaises(ValueError):
            self.load(self.data)

    def test_air_requires_evidence_outside_country_scope(self):
        self.forms.append(dict(Country='US',Side='2',Name='Wing',Role='air',Units='1:CAP'))
        with self.assertRaisesRegex(ValueError,'Unreviewed'):
            self.load(self.data)

    @unittest.skipUnless(all((ROOT/'inputs'/f).is_file() for f in
                              ('designations.csv','orders.json','formations.csv')) and SHELL.is_file(),
                         'Private roster and equipment library required')
    def test_private_roster_only(self):
        from src.north_region import rows, templates, unit_label
        from collections import Counter
        roster=rows('formations')
        names=ids.load(ROOT/'inputs/designations.csv',roster,date(1989,9,1),{'SU','PL','DDR'})
        self.assertEqual(len(names),145)
        seen=set()
        groups=Counter()
        for form in roster:
            side=form['Side']
            groups[side]+=1
            for spec in form['Units'].split():
                ref=names.get((form['Country'],form['Name'],spec))
                name,size=unit_label(form,spec,groups[side],ref)
                self.assertLessEqual(len(name.encode('ascii')),16)
                self.assertNotIn((side,form['Name'],name.casefold()),seen)
                seen.add((side,form['Name'],name.casefold()))
                self.assertIn(size,sce.SIZES)
        self.assertEqual(len(seen),264)
        with self.assertRaisesRegex(ValueError,'Recheck'):
            ids.load(ROOT/'inputs/designations.csv',roster,date(1989,6,1),{'SU','PL','DDR'})
        self.assertEqual(names['SU','16 Gd TD','3:MR']['Short'],'723 MSP')
        self.assertEqual(names['PL','12 DZ','1:MR']['Short'],'5 pzmech')
        self.assertEqual(names['SU','76 Gd VDD','AirRec']['Size'],'Company')
        self.assertEqual(names['PL','7 Desant Div','1:Marine']['Evidence'],'架空沿用')
        index=sce.equipment_index(sce.load(SHELL))
        for country,group,spec,number,aircraft in [
                ('SU','16 VA','1:CAP','773','MiG-29 Fulcrum'),
                ('SU','16 VA','2:Su25','368','Su-25 Frogfoot'),
                ('PL','Baltic Air','3:CAP','28','MiG-23 Flogger'),
                ('PL','Baltic Air','4:Su22','40','Su-22')]:
            self.assertTrue(names[country,group,spec]['Short'].startswith(number+' '))
            self.assertIn(index[aircraft][0],templates(country)[spec.split(':')[-1]][1])
