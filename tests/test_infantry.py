"""Pure selection, isolated logistics slots and read-only archive checks. No builds."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from src import infantry as inf, sce, cold_war_oob as oob
from src.north import ROOT
from src.north_region import infantry_rules, templates, unit_kit, replacement_plan, write_pools
from src.north_infantry import audit, check_pools

RULES = inf.load_rules(Path(inf.__file__).with_name('north_infantry.csv'))
INDEX = {'Assault AT+ Squad': [30], 'Assault AT Squad': [29],
         'Reconnaissance Assault Team': [32]}


def catalog(country, kind):
    labels = {label for part in oob.components(country, kind, 1989)
              for label in part.kit if isinstance(label, str)}
    return {**INDEX, **{key: [n] for n, key in enumerate(sorted(labels), 100)}}


class Selection(unittest.TestCase):
    def test_stock_families_and_grades(self):
        for primary, lmg, family in [
                ('old_rifle', False, 'Light Rifle'), ('bolt', False, 'Rifle'),
                ('semi', True, 'Heavy Rifle'), ('smg', False, 'SMG'),
                ('assault', True, 'Assault'), ('automatic', False, 'Assault')]:
            for disposable, launcher, grade in [
                    (0,0,''), (1,0,' AT-'), (2,0,' AT'), (0,1,' AT'),
                    (1,1,' AT+'), (0,2,' AT+'), (4,1,' AT+')]:
                with self.subTest(primary=primary, disposable=disposable, launcher=launcher):
                    if family == 'Assault' and grade == ' AT-':
                        grade = ''
                    weapons = inf.Weapons(primary, lmg, disposable, launcher)
                    self.assertEqual(weapons.squad(), family + grade + ' Squad')

    def test_unknown_is_not_zero(self):
        self.assertEqual(inf.Weapons('automatic').squad('AT+'), 'Assault AT+ Squad')
        self.assertEqual(inf.Weapons('automatic', None, 0, 0).squad('AT+'), 'Assault Squad')
        with self.assertRaises(ValueError):
            inf.Weapons('bolt').squad('AT')
        with self.assertRaises(ValueError):
            inf.Weapons('assault').squad()
        for counts in [(-1,0), (1,None), (0,0.5), (False,2)]:
            with self.assertRaises(ValueError):
                inf.Weapons('automatic', None, *counts)

    def test_recon_ignores_at_and_lmg(self):
        self.assertEqual(inf.Weapons('semi', True, 2, 3).recon(), 'Reconnaissance Rifle Team')
        for primary in ('smg','assault','automatic'):
            self.assertEqual(inf.Weapons(primary).recon(), 'Reconnaissance Assault Team')

    def test_profile_precedence_and_historical_warning(self):
        base = RULES[0]
        old = replace(base, weapons=inf.Weapons('bolt', True, 1, 0),
                      basis='Documented reserve', formation='Reserve', spec='2:MR')
        service = replace(base, service='army')
        kind = replace(base, kind='MR')
        rules = [base, service, old, kind]
        with self.assertWarnsRegex(UserWarning, 'Documented reserve'):
            choice = inf.select(rules, 'SU', 1989, 'army','MR','Reserve','2:MR')
        self.assertEqual(choice.weapons.squad(), 'Heavy Rifle AT- Squad')
        self.assertIs(inf.select(rules, 'SU', 1989, 'army','MR','Reserve','3:MR'), kind)
        self.assertIs(inf.select(rules, 'SU', 1989, 'army','Rec'), service)
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            inf.select([base,base], 'SU',1989,'army','MR')
        with self.assertRaisesRegex(ValueError, 'No infantry rule'):
            inf.select(rules,'SU',1942,'army','MR')

    def test_missing_basis(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)/'infantry.csv'
            p.write_text('Country,First,Last,Service,Kind,Formation,Spec,Primary,LMG,Disposable,Launcher,Basis\n'
                         'SU,1989,1989,,,,,bolt,1,1,0,\n', encoding='utf8')
            with self.assertRaisesRegex(ValueError,'source'):
                infantry_rules(p.parent)

    def test_catalog_remap_and_fail_closed(self):
        row = dict(Country='SU', Role='south', Name='Example')
        index = {**catalog('SU','MR'), 'Assault AT+ Squad':[2300]}
        _, items, _ = unit_kit(row, '1:MR',1989,RULES,index)
        self.assertEqual(items[2300],81)
        for invalid in ([], [30,100], [0], [5000], [100]):
            with self.assertRaises(ValueError):
                unit_kit(row, '1:MR',1989,RULES,{**index,'Assault AT+ Squad':invalid})

    def test_no_baked_in_squad_ids(self):
        for c in ('SU','PL','DDR','US','FRG','DK'):
            for icon, equipment in templates(c).values():
                self.assertFalse(set(equipment).intersection(range(10,33)))

    def test_ordinary_special_border_and_recon(self):
        cases = [('SU','MR',{30:81,32:3}), ('PL','TR',{30:9,32:3}), ('DDR','Border',{29:27,34:5}),
                 ('SU','SF',{29:6,32:14}), ('SU','Para',{29:81,32:3}), ('SU','Asslt',{29:27}),
                 ('DK','Light',{29:36,34:9}), ('US','Mech',{30:36}), ('FRG','Mix',{30:18}),
                 ('PL','Rec',{32:12})]
        for country, kind, expected in cases:
            row = dict(Country=country, Role='north', Name='GK Nord')
            _, kit, decisions = unit_kit(row, kind,1989,RULES,catalog(country, kind))
            self.assertEqual({i:q for i,q in kit.items() if 10<=i<=35},expected)
            self.assertEqual(len(decisions),len(expected.keys()-{34}))
            self.assertTrue(all(len(d)==15 for d in decisions))

    @patch.object(sce, 'UNIT', 0)
    def test_single_slot_equipment_roundtrip(self):
        row = dict(Country='PL', Role='north', Name='Example')
        _, items, _ = unit_kit(row, 'SF', 1989, RULES, INDEX)
        unit = ET.fromstring('<UNIT ID="1" NAME="Test" COLOR="7" ICON="Infantry" SIZE="Company" '
                             'EXPERIENCE="untried" PROFICIENCY="65" READINESS="85" SUPPLY="90" '
                             'EMPHASIS="Limit Losses" STATUS="8" X="1" Y="1"/>')
        names = {32:'Reconnaissance Assault Team', 29:'Assault AT Squad', 39:'Support Squad'}
        for j,(item,qty) in enumerate(items.items(), 1):
            ET.SubElement(unit, 'EQUIPMENT', ID=str(j), NAME=names[item], NUMBER=str(qty-1), MAX=str(qty))
        buf = bytearray(500)
        sce.write_unit(buf, unit, 1, 0, (3,3), {}, {v:[k] for k,v in names.items()}, {})
        self.assertEqual(sce.read(buf,20,4), (32,13,14,0))
        self.assertEqual(sce.read(buf,36,4), (29,5,6,0))

    def test_explicit_counts_beat_fallback_without_counting_at_team(self):
        row = dict(Country='DK', Role='north', Name='Example')
        rule = replace(RULES[0], country='DK', weapons=inf.Weapons('automatic', None, 0, 0))
        _, items, _ = unit_kit(row,'Light',1989,[rule],{'Assault Squad':[28]})
        self.assertEqual((items[28], items[34]), (36,9))


class Pools(unittest.TestCase):
    @patch.object(sce, 'REP', 0)
    def test_one_based_xml_force_isolation_and_stale_slots(self):
        lines = [(1,29,110),(1,29,110),(2,29,9),(1,32,56),(1,34,5),(2,1338,2)]
        plan = replacement_plan(lines, 11)
        self.assertEqual(plan, {(1,29):(11,1,0,11,0), (2,29):(1,0,0,11,0),
                                (1,32):(2,0,0,11,0), (1,34):(1,0,0,11,0)})
        doc = ET.fromstring('<GAME><SUPPLIES><FORCE ID="1"/><FORCE ID="2"/></SUPPLIES>'
                            '<REPLACEMENTS/></GAME>')
        write_pools(doc.find('REPLACEMENTS'), [(1,18,10), (2,31,22)], 11)
        write_pools(doc.find('REPLACEMENTS'), iter(lines), 11)
        self.assertEqual([int(e.get('ID')) for e in doc.find('REPLACEMENTS/FORCE')], [30,33,35])
        buf = bytearray(struct.pack('<5i', 0,0,0,1999,0)*10000)
        sce.logistics(buf, doc, (1,1))
        check_pools(doc, buf, plan)
        self.assertEqual(sce.read(buf,20*29,5), plan[1,29])
        self.assertEqual(sce.read(buf,20*5029,5), plan[2,29])
        sce.put(buf,20*31,9)
        with self.assertRaisesRegex(ValueError, 'SCE pool mismatch'):
            check_pools(doc, buf, plan)
        doc.find('REPLACEMENTS/FORCE/NODE').set('ID','19')
        with self.assertRaisesRegex(ValueError, 'GAM pool mismatch'):
            check_pools(doc, buf, plan)

    @unittest.skipUnless((ROOT/'v03/Equipment.csv').is_file(), 'Local archive required')
    def test_read_only_comparison(self):
        changed, totals, old, new = audit(ROOT/'v03')
        self.assertEqual(changed, {(1,18,29):6, (1,19,30):24, (1,31,32):8,
                                   (2,18,29):18, (2,19,30):19, (2,31,32):3})
        for s, full in ((1,(483,1296,152)), (2,(648,522,36))):
            self.assertEqual(tuple(totals[s,i] for i in (29,30,32)), full)
            for item in (18,19,31):
                self.assertNotIn((s,item), new)
        for key, pool in old.items():
            if not 10 <= key[1] <= 32:
                self.assertEqual(new[key],pool)
