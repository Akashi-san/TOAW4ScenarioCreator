"""Configurable formation, supply and event layer for the Hamburg test series."""
import csv, json, math
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET
from pathlib import Path
from . import sce, counter_colors, infantry, cold_war_oob as oob
from .north import FIX,SHELL,table,save,add_event
from .north_map import Region, INPUT, H, line, front
from shapely.geometry import Point
from . import scenario_rules as policy, designations
from datetime import date

def orders():
    path = INPUT / 'orders.json'
    return json.loads(path.read_text(encoding='utf-8-sig'))


def rows(name):
    with (INPUT/(name+'.csv')).open(encoding='utf-8-sig') as f:
        data = list(csv.DictReader(f))
    if name == 'formations':
        cfg = orders()
        overrides = cfg['override'].copy()
        for row in data:
            row.update(overrides.pop(row['Name'], {}))
        data.extend(cfg['add'])
        profiles = cfg.get('establishments', {}).copy()
        for row in data:
            assigned = profiles.pop(row['Name'], {})
            if (not isinstance(assigned, dict) or any(not isinstance(v, dict) for v in assigned.values())
                    or set(assigned) - set(row['Units'].split())):
                raise ValueError(f"Unmatched establishment in {row['Name']}")
            if assigned:
                row['Profiles'] = json.dumps(assigned, ensure_ascii=False)
        if profiles:
            raise ValueError(f'Unmatched formations: {list(profiles)}')
        if overrides or len({r['Name'] for r in data}) != len(data):
            raise ValueError('Unknown override or duplicate formation')
        for row in data:
            if row.get('Mission') in ('border', 'cover'):
                row.update(Role='guard', Order='Defend')
            elif 'Border' in (spec.split(':')[-1] for spec in row['Units'].split()):
                raise ValueError('Border troops require a border mission')
    return data

# A grade is only a fallback when individual AT carrier counts are unknown.
LINE = infantry.Group('squad', 'AT+')
LIGHT = infantry.Group('squad', 'AT')
RECON = infantry.Group('recon')


def templates(c):
    """Base icons, non-profile equipment and pre-component archive data.

    Always call unit_kit for a live roster. It applies national establishments.
    """
    east=c in ('PL','SU','DDR')
    tank={'PL':1216,'SU':1220,'DDR':1201,'FRG':1113,'DK':1107,'US':1332}[c]
    carrier={'PL':857,'SU':905,'DDR':899,'FRG':873,'DK':933,'US':935}[c]
    at=441 if east else 447 if c=='US' else 431
    art=306 if east else 334
    return {
      'HQ':('Headquarters',{39:72,3:6,810:48}),
      'SIG':('Headquarters',{39:34,810:26,3:2}),
      'EW':('Security',{39:15,810:12}),'Cable':('Engineer',{36:8,39:16,810:18}),
      'Radar':('Anti Aircraft',{39:12,810:12,579:4}),'NBC':('Engineer',{36:6,39:20,810:21}),
      'MP':('Military Police',{3:25,39:6,810:18}),'Truck':('Transport',{810:110,39:32,3:5}),
      'Eng':('Engineer',{36:27,38:4,820:4,39:12,810:32}),
      'Bridge':('Engineer',{36:15,38:16,39:20,810:42}),'Road':('Engineer',{36:18,37:4,39:18,810:24}),
      'Rec':('Armored Recon',{RECON:12,774 if east else 754 if c=='FRG' else carrier:15,tank:6,39:10,810:8}),
      'AD':('Anti Aircraft',{670 if east else 693 if c=='US' else 627 if c=='FRG' else 691:12,39:12,810:16}),
      'AT':('Antitank',{at:24,1010:12,39:18,810:28}),
      'Gun':('Artillery',{160 if east else 149:18,39:16,810:30}),
      'Arty':('Armored Artillery',{art:36 if east else 18,39:23,810:24}),
      'Heavy':('Armored Artillery',{307:24,39:27,810:28}),
      'Rocket':('Motor Rocket',{511 if east else 519 if c=='US' else 479:12,39:18,810:24}),
      'SSM':('Missile Artillery',{547:6,39:15,810:22}),
      'Scud':('Missile Artillery',{545:6,39:18,810:22}),
      'MR':('Mechanized',{tank:31,carrier:94,LINE:81,at:9,241:18,306:18,699:9,36:6,39:53,810:69}),
      'TR':('Tank',{tank:94,carrier:31,LINE:27,at:3,306:18,699:9,36:6,39:47,810:54}),
      'AirRec':('Airborne Recon',{RECON:12,907:15,39:10,810:8}),
      'AirEng':('Airborne Engineer',{36:27,38:4,39:12,810:32}),
      'AirAD':('Anti Aircraft',{700:12,39:12,810:16}),
      'AirGun':('Airborne Artillery',{160:18,39:16,810:30}),
      'HeloGun':('Airmobile Arty',{160:18,39:16,810:30}),
      'Marine':('Marine Infantry',{LINE:81,440:9,234:9,699:6,39:18,810:12}),
      'Para':('Parachute',{LIGHT:72,907:45,440:9,234:9,699:6,39:18,810:12}),
      'Asslt':('Airmobile Infantry',{LIGHT:27,440:4,234:6,699:3,39:8}),
      'SF':('Special Forces',{RECON:14,LIGHT:6,39:4}),
      'KdABn':('Garrison',{infantry.Group('squad','none'):27,34:3,39:5}),
      'KdACoy':('Garrison',{infantry.Group('squad','none'):9,34:1,39:2}),
      'Border':('Border',{LIGHT:27,34:5,234:4,39:6,810:10}),
      'Tank':('Tank',{tank:20 if c=='DK' else 58 if c=='US' else 41,39:21,810:16}),
      'OldTk':('Tank',{1320:41,39:18,810:16}),
      'Mix':('Mechanized',{tank:13,carrier:22,LINE:18,at:4,39:17,810:15}),
      'Mech':('Mechanized',{carrier:44 if c=='US' else 34,LINE:36 if c=='US' else 27,at:6,241:6,39:17,810:17}),
      'Light':('Motor Infantry',{LIGHT:36,34:9,233:6,39:10,810:28}),
      'CAP':('Jet Fighter',{{'SU':1664,'PL':1661,'FRG':1911,'DK':1917,'US':1915}.get(c,1661):18}),
      'Su22':('Jet Bomber',{1676:16}),
      'Su25':('Jet Bomber',{1678:16}),
      'Strike':('Jet Bomber',{1677 if east else 1812:16}),
      'Hind':('Attack Helicopter',{1379:20}),'Lift':('Trans Helicopter',{1358:20}),
      'Cobra':('Attack Helicopter',{1386:14}),
      'FF':('Light Naval',{1341:2}),'DD':('Medium Naval',{1338:2})}

def narrative():
    story = json.loads((INPUT/'narrative.json').read_text(encoding='utf-8-sig'))
    for text in (*story['news'].values(), *story['capture'].values()):
        if not text.isascii() or not 1 <= len(text) <= 77:
            raise ValueError(f'Invalid event text: {text}')
    return story


def init(*,fixed_end=False):
    doc=ET.parse(FIX).getroot()
    for tag in ['OOB','EVENTS','REPLACEMENTS','SUPPLIES']:doc.find(tag).clear()
    h=doc.find('HEADER')
    h.attrib.update(name='Hamburg 1989 Fixed' if fixed_end else 'Hamburg 1989',forceName1='Warsaw Pact',forceName2='NATO')
    story=narrative()
    h.find('description').text=story['description']+'\n\n'+story['fixed' if fixed_end else 'native']
    for key in ('outcomesWin','outcomesLose','outcomesDraw'):
        h.find(key).text=story[key]
    doc.find('CALENDAR').attrib.update(turnLength='2',startHour='0',startDay='0',startMonth='8',startYear='1988',currentTurn='0',finalTurn='23')
    for f in doc.findall('FORCEVARIABLES/FORCE'):
        f.attrib.update(forceMoveBias='100',roadSupplyRadius='7',forceElectronicSupport='58' if f.get('ID')=='1' else '68')
    return doc

def plan_routes(m):
    plans = defaultdict(list)
    for row in rows('plans'):
        s = int(row['Side'])
        if s not in (1,2) or int(row['Plan']) != len(plans[s])+1:
            raise ValueError('Unexpected plan number')
        routes = {k:[m.loc[v.replace('_',' ')] for v in row[k].split()] for k in ('Core','Flank','Reserve')}
        if not all(route and set(route) <= m.land for route in routes.values()):
            raise ValueError('Invalid land route')
        plans[s].append(routes)
    if any(len(plans[s]) != 5 for s in (1,2)):
        raise ValueError('Five plans required per side')
    return plans


def plans_and_events(doc,m,out,*,fixed_end=False):
    cfg=orders()
    story=narrative()
    news=story['news'].copy()
    captures=story['capture'].copy()
    add_event(doc,'Turn','News only',TURN=0,NEWS=news.pop('1'))
    for side in (1,2):
        for label,value in [('Rail transport',7000),('Air transport',cfg['air'][side-1]),
                            ('Sea transport',cfg['sea'][side-1]),('Theater recon',12 if side==1 else 18)]:
            if not isinstance(value, int) or value <= 0:raise ValueError('Invalid transport or recon value')
            add_event(doc,'Turn',f'{label} {side}',TURN=0,VALUE=value)
    planrows=[]
    for row in rows('plans'):
        s=int(row['Side'])
        n=int(row['Plan'])
        if n==1:
            par=add_event(doc,'Turn',f'Force {s} track',TURN=0,VALUE=0)
            effect=par
        else:
            t=m.loc[row['Trigger']]
            assert m.a[t][39]==s-1
            x,y=m.xy(t)
            par=add_event(doc,f'{3-s} occupies','News only',X=x,Y=y,NEWS=captures.pop(row['Trigger']))
            effect=add_event(doc,'Event activated',f'Force {s} track',CONTINGENCY=par.get('ID'),VALUE=n-1)
            add_event(doc,'Event activated',f'Victory {3-s}+',CONTINGENCY=par.get('ID'),VALUE=3)
        planrows.append([*row.values(),par.get('ID'),effect.get('ID'),n-1])
    for day, message in sorted(news.items(),key=lambda pair:int(pair[0])):
        if not 2 <= int(day) <= 24:
            raise ValueError('News outside the campaign calendar')
        add_event(doc,'Turn','News only',TURN=int(day)-1,NEWS=message)
    for town,message in captures.items():
        i=m.loc[town]
        x,y=m.xy(i)
        add_event(doc,f'{2-m.a[i][39]} occupies','News only',X=x,Y=y,NEWS=message)
    # Event evaluation precedes action. End on entry to T25, not the start of T24.
    if fixed_end:
        add_event(doc,'Turn','End normal',TURN=24,NEWS='Cease-fire in effect. Both commands are to report their final positions.')
    table(out/'Plans.csv','Force Track Plan Trigger Main Flank Reserve Parent Event Value',planrows)

def counter_service(row, kind):
    # Service is organizational. Aircraft, uniform and map role are not equivalent.
    explicit = (row.get('Service') or '').strip()
    if explicit:
        return explicit
    country = row['Country']
    if row['Name'] == 'Marineflieger' and country == 'FRG':
        return 'navy'
    if kind in ('Hind', 'Lift', 'Cobra'):
        return 'army'
    if country == 'DDR' and kind in ('Border', 'HQ') and row['Name'].startswith('GK '):
        return 'border'
    if country == 'US' and kind == 'SF':
        return 'special'
    return {'air': 'air', 'sea': 'navy'}.get(row['Role'], 'army')


def infantry_rules(inputs):
    local = inputs / 'infantry.csv'
    return infantry.load_rules(local if local.is_file() else Path(__file__).with_name('north_infantry.csv'))


def unit_kit(row, spec, year, rules, index, *, breakdown=None, legacy=False):
    kind = spec.rsplit(':', 1)[-1]
    icon, template = templates(row['Country'])[kind]
    profile = json.loads(row.get('Profiles') or '{}').get(spec)
    parts = () if legacy else oob.components(row['Country'], kind, year, profile)
    if parts:
        template, detail = oob.aggregate(parts, index)
        if profile and profile['type'] in ('M30', 'Grad'):
            icon = 'Artillery' if profile['type'] == 'M30' else 'Motor Rocket'
    if kind == 'HQ':
        item, amount = policy.headquarters(row.get('HQSize'), index)
        return icon, {item: amount, **template}, []
    groups = [g for g in template if isinstance(g, infantry.Group)]
    if not groups:
        if parts and breakdown is not None:
            breakdown.extend(detail)
        return icon, template, []
    service = counter_service(row, kind)
    rule = infantry.select(rules, row['Country'], year, service, kind, row['Name'], spec)
    items = infantry.resolve(template, rule, index)
    arms = rule.weapons
    if parts and breakdown is not None:
        for name, count, slot, each, total, basis in detail:
            item = infantry.item_id(index, slot.name(arms)) if isinstance(slot, infantry.Group) else slot
            breakdown.append((name, count, item, each, total, basis))
    decisions = []
    for group in groups:
        name = group.name(arms)
        at = ''
        if group.role == 'squad':
            at = (f'template {group.fallback}' if arms.half_points is None
                  else f'{arms.half_points / 2:g} points')
        decisions.append([year, row['Country'], service, row['Name'], spec, group.role,
                          arms.primary, arms.lmg, arms.disposable, arms.launcher, at,
                          infantry.item_id(index, name), name, template[group], rule.basis])
    return icon, items, decisions


# Preserve this region's supply assumptions. Aggregate before rounding, never per unit.
def replacement_plan(lines, last_turn):
    return {(side, item): (max(1, total//20), total//200, 0, last_turn, 0)
            for (side, item), total in infantry.demand(lines).items()
            if item not in (1338, 1341, 545, 547)}


def write_pools(root, lines, last_turn):
    plan = replacement_plan(lines, last_turn)
    # This generator owns both forces' automatic pools. Imported GAMs bypass this.
    if root.tag != 'REPLACEMENTS':
        raise ValueError('Expected REPLACEMENTS section')
    root[:] = []
    for side in (1, 2):
        rep = ET.SubElement(root, 'FORCE', ID=str(side))
        for (s, item), values in sorted(plan.items()):
            if s == side:
                ET.SubElement(rep, 'NODE', ID=str(item+1), **dict(zip(
                    ('available', 'rate', 'start', 'end', 'inventory'), map(str, values), strict=True)))


def unit_label(row, spec, group_number, identity):
    if identity:
        return identity['Short'], identity['Size']
    fname = row['Name']
    idx, _, kind = spec.rpartition(':')
    if kind == 'HQ':
        return 'HQ '+fname, row['HQSize']
    code = idx+' '+kind if idx else kind
    name = code
    regiments = ('MR','TR','Para','Marine','Heavy','Scud','AT','Road','Bridge','Cable')
    return name, 'Regiment' if kind in regiments else 'Battalion'


class Army:
    def __init__(self,doc,m,out):
        self.doc=doc
        self.m=m
        self.out=out
        self.roster = rows('formations')
        self.config = orders()
        boundary = line(front)
        self.fixed = policy.allocate(m, self.roster, lambda i: boundary.project(Point(m.points[i])))
        self.reserved = Counter(i for slots in self.fixed.values() for i in slots)
        self.plans=plan_routes(m)
        self.shell = sce.load(SHELL)
        self.index = sce.equipment_index(self.shell)
        self.lift = []
        self.demand = Counter()
        self.names = {i:k for k,values in self.index.items() for i in values}
        self.year = int(doc.find('CALENDAR').get('startYear')) + 1
        calendar = doc.find('CALENDAR')
        when = date(self.year, int(calendar.get('startMonth'))+1, int(calendar.get('startDay'))+1)
        self.identities = designations.load(INPUT/'designations.csv', self.roster, when, {'SU','PL','DDR'})
        self.identity_rows = []
        self.arms = infantry_rules(INPUT)
        self.decisions = []
        self.components = []
        self.forces={}
        self.serial=Counter()
        self.occ=Counter()
        self.units=[]
        self.rules = counter_colors.load_rules()
        self.colors = {}
        self.tracks=[]
        self.equipment=[]
        self.deployed=[]
        self.groups=Counter()
        self.manifest=[]
        for s,label,prof in [(1,'Warsaw Pact',66),(2,'NATO',74)]:
            flag = policy.FLAGS[label]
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
        target=min((i for i in pool if self.occ[i]<maxcount and self.occ[i]+self.reserved[i]<9 and (role=='air' or not self.reserved[i])),key=score)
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
        mission = r.get('Mission')
        positions = self.fixed.get((s, fname))
        transport = {'drop':'air', 'landing':'sea'}.get(mission)
        if transport:
            kinds = {spec.split(':')[-1] for spec in unitlist}
            required = {'Para','Asslt'} if mission == 'drop' else {'Marine'}
            if not kinds & required:
                raise ValueError(f'Missing assault element: {fname}')
        if transport and len(self.config['routes'][fname]) != 5:
            raise ValueError(f'Expected five transfer routes: {fname}')
        routes=[]
        for n,pr in enumerate(self.plans[s],1):
            t=ET.SubElement(a,'OBJECTIVES',TRACK=str(n))
            if transport:
                seq = [m.loc[name] for name in self.config['routes'][fname][n-1]]
                policy.validate_transfer(m, r, seq, self.config[transport][s-1])
            elif mission in ('border', 'cover'):
                seq = sorted(positions, key=lambda i: (m.xy(i)[1], m.xy(i)[0]))
            elif mission=='garrison':
                if (r['Order']!='Garrison' or role!='guard' or turn<2 or
                        anchor not in m.land or m.a[anchor][39]!=s-1):
                    raise ValueError(f'Invalid town garrison: {fname}')
                seq=[anchor]
            elif role=='guard':seq=[anchor]
            elif role=='air':seq=[]
            elif role=='sea':
                sea=m.access.deep
                seq=[m.nearest(*(m.ll[pt]),sea) for pt in [m.loc['Kiel Bay'],m.loc['Lubeck Bay']]] if r['Anchor']!='Cuxhaven' else [m.nearest(7.87,54.43,sea)]
            elif role=='reserve':seq=pr['Reserve']+pr['Core'][-2:]
            elif role=='north':seq=pr['Core'] if n in (2,5) else pr['Flank']
            elif role=='south':seq=pr['Flank'] if n in (2,3,5) else pr['Core']
            else:seq=pr['Core']
            if not transport:seq=list(dict.fromkeys(seq))
            for j,i in enumerate(seq,1):
                x,y=m.xy(i)
                ET.SubElement(t,'OBJECTIVE',ID=str(j),X=str(x),Y=str(y),DESCRIPTION=f'{x},{y}')
            routes.append(tuple(seq))
            self.tracks.append([s,fname,n,role,' > '.join(m.labels[i][2:] if i in m.labels else '%d,%d'%m.xy(i) for i in seq),' '.join('%d,%d'%m.xy(i) for i in seq)])
        if transport or role not in ('guard','sea','air'):assert len(set(routes))==5
        load_kg = 0
        for ordinal,spec in enumerate(unitlist):
            k=spec.rsplit(':',1)[-1]
            parts = []
            ic,items,choices = unit_kit(r, spec, self.year, self.arms, self.index, breakdown=parts)
            self.serial[s]+=1
            uid=self.serial[s]
            self.decisions.extend([s, uid, *choice] for choice in choices)
            if mission=='garrison':
                where=anchor
                self.occ[anchor]+=1
                if self.occ[anchor]+self.reserved[anchor]>9:
                    raise ValueError(f'Garrison would exceed stacking limit: {fname}')
            else:
                where=positions[ordinal] if positions else self.place(s,anchor,role,turn,k)
            x,y=m.xy(where)
            identity = self.identities.get((c, fname, spec))
            name, size = unit_label(r, spec, self.groups[s], identity)
            for part,count,item,each,total,basis in parts:
                self.components.append([s,uid,fname,name,spec,part,count,item,self.names[item],each,total,basis])
            if identity:
                self.identity_rows.append([s,uid,*[identity[k] for k in designations.FIELDS.split()]])
            if (len(name)>16 or (k!='HQ' and '/' in name) or
                    any(row[0]==s and row[2]==fname and row[4].casefold()==name.casefold() for row in self.units)):
                raise ValueError(f'Invalid or repeated name: {name}')
            rule = counter_colors.resolve(self.rules, c, counter_service(r, k))
            self.colors[s, uid] = rule
            color = rule.id
            u=ET.SubElement(a,'UNIT',ID=str(uid),NAME=name,ICON=ic,COLOR=str(color),SIZE=size,EXPERIENCE='untried',
                          CHARACTERISTICS='80000000',PROFICIENCY=str(prof),READINESS=str(90 if turn==1 else 76),
                          SUPPLY='100',EMPHASIS='Limit Losses',REPLACEMENTPRIORITY='2')
            if ic=='Headquarters':u.set('ICONID',str(policy.headquarters_icon(size)) if k=='HQ' else '0')
            if ic=='Antitank':u.set('ICONID','14')
            if turn==1:
                u.attrib.update(X=str(x),Y=str(y),STATUS='3' if s==2 and role not in ('air','sea') else '8')
                if mission in ('border', 'cover'):
                    u.set('STATUS', str(policy.PREPARED))
                self.deployed.append([where,s,uid,name,ic,fname])
            else:u.attrib.update(ENTRY=str(turn),STATUS='1',GOINGTOX=str(x),GOINGTOY=str(y))
            lines=[]
            for j,(key,qty) in enumerate(items.items(),1):
                actual=max(1,round(qty*(.8 if prof<55 else .95))) if qty>=10 else qty
                if transport:
                    load_kg += qty * policy.transport_kg(self.shell, key, mission)
                eq=self.names[key]
                if eq == 'Command Group':actual=qty
                ET.SubElement(u,'EQUIPMENT',ID=str(j),NAME=eq,NUMBER=str(actual),MAX=str(qty),DAMAGE='0')
                self.equipment.append([s,uid,j,key,eq,actual,qty])
                lines.append(f'{eq} {actual}/{qty}')
            self.units.append([s,c,fname,uid,name,ic,size,turn,x,y,prof,u.get('READINESS'),u.get('SUPPLY'),items.get(39,0),' | '.join(lines)])
        if transport:
            self.demand[s,transport,turn] += load_kg
            self.lift.append([s,fname,turn,transport,r['Anchor'],load_kg/1000])
    def finish(self):
        for s,name,turn,transport,anchor,tons in self.lift:
            amount = self.config[transport][s-1]
            if self.demand[s,transport,turn] > amount*1000:
                raise ValueError(f'Estimated full load exceeds T{turn} {transport} lift for side {s}')
        table(self.out/'Lift.csv','Force Formation Turn Type Origin FullTons CombinedTons Capacity',
              [row + [self.demand[row[0],row[3],row[2]]/1000,self.config[row[3]][row[0]-1]]
               for row in self.lift])
        cells = {c.get('loc'): c for c in self.doc.findall('MAP/CELL')}
        for row in self.roster:
            key = int(row['Side']), row['Name']
            if key not in self.fixed:
                continue
            form = next(f for f in self.forces[key[0]] if f.get('NAME') == key[1])
            for u, i in zip(form.findall('UNIT'), self.fixed[key], strict=True):
                prefix = '' if int(row['Turn']) == 1 else 'GOINGTO'
                loc = u.get(prefix+'X') + ',' + u.get(prefix+'Y')
                if loc != '%d,%d'%self.m.xy(i):
                    raise ValueError(f'Unexpected deployment for {key}')
                if row['Mission'] in ('border', 'cover'):
                    if (int(u.get('STATUS')) != policy.PREPARED or
                            sce.cell(cells[loc])[37] < policy.MIN_ENTRENCHMENT):
                        raise ValueError(f'Unprepared border position at {loc}')
        shared = counter_colors.conflicts((s, rule.country, rule) for (s, uid), rule in self.colors.items())
        if shared:
            raise ValueError(f'Conflicting national counter colors: {shared}')
        for force in self.doc.findall('OOB/FORCE'):
            for unit in force.findall('FORMATION/UNIT'):
                key = int(force.get('ID')), int(unit.get('ID'))
                if int(unit.get('COLOR')) != self.colors[key].id:
                    raise ValueError(f'Counter mismatch: {key}')
        table(self.out/'CounterColors.csv', 'Force ID Country Service Color Family Mark Basis',
              [[s, uid, rule.country, rule.service, rule.id, rule.family, rule.mark, rule.basis]
               for (s, uid), rule in self.colors.items()])
        for s,places in [(1,['Rostock','Gustrow','Parchim','Perleberg','SCHWERIN']),
                         (2,['Kolding','Flensburg','KIEL','Bremerhaven','BREMEN','HAMBURG'])]:
            ET.SubElement(self.forces[s],'FORMATION_UNASSIGNED')
            sup=ET.SubElement(self.doc.find('SUPPLIES'),'FORCE',ID=str(s))
            for j,place in enumerate(places):
                i=self.m.loc[place]
                assert self.m.a[i][39]==s-1
                x,y=self.m.xy(i)
                ET.SubElement(sup,'NODE',ID=str(j+1),node=str(j),x=str(x),y=str(y),supply='0')
        write_pools(self.doc.find('REPLACEMENTS'),
                    ((side, item, full) for side, uid, j, item, eq, actual, full in self.equipment),
                    int(self.doc.find('CALENDAR').get('finalTurn')))
        table(self.out/'Infantry.csv',
              'Force ID Year Country Service Formation Spec Group Primary LMG Disposable Launcher AT ITEM Equipment Full Basis',
              self.decisions)
        totals = Counter()
        for s, uid, _, _, _, _, count, item, _, each, full, _ in self.components:
            if count * each != full:
                raise ValueError(f'Component count mismatch: {s}/{uid}/{item}')
            totals[s, uid, item] += full
        covered = {(s, uid) for s, uid, item in totals}
        if totals != {(s, uid, item): full for s, uid, _, item, _, _, full in self.equipment
                      if (s, uid) in covered}:
            raise ValueError('Component totals disagree with authorized equipment')
        table(self.out/'Components.csv',
              'Force ID Formation Unit Spec Component Count ITEM Equipment Each Full Basis', self.components)
        fields = 'Side Name Country Anchor Turn Role Order Units Service Mission HQSize Profiles'
        table(self.out/'RosterInputs.csv', fields, [[row.get(k,'') for k in fields.split()] for row in self.roster])
        table(self.out/'Designations.csv','Force ID '+designations.FIELDS, self.identity_rows)
        table(self.out/'OOB.csv','Force Country Formation ID Unit Icon Size Turn X Y Proficiency Readiness Supply SupportMax Equipment',self.units)
        table(self.out/'Formations.csv','Force Formation Country FirstTurn Role Order Base Units',self.manifest)
        table(self.out/'Equipment.csv','Force Unit Row ITEM Equipment Actual Full',self.equipment)
        table(self.out/'Objectives.csv','Force Formation Track Role Route XY',self.tracks)

def build(out,*,workflow,approved=None,fixed_end=False):
    from .north import source_files
    from .scenario_review import MODES, release_allowed
    if workflow not in MODES or (approved is not None and workflow!='two-step'):
        raise ValueError('Invalid scenario workflow')
    doc=init(fixed_end=fixed_end)
    if workflow=='one-step' and out.name.startswith('v') and out.name[1:].isdigit():
        doc.find('HEADER').set('name','Hamburg 1989 '+out.name)
    m=Region()
    a=Army(doc,m,out)
    m.export(doc,out)
    for row in a.roster:a.formation(row)
    a.finish()
    from .north_view import preview
    preview(m,a,out)
    from .north_charts import render
    render(m,a,out,rows('plans'))
    extras=[Path('src')/x for x in ('north_map.py','north_view.py','north_charts.py','north_region.py','coast.py','edge_terrain.py')]
    extras += [Path('reference/terrain/地形分析/地图编码说明.md'),*sorted(p for p in INPUT.iterdir() if p.is_file())]
    if release_allowed(out, workflow, approved, source_files(extras), fixed_end=fixed_end):
        plans_and_events(doc,m,out,fixed_end=fixed_end)
        save(doc,out,extras)
        import shutil
        title=doc.find('HEADER').get('name')
        shutil.copyfile(INPUT/'Briefing.bmp',out/(title+'.bmp'))
        shutil.copyfile(INPUT/'照片来源.md',out/'照片来源.md')
    else:
        print('待用户审阅编制、代表算子和五套双方路径，尚未输出剧本。', out)
