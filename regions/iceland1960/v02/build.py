"""Revise the frozen Iceland map without rebuilding unrelated networks."""
import csv
import hashlib
import json
import shutil
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np

from src.coast import neighbors, flood, approaches, inspect, shorelines
from src.map_export import save_pair
from ..fetch import base, urls
from ..preview import render
from .coast_sources import D, cache, sources

ROOT = D.parents[2]
V1 = ROOT/'releases/Iceland-1960/v01'
W, H = 139, 85
N = neighbors(W,H)
KEYS = [divmod(i,H) for i in range(W*H)]
EDGE = {i for i, adj in enumerate(N) if -1 in adj}
CUT = {124*H+32, 125*H+32}


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def archive_inputs():
    items = []
    def add(f, target, description, url=''):
        items.append(dict(path=target, local=f.relative_to(ROOT).as_posix(),
                          title=description, url=url))
    for folder, hashes in [(base,D.parent/'sha256.json'), (cache,D/'coast_sha256.json')]:
        for n,h in json.loads(hashes.read_text()).items():
            f = folder/n
            if not f.exists() or digest(f)!=h:
                raise ValueError(f'Check archived input {n} in {folder}')
            if folder==base:
                add(f,'data/'+n,'v01 地理与历史输入',urls[n])
            else:
                link, title = sources[n]
                add(f,'coast/'+n,title,link)
    for line in (V1/'SHA256SUMS').read_text('utf-8-sig').splitlines():
        h,n = line.split('  ',1)
        assert digest(V1/n)==h,n
    for f in [ROOT/'atlas.py', ROOT/'AGENTS.md', ROOT/'requirements.txt', ROOT/'inputs/blank.gam',
              ROOT/'reference/terrain/地形分析/地图编码说明.md',
              ROOT/'tests/test_coast.py',ROOT/'src/coast.py',ROOT/'src/map_export.py',ROOT/'src/source_archive.py',
              *sorted(V1.iterdir()),*sorted(D.parent.iterdir()),*sorted(D.iterdir())]:
        if f.is_file():
            add(f,'project/'+f.relative_to(ROOT).as_posix(),'固定底稿、规则与复算代码')
    return items


def parse(doc):
    cells = doc.findall('MAP/CELL')
    assert [c.get('loc') for c in cells]==[f'{x},{y}' for x,y in KEYS]
    a = np.array([[int(k) for k in c.get('b')[1:].split('/')] for c in cells])
    assert a.shape==(W*H,48)
    return a


def read_flags(a):
    return (set(np.where(a[:,10]>0)[0].tolist()),set(np.where(a[:,11]>0)[0].tolist()),
            set(np.where(a[:,38]&1)[0].tolist()))


def design(rows, a):
    shallow, deep, ports = read_flags(a)
    water = shallow | deep | CUT
    ocean = set(flood(N,water,EDGE))
    coast = {j for i in ocean for j in N[i] if j>=0 and j not in water}
    assert len(ports)==26 and ports<=coast
    assert all(not (deep & set(N[i])) for i in ports)
    rules = {}
    for i in sorted(coast):
        r = rows[i]
        w, lat = -float(r['longitude']),float(r['latitude'])
        height, relief = int(r['median_m']),int(r['relief_m'])
        # Coarse operational constraints. Thresholds are scenario design choices.
        if i in ports:
            rule = '港口'
        elif lat<64.36 and 14.95<w<22.38 and lat<63.91+max(0,18-w)*0.16:
            rule = '南岸沙原与强浪'
        elif 64.94<=lat<65.56 and 21.7<w<23.7:
            rule = '布雷扎湾浅滩'
        elif height>=125 or relief>=285 or a[i,6] or a[i,7]:
            rule = '陡岸与山地'
        elif a[i,22] and not (a[i,14] or a[i,31]):
            rule = '河口滩地'
        elif a[i,14] or a[i,31]:
            rule = '沿岸聚落或道路'
        elif height<=75 and relief<165:
            rule = '较缓低岸'
        else:
            rule = '起伏岸段'
        rules[i]=rule
    blocked={i for i,r in rules.items() if r not in {'港口','沿岸聚落或道路','较缓低岸'}}
    shoals={i for i in blocked if rules[i] in {'南岸沙原与强浪','布雷扎湾浅滩'}}
    fringe={j for i in shoals for j in N[i] if j in ocean}
    banks={i for i in ocean if len(fringe.intersection(N[i]))>=2 and
           not any(j in coast and j not in blocked for j in N[i])}
    deep=approaches(N,ocean,EDGE,ports,blocked,banks)
    for i in CUT:
        assert a[i,6] and not any(a[i,k] for k in (14,22,31,38))
        a[i,:]=0
    for i in sorted({j for i in CUT for j in N[i]}):
        if a[i,6]:
            a[i,6]=sum(1<<d for d,j in enumerate(N[i]) if j>=0 and a[j,6]) or 64
    shorelines(N,a,water-deep,deep)
    return rules,blocked


def verify(doc, before, labels):
    assert doc.find('ENVIRONMENT').get('scale')=='1'
    assert doc.find('CALENDAR').get('startYear')=='1960'
    a = parse(doc)
    shallow, deep, ports = read_flags(a)
    access = inspect(N,shallow,deep,ports,EDGE)
    assert access.deep==deep and EDGE<=deep and CUT<=deep
    assert len(ports)==26 and ports<=access.normal
    assert all(not labels[i].startswith('#2') for i in ports)
    assert all(s.isascii() and len(s)<=24 for s in labels.values())
    assert not np.any(a[list(shallow|deep)][:,[5,6,7,14,22,31,38]])
    assert np.max(np.count_nonzero(a[:,[2,4,5,6,7,10,11,14]],axis=1))<=1
    keep = [k for k in range(48) if k not in (6,10,11,35,36)]
    assert np.array_equal(before[:,keep],a[:,keep])
    assert set(np.where((a[:,6]>0)!=(before[:,6]>0))[0])==CUT
    for i,adj in enumerate(N):
        for d,j in enumerate(adj):
            for k in (2,4,5,6,7,14,22,31):
                assert bool(a[i,k] & (1<<d))==(j>=0 and bool(a[j,k] & (1<<((d+3)%6))))
    for i,path in access.routes.items():
        assert path[-1] in EDGE and set(path)<=deep
        assert all(v in N[u] for u,v in zip([i]+path,path))
    return access


def write_csv(OUT, filename, header, rows):
    with (OUT/filename).open('w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(header)
        writer.writerows(rows)


def build_v02(revision='v02'):
    if revision not in ('v02','v03'):
        raise ValueError(revision)
    OUT=ROOT/'out'/('Iceland-1960-'+revision)
    STEM='Iceland 1960 5km '+revision
    inputs=archive_inputs()
    previous={}
    if revision=='v03':
        from ..v03.labels import add_sources, recolor, audit
        add_sources(inputs, ROOT)
    OUT.mkdir(exist_ok=True,parents=True)
    doc=ET.parse(V1/'Iceland 1960 5km.gam').getroot()
    with (V1/'Grid.csv').open(encoding='utf-8-sig') as stream:
        rows=list(csv.DictReader(stream))
    a=parse(doc)
    before=a.copy()
    rules,blocked=design(rows,a)
    shallow,deep,ports=read_flags(a)
    labels={}
    for node in doc.findall('MAP/PLACE'):
        x,y=map(int,node.get('loc').split(','))
        i=x*H+y
        s=node.get('name')
        if i in ports and s.startswith('#2'):
            s='#0'+s[2:]
            node.set('name',s)
        if revision=='v03':
            previous[node.get('loc')]=s
            s=recolor(s)
            node.set('name',s)
        labels[i]=s
    assert len(labels)==63
    doc.find('HEADER').set('name',STEM)
    doc.find('HEADER/description').text=f'Iceland | 1960 | 5 km/hex | {revision} coastal access | Map only'
    for c,row in zip(doc.findall('MAP/CELL'),a):
        c.set('b','/'+'/'.join(map(str,row)))
    text='<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(doc,encoding='unicode').replace(' />','/>')+'\n'
    verify(doc,before,labels)
    gam=OUT/(STEM+'.gam')
    save_pair(gam,text,sources=inputs,meta_name='Iceland 1960')
    access=verify(ET.parse(gam).getroot(),before,labels)
    if revision=='v03':
        records=audit(gam,previous)
        assert records==audit(gam.with_suffix('.mml'),previous)
        write_csv(OUT,'Labels.csv',['x','y','地名','类别','v02','v03','颜色'],records)
    assert set(rules)==access.normal | access.amphibious_only
    with (OUT/'Iceland 1960 Meta/00 来源清单.csv').open(encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            assert row['字节数'] and not row['状态'].startswith('待核对')
    print('Ports, ordinary, amphibious only, deep, marine shallow, isolated, shared approach:',
          len(ports),len(access.normal),len(access.amphibious_only),len(deep),
          len(shallow & access.ocean),len(shallow-access.ocean),len(blocked & access.normal))
    for i in CUT:
        rows[i].update(land='0',median_m='',relief_m='')
    shared=blocked & access.normal
    limited=access.amphibious_only-blocked
    for i,r in enumerate(rows):
        r['label']=labels.get(i,'')
        r['water']=('深水' if i in deep else '浅水' if i in access.ocean else
                    '封闭水体' if i in shallow else '')
        r['landing']=('普通可登陆' if i in access.normal else
                      '仅两栖' if i in access.amphibious_only else '')
        r['basis']=rules.get(i,'')
        if i in shared:r['basis']+='，与港口共用深水'
        if i in limited:r['basis']+='，邻水受限'
    write_csv(OUT,'Grid.csv',rows[0].keys(),[r.values() for r in rows])
    coords=lambda path:' → '.join(f'{i//H},{i%H}' for i in path)
    write_csv(OUT,'Ports.csv',['港口','x','y','相邻可达深水','至图边深水格数','从港旁至外海的深水路径'],
              [[labels[i][2:],*KEYS[i],len(deep.intersection(N[i])),len(path),coords(path)]
               for i,path in access.routes.items()])
    write_csv(OUT,'Landings.csv',['x','y','地名','登陆条件','判断依据','相邻深水','相邻浅水'],
              [[*KEYS[i],labels.get(i,'')[2:],rows[i]['landing'],rows[i]['basis'],
                coords(sorted(deep.intersection(N[i]))),coords(sorted((access.ocean-deep).intersection(N[i])))]
               for i in sorted(rules)])
    shutil.copy2(D.parent/revision/'README.md',OUT/'README.md')
    values=lambda key:[float(r[key] or 0) for r in rows]
    render(OUT,STEM,W,H,KEYS,a,labels,values('median_m'),N,values('longitude'),values('latitude'),
           coastal=(access,rows))
    return OUT,STEM
