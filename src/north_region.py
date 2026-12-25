"""Configurable formation, supply and event layer for the Hamburg test series."""
import csv, json, math
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET
from pathlib import Path
from . import sce
from .north import FIX,SHELL,table,save,add_event
from .north_map import Region,INPUT,H

def rows(name):
    with (INPUT/(name+'.csv')).open(encoding='utf8') as f:return list(csv.DictReader(f))

# Keys refer to the shell's embedded ITEM index. Counts are game design strengths.
def kit(c):
    east=c in ('PL','SU','DDR')
    tank={'PL':1216,'SU':1220,'DDR':1201,'FRG':1113,'DK':1107,'US':1332}[c]
    carrier={'PL':857,'SU':905,'DDR':899,'FRG':873,'DK':933,'US':935}[c]
    at=441 if east else 447 if c=='US' else 431
    art=306 if east else 334
    return {
      'HQ':('Headquarters',{40:1,39:72,3:6,810:48}),
      'SIG':('Headquarters',{39:34,810:26,3:2}),
      'EW':('Security',{39:15,810:12}),'Cable':('Engineer',{36:8,39:16,810:18}),
      'Radar':('Anti Aircraft',{39:12,810:12,579:4}),'NBC':('Engineer',{36:6,39:20,810:21}),
      'MP':('Military Police',{3:25,39:6,810:18}),'Truck':('Transport',{810:110,39:32,3:5}),
      'Eng':('Engineer',{36:27,38:4,820:4,39:12,810:32}),
      'Bridge':('Engineer',{36:15,38:16,39:20,810:42}),'Road':('Engineer',{36:18,37:4,39:18,810:24}),
      'Rec':('Armored Recon',{31:12,774 if east else 754 if c=='FRG' else carrier:15,tank:6,39:10,810:8}),
      'AD':('Anti Aircraft',{670 if east else 693 if c=='US' else 627 if c=='FRG' else 691:12,39:12,810:16}),
      'AT':('Antitank',{at:24,1010:12,39:18,810:28}),
      'Gun':('Artillery',{160 if east else 149:18,39:16,810:30}),
      'Arty':('Armored Artillery',{art:36 if east else 18,39:23,810:24}),
      'Heavy':('Armored Artillery',{307:24,39:27,810:28}),
      'Rocket':('Motor Rocket',{511 if east else 519 if c=='US' else 479:12,39:18,810:24}),
      'SSM':('Missile Artillery',{547:6,39:15,810:22}),
      'Scud':('Missile Artillery',{545:6,39:18,810:22}),
      'MR':('Mechanized',{tank:31,carrier:94,19:81,at:9,241:18,306:18,699:9,36:6,39:53,810:69}),
      'TR':('Tank',{tank:94,carrier:31,19:27,at:3,306:18,699:9,36:6,39:47,810:54}),
      'Para':('Parachute',{29:72,907:45,440:9,234:9,699:6,39:18,810:12}),
      'Asslt':('Airmobile Infantry',{29:27,440:4,234:6,699:3,39:8}),
      'SF':('Special Forces',{32:14,29:6,39:4}),
      'Border':('Border',{18:27,34:5,234:4,39:6,810:10}),
      'Tank':('Tank',{tank:20 if c=='DK' else 58 if c=='US' else 41,39:21,810:16}),
      'OldTk':('Tank',{1320:41,39:18,810:16}),
      'Mix':('Mechanized',{tank:13,carrier:22,19:18,at:4,39:17,810:15}),
      'Mech':('Mechanized',{carrier:44 if c=='US' else 34,19:36 if c=='US' else 27,at:6,241:6,39:17,810:17}),
      'Light':('Motor Infantry',{18:36,34:9,233:6,39:10,810:28}),
      'CAP':('Jet Fighter',{{'SU':1664,'PL':1661,'FRG':1911,'DK':1917,'US':1915}.get(c,1661):18}),
      'Strike':('Jet Bomber',{1677 if east else 1812:16}),
      'Hind':('Attack Helicopter',{1379:20}),'Lift':('Trans Helicopter',{1358:20}),
      'Cobra':('Attack Helicopter',{1386:14}),
      'FF':('Light Naval',{1341:2}),'DD':('Medium Naval',{1338:2})}

def init(*,fixed_end=False):
    doc=ET.parse(FIX).getroot()
    for tag in ['OOB','EVENTS','REPLACEMENTS','SUPPLIES']:doc.find(tag).clear()
    h=doc.find('HEADER')
    h.attrib.update(name='Hamburg 1989 v03' if fixed_end else 'Hamburg 1989',forceName1='Warsaw Pact',forceName2='NATO')
    h.find('description').text=(
      'NORTHERN PASSAGE | Fictional test, 1 September 1989. 5 km per hex, 24 daily turns. '
      'Pact: take Hamburg, the Elbe crossings and Kiel. Secure the route through Holstein. '
      'NATO: keep the canal and Hamburg open. Danish reinforcements arrive from turn 3. '
      'US forward elements enter on turn 2, main body from turn 8. '
      'Both computer opponents use five objective tracks. Occupation of key towns can change the opposing plan. '
      'Score by held objectives, first captures and losses. '+
      ('Day 24 is playable. The next dawn ends the game.' if fixed_end else 'Experimental OOB. See the accompanying notes.'))
    for key,v in [('Win','Your force has gained the initiative in the north.'),('Lose','Your opponent controls the decisive approaches.'),('Draw','Both sides retain important positions.')]:
        h.find('outcomes'+key).text=v
    doc.find('CALENDAR').attrib.update(turnLength='2',startHour='0',startDay='0',startMonth='8',startYear='1988',currentTurn='0',finalTurn='23')
    for f in doc.findall('FORCEVARIABLES/FORCE'):
        f.attrib.update(forceMoveBias='100',roadSupplyRadius='7',forceElectronicSupport='58' if f.get('ID')=='1' else '68')
    return doc

def plans_and_events(doc,m,out,*,fixed_end=False):
    plans=defaultdict(list)
    add_event(doc,'Turn','News only',TURN=0,NEWS='Northern Passage. Situation reports begin.')
    for side in (1,2):
        for label,value in [('Rail transport',7000),('Air transport',4800 if side==1 else 3200),
                            ('Sea transport',2700 if side==1 else 4500),('Theater recon',12 if side==1 else 18)]:
            add_event(doc,'Turn',f'{label} {side}',TURN=0,VALUE=value)
    planrows=[]
    for row in rows('plans'):
        s=int(row['Side'])
        n=int(row['Plan'])
        assert n==len(plans[s])+1
        routes={k:[m.loc[v.replace('_',' ')] for v in row[k].split()] for k in ('Core','Flank','Reserve')}
        assert all(j in m.land for route in routes.values() for j in route)
        plans[s].append(routes)
        if n==1:
            par=add_event(doc,'Turn',f'Force {s} track',TURN=0,VALUE=0)
            effect=par
        else:
            t=m.loc[row['Trigger']]
            assert m.a[t][39]==s-1
            x,y=m.xy(t)
            par=add_event(doc,f'{3-s} occupies','News only',X=x,Y=y,NEWS=row['Trigger']+' changes hands')
            effect=add_event(doc,'Event activated',f'Force {s} track',CONTINGENCY=par.get('ID'),VALUE=n-1,
                             NEWS=f'F{s} plan {n} - '+row['Name'])
            add_event(doc,'Event activated',f'Victory {3-s}+',CONTINGENCY=par.get('ID'),VALUE=3)
        planrows.append([*row.values(),par.get('ID'),effect.get('ID'),n-1])
    for t,title in [(2,'US forward brigade'),(3,'Jutland vanguard'),(6,'Polish mobilization echelon'),(8,'US main body'),(11,'US final brigade'),(24,'Final day')]:
        add_event(doc,'Turn','News only',TURN=t-1,NEWS=title)
    # Event evaluation precedes action. End on entry to T25, not the start of T24.
    if fixed_end:
        add_event(doc,'Turn','End normal',TURN=24,NEWS='End of the 24-day exercise')
    table(out/'Plans.csv','Force Track Plan Trigger Main Flank Reserve Parent Event Value',planrows)
    return plans

class Army:
    def __init__(self,doc,m,out,*,fixed_end=False):
        self.doc=doc
        self.m=m
        self.out=out
        self.plans=plans_and_events(doc,m,out,fixed_end=fixed_end)
        self.names={i:k for k,values in sce.equipment_index(sce.load(SHELL)).items() for i in values}
        self.forces={}
        self.serial=Counter()
        self.demand={1:Counter(),2:Counter()}
        self.occ=Counter()
        self.units=[]
        self.tracks=[]
        self.equipment=[]
        self.deployed=[]
        self.groups=Counter()
        self.manifest=[]
        for s,label,prof,flag in [(1,'Warsaw Pact',66,113),(2,'NATO',74,111)]:
            self.forces[s]=ET.SubElement(doc.find('OOB'),'FORCE',ID=str(s),NAME=label,proficiency=str(prof),supply='48' if s==1 else '53',flag=str(flag))
    def place(self,s,base,role,turn,k):
        m=self.m
        pool=(m.red if s==1 else m.land-m.red)&m.land
        if role=='sea':
            pool=m.access.deep & (m.red if s==1 else m.ids-m.red)
        if role=='air' or k in ('Para','Asslt'):
            pool=pool&m.air
        maxcount=5 if role in ('air','sea') or k in ('Para','Asslt') else 2
        pos=m.points[base]
        def score(i):
            x,y=m.points[i]-pos
            return ((x*x+y*y)/25e6+1.5*self.occ[i]+(0 if m.a[i][31] or m.a[i][32] else .3),i)
        target=min((i for i in pool if self.occ[i]<maxcount),key=score)
        self.occ[target]+=1
        assert score(target)[0]<100, (s,base,role,k,target)
        return target
    def formation(self,r):
        m=self.m
        s,c,role,fname,turn=int(r['Side']),r['Country'],r['Role'],r['Name'],int(r['Turn'])
        force=self.forces[s]
        anchor=m.loc[r['Anchor']]
        prof={'SU':71,'PL':61,'DDR':55,'FRG':73,'US':78,'DK':70}[c]
        if role=='guard' or 'HSch' in fname or 'Mob' in fname:prof-=13
        if 'SpN' in fname or 'VDD' in fname:prof+=9
        unitlist=r['Units'].split()
        a=ET.SubElement(force,'FORMATION',ID=str(len(force)+1),NAME=fname,PROFICIENCY=str(prof),
                        SUPPLY='100',SUPPORTSCOPE='Army Support',ORDERS=r['Order'],EMPHASIS='Limit Losses',ENTRYTURN='1')
        self.manifest.append([s,fname,c,turn,role,r['Order'],r['Anchor'],len(unitlist)])
        self.groups[s]+=1
        routes=[]
        for n,pr in enumerate(self.plans[s],1):
            t=ET.SubElement(a,'OBJECTIVES',TRACK=str(n))
            if role=='guard':seq=[anchor]
            elif role=='air':seq=[]
            elif role=='sea':
                sea=m.access.deep
                seq=[m.nearest(*(m.ll[pt]),sea) for pt in [m.loc['Kiel Bay'],m.loc['Lubeck Bay']]] if r['Anchor']!='Cuxhaven' else [m.nearest(7.87,54.43,sea)]
            elif role=='reserve':seq=pr['Reserve']+pr['Core'][-2:]
            elif role=='north':seq=pr['Core'] if n in (2,5) else pr['Flank']
            elif role=='south':seq=pr['Flank'] if n in (2,3,5) else pr['Core']
            else:seq=pr['Core']
            seq=list(dict.fromkeys(seq))
            for j,i in enumerate(seq,1):
                x,y=m.xy(i)
                ET.SubElement(t,'OBJECTIVE',ID=str(j),X=str(x),Y=str(y),DESCRIPTION=f'{x},{y}')
            routes.append(tuple(seq))
            self.tracks.append([s,fname,n,role,' > '.join(m.labels.get(i,'  Sea')[2:] for i in seq),' '.join('%d,%d'%m.xy(i) for i in seq)])
        if role not in ('guard','sea','air'):assert len(set(routes))==5
        for spec in unitlist:
            idx,_,k=spec.rpartition(':')
            ic,items=kit(c)[k]
            self.serial[s]+=1
            uid=self.serial[s]
            where=self.place(s,anchor,role,turn,k)
            x,y=m.xy(where)
            suffix=fname.replace(' ','').replace('Panzer','Pz').replace('PzGrenBr','PG').replace('Jyske','JY')
            code=idx+' '+k if idx else k
            if k=='HQ':
                name='HQ '+fname
            elif len(code)+1+len(suffix)<=16:
                name=code+'/'+suffix
            else:
                name=code[:10]+f'/F{self.groups[s]:02d}'
            assert len(name)<=16 and not any(row[0]==s and row[4]==name for row in self.units), name
            size='Regiment' if k in ('MR','TR','Para','Heavy','Scud','AT','Road','Bridge','Cable') else 'Battalion'
            if k=='HQ':size='Division' if any(z in fname for z in ['Div','DZ','DPanc','Gd TD','VDD','6 PzGren']) else 'Brigade'
            if fname in ('1 A Cmd','2 GTA') and k=='HQ':size='Army'
            color={'SU':20,'PL':21,'DDR':22,'FRG':10,'DK':11,'US':12}[c]
            u=ET.SubElement(a,'UNIT',ID=str(uid),NAME=name,ICON=ic,COLOR=str(color),SIZE=size,EXPERIENCE='untried',
                          CHARACTERISTICS='80000000',PROFICIENCY=str(prof),READINESS=str(90 if turn==1 else 76),
                          SUPPLY='100',EMPHASIS='Limit Losses',REPLACEMENTPRIORITY='2')
            if ic=='Headquarters':u.set('ICONID','0')
            if ic=='Antitank':u.set('ICONID','14')
            if turn==1:
                u.attrib.update(X=str(x),Y=str(y),STATUS='3' if s==2 and role not in ('air','sea') else '8')
                self.deployed.append([where,s,uid,name,ic,fname])
            else:u.attrib.update(ENTRY=str(turn),STATUS='1',GOINGTOX=str(x),GOINGTOY=str(y))
            lines=[]
            for j,(key,qty) in enumerate(items.items(),1):
                actual=max(1,round(qty*(.8 if prof<55 else .95))) if qty>=10 else qty
                eq=self.names[key]
                ET.SubElement(u,'EQUIPMENT',ID=str(j),NAME=eq,NUMBER=str(actual),MAX=str(qty),DAMAGE='0')
                self.demand[s][key]+=qty
                self.equipment.append([s,uid,j,key,eq,actual,qty])
                lines.append(f'{eq} {actual}/{qty}')
            self.units.append([s,c,fname,uid,name,ic,size,turn,x,y,prof,u.get('READINESS'),u.get('SUPPLY'),items.get(39,0),' | '.join(lines)])
    def finish(self):
        for s,places in [(1,['Rostock','Gustrow','Parchim','Perleberg','SCHWERIN']),
                         (2,['Kolding','Flensburg','KIEL','Bremerhaven','BREMEN','HAMBURG'])]:
            ET.SubElement(self.forces[s],'FORMATION_UNASSIGNED')
            sup=ET.SubElement(self.doc.find('SUPPLIES'),'FORCE',ID=str(s))
            for j,place in enumerate(places):
                i=self.m.loc[place]
                assert self.m.a[i][39]==s-1
                x,y=self.m.xy(i)
                ET.SubElement(sup,'NODE',ID=str(j+1),node=str(j),x=str(x),y=str(y),supply='0')
            rep=ET.SubElement(self.doc.find('REPLACEMENTS'),'FORCE',ID=str(s))
            for key,total in sorted(self.demand[s].items()):
                if key in (1338,1341,545,547):continue
                ET.SubElement(rep,'NODE',ID=str(key+1),available=str(max(1,total//20)),rate=str(total//200),
                              start='0',end='23',inventory='0')
        table(self.out/'OOB.csv','Force Country Formation ID Unit Icon Size Turn X Y Proficiency Readiness Supply SupportMax Equipment',self.units)
        table(self.out/'Formations.csv','Force Formation Country FirstTurn Role Order Base Units',self.manifest)
        table(self.out/'Equipment.csv','Force Unit Row ITEM Equipment Actual Full',self.equipment)
        table(self.out/'Objectives.csv','Force Formation Track Role Route XY',self.tracks)

def build(out,*,fixed_end=False):
    doc=init(fixed_end=fixed_end)
    m=Region()
    m.export(doc,out)
    a=Army(doc,m,out,fixed_end=fixed_end)
    for row in rows('formations'):a.formation(row)
    a.finish()
    from .north_view import preview
    preview(m,a,out,rows('plans'))
    extras=[Path('src')/x for x in ('north_map.py','north_view.py','north_region.py','coast.py','edge_terrain.py')]
    extras += [Path('reference/terrain/地形分析/地图编码说明.md'),*sorted(p for p in INPUT.iterdir() if p.is_file())]
    save(doc,out,extras)
