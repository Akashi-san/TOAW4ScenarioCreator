import unittest
from xml.etree import ElementTree as ET
from src import sce, scenario_rules as policy


class DesignChecks(unittest.TestCase):
    def test_bridge_icons(self):
        for role in ('Engineer','Ferry Engineer'):
            policy.check_engineer_icons('Headquarters',role,hq_engineers=True,major_ferry=role=='Ferry Engineer')
        policy.check_engineer_icons('Ferry Engineer',None,major_ferry=True)
        for primary, secondary in [('Engineer','Ferry Engineer'),('Headquarters','Engineer')]:
            with self.assertRaises(ValueError):
                policy.check_engineer_icons(primary,secondary,major_ferry=True)

    def test_variant_isolation(self):
        from unittest.mock import patch
        from src.sce_guns import gun_variants, weapon_row
        db=ET.Element('UNITS_DATABASE')
        buf=bytearray(156*5000)
        for i in range(5000):
            ET.SubElement(db,'ITEM_'+str(i))
        def add(i,label,rng):
            for k in ('NAME COUNTRY EQUIP1 EQUIP2 AT AP AA DF ARTY_RNG EARLY_RNG SAM_RNG NUKE VOL '
                      'WEIGHT SHELL_W ARMOR FLAG0 FLAG1 FLAG2 FLAG3 FLAG4 FLAG5 FLAG6 FLAG7').split():
                ET.SubElement(db[i],k).text=dict(NAME=label,COUNTRY='test',ARTY_RNG=rng,FLAG1='32').get(k,'0')
        add(1,'Test gun','4')
        add(4999,'Variant','5')
        buf[156:220]=weapon_row(db[1])
        sce.name(buf,220,36,'Test gun')
        pos=4999*156+64
        sce.name(buf,pos,36,'Spare Equipment')
        sce.name(buf,pos+36,28,'Do not use')
        old=bytes(buf)
        with patch.object(sce,'EQ',64),patch.object(sce,'SIZE',len(buf)):
            gun_variants(buf,db,{4999:(1,1)})
            self.assertEqual(old[:pos-64],buf[:pos-64])
            self.assertEqual(old[pos+84:],buf[pos+84:])
            self.assertEqual(sce.text(buf,pos,36),'Variant')
            self.assertEqual(sce.read(buf,pos-32),(5,))
            with self.assertRaises(ValueError):
                gun_variants(buf,db,{4999:(1,1)})

    def test_news_length(self):
        dest=bytearray(78)
        sce.name(dest,0,78,'N'*77)
        self.assertEqual(dest[-1],0)
        with self.assertRaises(ValueError):
            sce.name(dest,0,78,'N'*78)

    def test_supply_preview(self):
        doc=ET.fromstring('<GAME><MAP/><SUPPLIES/></GAME>')
        points={}
        for s in (1,2):
            cell=bytearray(48)
            cell[39]=s-1
            ET.SubElement(doc[0],'CELL',loc=f'{s},0',b='/'.join(map(str,cell)))
            f=ET.SubElement(doc[1],'FORCE',ID=str(s))
            ET.SubElement(f,'NODE',ID='1',x=str(s),y='0',supply='100')
            points[s,s,0]=100
        policy.check_supply_map(doc,points)
        for changes in [dict(supply='0'),dict(supply='90'),dict(x='2')]:
            doc[1][0][0].attrib.update(x='1',supply='100')
            doc[1][0][0].attrib.update(changes)
            with self.assertRaises(ValueError):
                policy.check_supply_map(doc,points)
