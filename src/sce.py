"""Experimental TOAW IV 151 writer. No game installation required."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

from .sce_icons import ICONS

SIZE = 66125672
CELL, UNIT, FORM, FORCE, TOP = 67012, 23587012, 33587012, 58147012, 58147140
CAL, EVENT, SUP, CACHE = 59127140, 59127192, 60927192, 60939168
PLACE, REP, BOUNDS, VAR, EQ = 64859168, 65003168, 65203168, 65287532, 65287684
SIDE = 700
EMPTY = 20000
# Only inherit opaque bytes from the tested lab shell, never a random saved game.
SHELL = 'cdc5196afb0e0d869b54a7e77c149921c946d81efa0cd7a32bea4d47b07c9097'


def require(ok, message):
    if not ok:
        raise ValueError(str(message))


def number(value, lo=0, hi=2147483647):
    require(value is not None and lo <= int(value) <= hi, f'Expected {lo}..{hi}, got {value}')
    return int(value)


def put(buf, off, *values):
    struct.pack_into(f'<{len(values)}i', buf, off, *values)


def read(buf, off, n=1):
    return struct.unpack_from(f'<{n}i', buf, off)


def name(buf, off, size, value, limit=None):
    data = value.encode('ascii')
    require(len(data) <= (limit or size-1) and b'\0' not in data, f'Invalid text: {value[:50]}')
    buf[off:off+size] = data.ljust(size, b'\0')


def text(buf, off, length):
    return bytes(buf[off:off+length]).split(b'\0', 1)[0].decode('ascii')


def load(path):
    with gzip.open(path, 'rb') as f:
        data = f.read(SIZE+1)
    require(len(data) == SIZE and data.startswith(b'TOAC NM scenario\0')
            and read(data, 284, 2) == (151, 2), 'Expected a 151 SCE, not a save')
    return data


def unique(root, tag):
    nodes = root.findall(tag)
    require(len(nodes) == 1, f'Expected one {tag}')
    return nodes[0]


def rows(parent, tag, capacity):
    seen = set()
    for item in parent:
        if tag == 'FORMATION' and item.tag == 'FORMATION_UNASSIGNED' and not len(item):
            continue
        require(item.tag == tag, f'Unexpected {item.tag} under {parent.tag}')
        idx = number(item.get('ID'), 1, capacity)
        require(idx not in seen, f'Duplicate {tag} {idx}')
        seen.add(idx)
        yield idx, item


def coord(values, dims):
    x, y = values
    return number(x, 0, dims[0]-1), number(y, 0, dims[1]-1)


def cell(node):
    raw = node.attrib['b'].removeprefix('/').split('/')
    require(len(raw) == 48, 'Expected 48 bytes per cell')
    return bytes(map(int, raw))


def map_data(b, m, verify=False):
    require(m.get('version') == '100' and all(int(m.attrib[k]) == 0 for k in
            ('offsetx', 'offsety', 'minx', 'miny')), 'Expected zero-origin MAP v100')
    bounds = tuple(number(m.get(k), 0, SIDE-1) for k in ('maxx', 'maxy'))
    w, h = dims = tuple(v+1 for v in bounds)
    if verify:
        require(read(b, 66000, 2) == read(b, BOUNDS, 2) == bounds, 'Dimensions')
    else:
        put(b, 66000, *bounds)
        put(b, BOUNDS, *bounds)
        b[CELL:UNIT] = bytes(UNIT-CELL)
        b[PLACE:REP] = struct.pack('<9i', 999, *([0]*8))*4000
        b[SUP:CACHE] = struct.pack('<3i', 999, 999, 0)*998
        b[CACHE:PLACE] = bytes(PLACE-CACHE)
        b[TOP:CAL] = struct.pack('<H', EMPTY)*(SIDE*SIDE)
    seen = bytearray(w*h)
    ids = set()
    for node in m:
        x, y = coord(node.attrib['loc'].split(','), dims)
        if node.tag == 'CELL':
            require(not seen[x*h+y], f'Duplicate cell {x},{y}')
            seen[x*h+y] = 1
            off = CELL + 48*(x*SIDE+y)
            if verify:
                require(b[off:off+48] == cell(node), f'Cell {x},{y}')
            else:
                b[off:off+48] = cell(node)
        else:
            require(node.tag == 'PLACE', node.tag)
            idx = number(node.get('ID'), 1, 4000)
            value = node.attrib['name']
            require(idx not in ids and value.strip() and value.isprintable(), f'Place {idx}')
            ids.add(idx)
            off = PLACE + 36*(idx-1)
            if verify:
                require(read(b, off, 2) == (x, y) and text(b, off+8, 28) == value, idx)
            else:
                put(b, off, x, y)
                name(b, off+8, 28, value, 24)
    require(all(seen), 'Incomplete grid')
    if verify:
        for x in range(SIDE):
            start = CELL + 48*(x*SIDE + (h if x < w else 0))
            require(not any(b[start:CELL + 48*(x+1)*SIDE]), 'Outside grid')
        for i in set(range(1, 4001))-ids:
            require(read(b, PLACE+36*(i-1), 9) == (999,)+(0,)*8, 'Stale place')
    return dims


def clear_oob(b):
    # Fresh editor defaults. The persistent ID at +476 is global, even for unused slots.
    blank = bytearray(500)
    put(blank, 404, 0, 10, -1, 0, 0, 33, 100, 100, EMPTY, EMPTY, 999, 999,
        1, 0, 999, 999, 1, 0, 0, 0, 0, 0, -1, 0)
    b[UNIT:FORM] = blank * EMPTY
    for j in range(EMPTY):
        put(b, UNIT+j*500+476, j)
        if j >= 10000:
            put(b, UNIT+j*500+408, 650)
    blank = bytearray(6140)
    put(blank, 20, *([EMPTY]*32), 100, 100, 0, 0, 1, 1, 0)
    blank[176:6116] = struct.pack('<3i', 999, 999, 0)*495
    b[FORM:FORCE] = blank * 4000
    b[REP:BOUNDS] = struct.pack('<5i', 0, 0, 0, 1999, 0)*10000
    put(b, 66008, 0, 0)


def reset_events(b):
    blank = bytearray(180)
    put(blank, 16, 10000, 0, 100, 0, 0, 0, 0, 1999)
    b[EVENT:SUP] = blank*10000
    put(b, 66020, 0)


def scenario_text(value):
    """The game's briefing pane expects CRLF, including blank lines."""
    return value.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\r\n')


def header(b, title, description, forces):
    name(b, 20, 256, title, 63)
    name(b, 292, 16384, scenario_text(description))
    for i in range(1, 4):
        name(b, 292+16384*i, 16384, '')
    for side, f in enumerate(forces):
        off = FORCE + side*64
        label = f.attrib['NAME']
        require(label.strip(), 'Empty side name')
        name(b, 65832+17*side, 17, label)
        name(b, off, 17, label)
        put(b, off+52, *(number(f.get(k), 0, 255) for k in ('proficiency','supply','flag')))
    name(b, 65868, 64, ' x '.join(f.attrib['NAME'] for f in forces))


def base_image(base, m):
    require(hashlib.sha256(base).hexdigest() == SHELL, 'Use the unchanged Event Lab L.sce shell')
    b = bytearray(base)
    dims = map_data(b, m)
    clear_oob(b)
    reset_events(b)
    return b, dims


SIZES = ('Section', 'Platoon', 'Company', 'Battalion', 'Regiment', 'Brigade', 'Division',
         'Corps', 'Army', 'Army Group', 'Theater', 'Supreme Command')
SUPPORT = ('Internal Support', 'Army Support', 'Force Support', 'Free Support')
LOSSES = ('Minimize Losses', 'Limit Losses', 'Ignore Losses')
ORDERS = ('Defend', 'Attack', 'Secure', 'Screen', 'Static', 'Wait', 'Hold', 'Delay',
          'Independent', None, 'Advance', 'Garrison')
TRIGGERS = {'1 occupies':1, '2 occupies':2, 'Turn':3, 'Event activated':6,
            'Event cancelled':7, '1 uses nuclear':10, '2 uses nuclear':11,
            'Variable value':14, 'Unit destroyed':15}
EFFECTS = {'Victory 1+':1, 'Victory 2+':2, 'End normal':10, 'News only':11, 'Activate event':23,
           'Cancel event':24, 'Nuclear OK 1':15, 'Nuclear OK 2':16,
           'Variable +':58, 'Variable -':59, 'Theater Option 1':60, 'Theater Option 2':61,
           'Force 1 track':62, 'Force 2 track':63, 'PO 1 Activate':65, 'PO 2 Activate':66}
for _label, _code in [('Theater recon',26), ('Air transport',30), ('Sea transport',32),
                      ('Rail transport',34), ('Rail repair',39), ('Rail damage',41),
                      ('Supply radius',43), ('Pestilence',68)]:
    for _side in range(2):
        EFFECTS[f'{_label} {_side+1}'] = _code+_side


def allowed(node, keys):
    unknown = set(node.attrib)-set(keys.split())
    require(not unknown, f'{node.tag} {node.get("ID")}: unsupported {unknown}')


def icon(u, prefix=''):
    label = u.get(prefix+'ICON')
    code = u.get(prefix+'ICONID')
    if prefix and label is None and code is None:
        return -1
    options = ICONS.get(label, ())
    if code is not None:
        idx = number(code, 0, 127)
        require(idx in options, f'Icon conflict {label} {idx}')
        return idx
    require(len(options)==1, f'Unknown or ambiguous icon {label}, give explicit ID from {options}')
    return options[0]


def write_events(b, root, dims):
    events = dict(rows(unique(root, 'EVENTS'), 'EVENT', 10000))
    require(set(events) == set(range(1, len(events)+1)), 'Sparse event IDs require separate handling')
    # Options and Activate effects point to zero-based slots. CONTINGENCY is one-based.
    entries = set()
    watched = {(int(f.get('ID'))-1)*10000 + int(u.get('ID'))-1
               for f in root.findall('OOB/FORCE') for u in f.findall('FORMATION/UNIT')}
    put(b, 66020, len(events))
    for j, e in events.items():
        allowed(e, 'ID TRIGGER EFFECT VALUE TURN CONTINGENCY CHANCE VARIABLE X Y NEWS')
        off = EVENT+180*(j-1)
        trigger = TRIGGERS[e.attrib['TRIGGER']]
        effect = EFFECTS[e.attrib['EFFECT']]
        value = int(e.get('VALUE', '0'))
        if effect in (62,63):
            number(value,0,4)
        link = number(e.get('CONTINGENCY', '10001'), 1, 10001)-1
        if trigger in (6,7):
            require(link+1 in events, 'Missing event contingency')
        if trigger == 15:
            require(value in watched and effect == 11, 'Invalid unit monitor')
        if trigger == 14:
            require(effect == 11 and value >= 0, 'Use a news relay for variable thresholds')
        if effect in (15,16):
            number(value,0,99)
        if trigger in (1,2):
            # Editor omits zero coordinates. Require at least one explicit value in new input.
            require('X' in e.attrib or 'Y' in e.attrib, 'Occupation needs a location')
        if effect in (60,61):
            require(e.get('NEWS','').strip(), 'Empty theater option')
        if effect in (23,24,60,61,65,66) and not (effect in (60,61) and value == 9999):
            require(value+1 in events and value+1 != j, 'Missing or recursive event target')
            if effect != 24:
                entries.add(value+1)
        x, y = coord((e.get('X',0),e.get('Y',0)), dims)
        put(b, off, trigger, x, y, value, link, number(e.get('TURN',0),0,1999),
            number(e.get('CHANCE',100),0,100), int(e.get('VARIABLE',0)), 4, effect)
        name(b, off+48, 78, e.get('NEWS',''))
    for j in events:
        seen=set()
        while events[j].get('TRIGGER') in ('Event activated','Event cancelled'):
            if (j in entries and events[j].get('TRIGGER') == 'Event activated'
                    and int(events[j].get('CONTINGENCY')) == j):
                break
            require(j not in seen,'Cyclic event contingency')
            seen.add(j)
            j=int(events[j].get('CONTINGENCY'))
    return events


def equipment_index(b):
    result = {}
    for idx in range(5000):
        off = EQ+156*idx
        label = bytes(b[off:off+36]).split(b'\0',1)[0].decode('cp1252', errors='replace')
        if label and label != 'Spare Equipment':
            result.setdefault(label, []).append(idx)
    return result


def write_unit(b, u, side, idx, dims, events, index, bindings):
    allowed(u, 'ID NAME ICON ICONID SECONDARYICON SECONDARYICONID SIZE COLOR EXPERIENCE '
            'CHARACTERISTICS CHARACTERISTICS2 PROFICIENCY READINESS SUPPLY X Y GOINGTOX GOINGTOY '
            'STATUS ENTRY EMPHASIS REPLACEMENTPRIORITY NEXT MAXRANGE')
    off = UNIT + idx*500
    require(u.attrib['NAME'].strip(), 'Empty unit name')
    name(b, off, 20, u.attrib['NAME'], 16)
    used = set()
    for n, e in rows(u, 'EQUIPMENT', 24):
        allowed(e, 'ID NAME NUMBER MAX DAMAGE')
        key = f'{side}/{u.get("ID")}/{n}'
        choices = index.get(e.attrib['NAME'], [])
        eqid = bindings.pop(key, choices[0] if len(choices)==1 else None)
        require(type(eqid) is int and eqid in choices and eqid != 0 and eqid not in used,
                f'Invalid, ambiguous or repeated equipment {key} {e.get("NAME")}: {choices[:12]}')
        used.add(eqid)
        maximum = number(e.get('MAX'),1)
        put(b, off+20+16*(n-1), eqid, number(e.get('NUMBER'),0,maximum),
            maximum, number(e.get('DAMAGE',0)))
    require(used, f'Empty unit {idx}')
    status = number(u.get('STATUS'), 1, 8)
    entry = 0
    x = y = gx = gy = 999
    if status in (1,2):
        require('X' not in u.attrib and 'Y' not in u.attrib and 'NEXT' not in u.attrib,
                'Reinforcement already on map')
        entry = number(u.get('ENTRY'), 1, 10000 if status == 2 else 2000)-1
        require(status == 1 or entry+1 in events, 'Missing reinforcement event')
        gx, gy = coord((u.get('GOINGTOX'),u.get('GOINGTOY')), dims)
    else:
        require('ENTRY' not in u.attrib, 'Unexpected deployed ENTRY')
        x, y = coord((u.get('X'), u.get('Y')), dims)
        if 'GOINGTOX' in u.attrib or 'GOINGTOY' in u.attrib:
            gx, gy = coord((u.get('GOINGTOX'),u.get('GOINGTOY')), dims)
    xp = ('untried','veteran').index(u.attrib['EXPERIENCE'])
    mask = int(u.get('CHARACTERISTICS',str(xp)),16)
    require(mask & 1 == xp, 'Experience conflicts with CHARACTERISTICS')
    # Keep the requested mask, including bit 3. Some editor imports clear that bit.
    struct.pack_into('<I', b, off+404, mask)
    put(b, off+408, number(u.get('COLOR'),0,255)*128+icon(u), icon(u,'SECONDARY'),
        SIZES.index(u.attrib['SIZE']), 0, number(u.get('PROFICIENCY'),0,100),
        number(u.get('READINESS'),0,100), number(u.get('SUPPLY'),0,255), EMPTY, EMPTY,
        x, y, status, entry, gx, gy, LOSSES.index(u.attrib['EMPHASIS']), 0, idx, 0, 0,
        number(u.get('REPLACEMENTPRIORITY',0),0,5), int(u.get('MAXRANGE',-1)))
    struct.pack_into('<I', b, off+496, int(u.get('CHARACTERISTICS2','0'),16))
    return x, y


def stacks(b, groups):
    for (x,y), units in groups.items():
        require(len({j//10000 for j in units}) == 1, f'Mixed forces at {x},{y}')
        require(len(units) <= 9, f'Overstack at {x},{y}')
        if any('NEXT' in u.attrib for u in units.values()):
            links = {j:number(u.get('NEXT'),1,10000)-1+j//10000*10000
                     for j,u in units.items() if 'NEXT' in u.attrib}
            heads = units.keys()-set(links.values())
            require(len(heads)==1, 'Invalid stack head')
            j = next(iter(heads))
            chain = []
            while j != EMPTY:
                require(j in units and j not in chain, 'Stack crosses cells or cycles')
                chain.append(j)
                j = links.get(j, EMPTY)
            require(len(chain)==len(units), 'Disconnected stack')
        else:
            chain = sorted(units)
        struct.pack_into('<H', b, TOP+2*(x*SIDE+y), chain[0])
        for j,k in zip(chain, chain[1:]):
            put(b, UNIT+500*j+440, k)


def write_oob(b, forces, dims, events, bindings):
    index = equipment_index(b)
    groups = {}
    for s,f in enumerate(forces):
        seen = set()
        allowed(f, 'ID NAME proficiency supply flag')
        for fid,a in rows(f,'FORMATION',2000):
            allowed(a, 'ID NAME PROFICIENCY SUPPLY SUPPORTSCOPE ORDERS EMPHASIS ENTRYTURN')
            off = FORM + (s*2000+fid-1)*6140
            require(a.attrib['NAME'].strip(), 'Empty formation name')
            name(b, off, 20, a.attrib['NAME'], 16)
            order = ORDERS.index(a.attrib['ORDERS'])
            put(b, off+148, number(a.get('PROFICIENCY'),0,100), number(a.get('SUPPLY'),0,255),
                SUPPORT.index(a.attrib['SUPPORTSCOPE']), 0, order, LOSSES.index(a.attrib['EMPHASIS']),
                number(a.get('ENTRYTURN',1),1,2000)-1)
            tracks = set()
            members = []
            for node in a:
                if node.tag == 'OBJECTIVES':
                    track = number(node.get('TRACK'),1,5)
                    require(track not in tracks, 'Duplicate objective track')
                    tracks.add(track)
                    for j, objective in rows(node,'OBJECTIVE',99):
                        allowed(objective, 'ID X Y DESCRIPTION')
                        xy = coord((objective.get('X'),objective.get('Y')), dims)
                        put(b, off+176+12*((track-1)*99+j-1), *xy, 0)
                else:
                    require(node.tag=='UNIT',node.tag)
                    uid = number(node.get('ID'),1,10000)
                    require(uid not in seen and len(members)<32, f'Invalid member {uid}')
                    seen.add(uid)
                    idx = s*10000+uid-1
                    members.append(idx)
                    xy = write_unit(b,node,s+1,idx,dims,events,index,bindings)
                    if xy != (999,999):
                        groups.setdefault(xy,{})[idx] = node
            require(members,'Empty formation')
            put(b, off+20, *members)
        require(seen==set(range(1,len(seen)+1)), 'New unit IDs must be contiguous per force')
        put(b, 66008+4*s, len(seen))
    require(not bindings, f'Unused equipment bindings: {bindings}')
    stacks(b,groups)


def sides(root, tag):
    table = dict(rows(unique(root,tag),'FORCE',2))
    require(set(table)=={1,2}, f'Expected both sides for {tag}')
    return table[1],table[2]


def logistics(b, root, dims):
    for s,f in enumerate(sides(root,'SUPPLIES')):
        for j,e in rows(f,'NODE',499):
            allowed(e, 'ID node x y supply')
            require(int(e.get('node',j-1))==j-1, 'Supply index')
            xy = coord((e.get('x'),e.get('y')),dims)
            put(b, SUP+12*(s*499+j-1),*xy,number(e.get('supply'),0,255))
    for s,f in enumerate(sides(root,'REPLACEMENTS')):
        for j,e in rows(f,'NODE',5000):
            allowed(e,'ID available rate start end inventory')
            values = [number(e.get(k)) for k in ('available','rate','start','end','inventory')]
            require(values[2]<=values[3], 'Production dates')
            put(b, REP+20*(s*5000+j-1), *values)


CALENDAR = 'turnLength startHour startDay startMonth startYear currentTurn finalTurn'
ENV = 'scale zone precipitation temperature boundary1 boundary2'
VARIABLES = ('attritionDivider maxRoundsPerBattle AAALethalityRate engineeringRate hexConversionRate '
             'entrenchmentRate combatDensityRate supplyMovementRate supplyReadinessRate roadCost '
             'navalAttritionDivider newMudRulesScalar')


def values(node, keys):
    return [int(node.attrib[k]) for k in keys.split()]


def settings(b, root, dims):
    h = unique(root, 'HEADER')
    require(h.get('version')=='151', 'Expected GAM 151')
    put(b,65828,number(h.get('firstPlayer'),0,1))
    cal = values(unique(root,'CALENDAR'),CALENDAR)
    env = values(unique(root,'ENVIRONMENT'),ENV)
    number(env[0],0,10)
    require(cal[5]==0 and cal[6]>=0, 'Initial scenarios only')
    for boundary in env[4:]:
        require(boundary==999 or 0<=boundary<dims[1], 'Weather boundary outside map')
    put(b,CAL,*cal,*env)
    put(b,66024,*cal)
    put(b,66016,env[0])
    var = unique(root,'VARIABLES')
    require(not any(int(var.get(k,0)) for k in
                    ('scenarioIsOver','ceaseFire','eventEngineVariable','riversAlongEdges')),
            'Unsupported non-default scenario flags')
    put(b,VAR,*values(var,VARIABLES))
    zones = dict(rows(unique(root,'WEATHERZONES'),'ZONE',3))
    require(len(zones)==3, 'Expected three weather zones')
    for j,z in zones.items():
        require(not any(int(z.get(k,0)) for k in ('olddeltaT','olddirection','nextClouds')),
                'Unsupported weather history')
        put(b,BOUNDS+8+12*(j-1),*values(z,'precipitation temperature visibility'))
        put(b,BOUNDS+44+8*(j-1),*values(z,'direction deltaT'))
    for s,f in enumerate(sides(root,'FORCEVARIABLES')):
        # Unsupported switches must match the known shell. Never silently discard a
        # transport plan, new weapons or a live game state.
        defaults = dict.fromkeys(('chemicalsUsed chemicalsAvailable nukesUsed nukesAvailableInitial '
                                  'nukesAvailableCurrent globalRecce globalGuerillas newReinforcements '
                                  'interdiction currentTrack forcePestilence recentAirLosses').split(), 0)
        defaults.update(externalPOBias=2, navalCriticalScalar=10, RFCScalar=10)
        for mode in ('Rail', 'Air', 'Sea'):
            for suffix in ('Initial','Current','Last'):
                defaults[f'global{mode}cap{suffix}'] = 0
        for key, default in defaults.items():
            require(int(f.get(key,default))==default, f'Unsupported FORCEVARIABLES {key}')
        offsets = [('roadSupplyRadius',65269496),('forceMoveBias',65287496),
                        ('microUnitIcon',65269424),('iconTints',65269432),
                        ('forceNBCReadiness',65269516),('forcePGWMultiplier',65269524),
                        ('forceElectronicSupport',65269532),('forceAirRefuel',65269540),
                        ('forceNightProficiency',65269548),('ZOCCost',65287604),
                        ('extendedSupply',65287580),
                        ('victoryModifications',65269440),('globalHandicap',65269448),
                        ('globalRailRepair',65269456),('globalRailDestruction',65269464),
                        ('globalAirHandicap',65269504),('forceCommunication',65287512),
                        ('forceLossIntolerance',65287520)]
        allowed(f, 'ID reconstitutionPointX reconstitutionPointY reconstitutionPointValue '
                + ' '.join(defaults) + ' ' + ' '.join(k for k,_ in offsets))
        for key,off in offsets:
            put(b,off+4*s,int(f.attrib[key]))
        rx,ry,v = values(f,'reconstitutionPointX reconstitutionPointY reconstitutionPointValue')
        if (rx,ry)!=(999,999):
            coord((rx,ry),dims)
        put(b,65269472+12*s,rx,ry,v)


def audit_links(b,dims):
    """Walk the binary references independently of the in-memory stack builder."""
    deployed, pending = set(), set()
    for s,count in enumerate(read(b,66008,2)):
        pool = set(range(s*10000,s*10000+count))
        members = []
        for j in range(2000):
            k = FORM+6140*(s*2000+j)
            members.extend(m for m in read(b,k+20,32) if m!=EMPTY)
        require(sorted(members)==sorted(pool),'Incomplete/duplicate formation membership')
        for idx in pool:
            k = UNIT+500*idx
            require(read(b,k+476)==(idx,), 'Identity')
            x,y,status,entry,gx,gy = read(b,k+444,6)
            if status in (1,2):
                require((x,y)==(999,999) and (status==1 or 0<=entry<read(b,66020)[0]),'Entry')
                coord((gx,gy),dims)
                pending.add(idx)
            else:
                coord((x,y),dims)
                deployed.add(idx)
    visited = set()
    for cell_idx,(j,) in enumerate(struct.iter_unpack('<H',memoryview(b)[TOP:CAL])):
        if j == EMPTY:
            continue
        xy = coord(divmod(cell_idx,SIDE),dims)
        while j != EMPTY:
            require(j in deployed and j not in visited and read(b,UNIT+500*j+444,2)==xy,
                    f'Bad chain at {xy}')
            visited.add(j)
            j = read(b,UNIT+500*j+440)[0]
    require(visited==deployed,'Orphan deployed unit')
    return len(deployed),len(pending)


def build(base, root, bindings=None, scale=None, title=None, *, gun_pack=None, variants=None):
    require(root.tag=='GAME','Expected GAME')
    m = unique(root,'MAP')
    b,dims = base_image(base,m)
    if variants is not None:
        from .sce_variants import install
        require(len(root)>1 and gun_pack is None, 'Use one equipment pack for a full scenario')
        install(b, *variants)
    if gun_pack is not None:
        from .sce_guns import gun_variants
        require(len(root)>1, 'Gun variants need a scenario')
        gun_variants(b,*gun_pack)
    if len(root)==1:
        require(not bindings,'No OOB for bindings')
        forces = [ET.Element('FORCE',NAME=label,proficiency='100',supply='100',flag=flag)
                  for label,flag in [('1st Force','113'),('2nd Force','111')]]
        header(b,title or 'Map draft','Map only. No units or events.',forces)
        put(b,65287496,100,100)
        code = number(scale,0,10)
        put(b,CAL+28,code)
        put(b,66016,code)
        name(b,66052,30,'')
    else:
        require(all(n.tag in {'HEADER','SECURITY','CALENDAR','ENVIRONMENT','WEATHERZONES',
                              'FORCEVARIABLES','VARIABLES','MAP','OOB','EVENTS','SUPPLIES','REPLACEMENTS'}
                    for n in root), 'Unsupported GAM section')
        require(scale is None and title is None,'GAM contains its own scale and title')
        h = unique(root,'HEADER')
        forces = sides(root,'OOB')
        require(all(h.get(f'forceName{i}')==f.get('NAME') for i,f in enumerate(forces,1)),
                'HEADER and OOB force names differ')
        header(b,h.attrib['name'],(h.findtext('description') or '').strip(),forces)
        for i,key in enumerate(('outcomesWin','outcomesLose','outcomesDraw'),1):
            name(b, 292+16384*i, 16384, scenario_text((h.findtext(key) or '').strip()))
        name(b,66052,30,'')
        settings(b,root,dims)
        events = write_events(b,root,dims)
        write_oob(b,forces,dims,events,dict(bindings or {}))
        logistics(b,root,dims)
    require(len(b)==SIZE,'Unexpected size')
    return b


def publish(path, b, m):
    require(path.suffix.lower()=='.sce', 'Expected new .sce output')
    payload = gzip.compress(b,compresslevel=6,mtime=0)
    require(gzip.decompress(payload)==b,'Compression mismatch')
    dims = map_data(b,m,True)
    deployed,pending = audit_links(b,dims)
    with path.open('xb') as f:
        f.write(payload)
    require(load(path)==b,'Readback mismatch')
    return dict(dimensions=dims, places=len(m.findall('PLACE')), sides=read(b,66008,2),
                deployed=deployed,reinforcements=pending,events=read(b,66020)[0],
                sha256=hashlib.sha256(payload).hexdigest())


def main(args):
    parser = argparse.ArgumentParser(description='Experimental SCE 151 writer for a new ground OOB or blank map')
    parser.add_argument('--template',required=True,type=Path,help='Unmodified Event Lab L.sce')
    parser.add_argument('--input',required=True,type=Path,help='GAM or standalone MML')
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--bindings',type=Path,help='JSON equipment slot overrides')
    parser.add_argument('--scale',type=int,help='MML only: TOAW scale code, not km')
    parser.add_argument('--title',help='MML only: ASCII title')
    opt = parser.parse_args(args)
    try:
        require(__debug__,'Do not use -O')
        require(not opt.output.exists(),'Output exists')
        require(opt.input.suffix.lower() in ('.gam','.mml'), 'Expected .gam or .mml')
        root = ET.parse(opt.input).getroot()
        require((opt.input.suffix.lower()=='.mml') == (len(root)==1),
                'MML must contain only GAME/MAP. Full settings are required for GAM.')
        bindings = json.loads(opt.bindings.read_text('utf-8-sig')) if opt.bindings else {}
        require(isinstance(bindings,dict),'Expected JSON object')
        b = build(load(opt.template),root,bindings,opt.scale,opt.title)
        print(json.dumps(publish(opt.output,b,root.find('MAP'))))
    except (KeyError,ValueError,struct.error,ET.ParseError,OSError) as exc:
        parser.error(str(exc))
