"""Modern Beijing west. Extract the two complete district polygons on the frozen Beijing grid."""
from pathlib import Path
from xml.etree import ElementTree as ET
import csv, json, math, pickle, shutil, subprocess, sys, tempfile
import numpy as np
import networkx as nx
import shapely as sh
from PIL import Image
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates
from src import coast
from src.edge_terrain import (HYDRO,ROAD,RAIL,GROUPS,DIRECTIONS,mask,trace_sides,write_terminals,validate,simplify_frame,escarpments)
from src.map_export import save_pair
from src.source_archive import beijing_sources

D=Path(__file__).resolve().parent
ROOT=D.parents[1]
BASE=ROOT/'baseline'
EXTRA=ROOT/'out/WestBJInputs'
OUT=ROOT/'out/BeijingWest-2026-v01'
NAME='Beijing West 2026 2.5km v01'
DISTRICTS={'110109':'门头沟区','110119':'延庆区'}


def prepared():
    with tempfile.TemporaryDirectory(dir=ROOT/'out') as t:
        data=Path(t)/'data'
        shutil.copytree(ROOT/'inputs',data)
        shutil.copyfile(BASE/'Beijing 2.5km.gam',Path(t)/'Beijing 2.5km.gam')
        for script in ('mvt.py','prepare_v2.py'):
            subprocess.run([sys.executable,'-X','utf8',str(ROOT/'src'/script)],cwd=data,check=True,stdout=subprocess.DEVNULL)
        return tuple(pickle.loads((data/'build'/f).read_bytes()) for f in ('v2geo','geo'))


def gcj(lon,lat):
    # Same approximate inverse as prepare_v2, applied to the source polygons, not district centroids.
    x,y=lon-105,lat-35
    sin,pi=np.sin,np.pi
    a=2/3*(20*sin(6*pi*x)+20*sin(2*pi*x))
    b=-100+2*x+3*y+.2*y*y+.1*x*y+.2*np.sqrt(abs(x))+a+2/3*(20*sin(pi*y)+40*sin(pi*y/3)+160*sin(pi*y/12)+320*sin(pi*y/30))
    c=300+x+2*y+.1*x*x+.1*x*y+.1*np.sqrt(abs(x))+a+2/3*(20*sin(pi*x)+40*sin(pi*x/3)+150*sin(pi*x/12)+300*sin(pi*x/30))
    return lon-c/(111320*np.cos(np.radians(lat))),lat-b/111050


def build_map():
    g,data=prepared()
    proj=g['proj']
    raw=json.loads((ROOT/'inputs/bj.json').read_text('utf8'))
    targets={str(f['properties']['adcode']):sh.transform(sh.geometry.shape(f['geometry']),
             lambda x,y:proj.transform(*gcj(x,y)),interleaved=False).buffer(0)
             for f in raw['features'] if str(f['properties']['adcode']) in DISTRICTS}
    assert targets.keys()==DISTRICTS.keys()
    corners=np.arange(6)*np.pi/3
    polygons=sh.polygons(g['pts'][:,None,:]+2.5/math.sqrt(3)*np.stack((np.cos(corners),np.sin(corners)),axis=1))
    parts={k:np.flatnonzero(sh.intersects(polygons,v)) for k,v in targets.items()}
    subset=np.unique(np.concatenate(list(parts.values())))
    xs,ys=np.array(g['keys'])[subset].T
    print(xs.min(),xs.max(),ys.min(),ys.max(),[(k,len(v)) for k,v in parts.items()])
    doc=ET.parse(BASE/'Beijing 2.5km v2.gam').getroot()
    full=[list(map(int,c.get('b')[1:].split('/'))) for c in doc.findall('MAP/CELL')]
    W,H,y0=52,50,11
    keys=[divmod(i,H) for i in range(W*H)]
    source=[x*g['H']+y+y0 for x,y in keys]
    assert set(subset)<=set(source)
    for poly in targets.values():
        assert poly.difference(sh.union_all(sh.set_precision(polygons[source],.00001))).area<1.e-5
    pts=g['pts'][source]
    altitude=g['altitude'][source]
    zone=[g['dists'][str(g['zone'][k])] for k in source]
    nb=coast.neighbors(W,H)
    a=[full[i].copy() for i in source]
    ll=proj.transform(*pts.T,direction='INVERSE')
    print('bounds',[(min(r),max(r)) for r in ll])
    def xy(x,y):
        return proj.transform(x*360/1024-180,np.degrees(np.arctan(np.sinh(np.pi*(1-y/512)))))
    def lines():
        for layer in ('waterway','transportation'):
            for kind,n,line in data[layer]:
                if kind=='secondary':continue
                group=HYDRO if layer=='waterway' else RAIL if kind=='rail' else ROAD
                yield group,n or kind,sh.transform(line,xy,interleaved=False)
    votes=trace_sides(pts,2.5,nb,lines())
    inherited={}
    for i,near in enumerate(nb):
        for d,j in enumerate(near):
            if j>=0:continue
            for k in (5,6,7,8,12,14,15,27,28):
                if a[i][k]:a[i][k]=(a[i][k]&~(1<<d)) or 64
            a[i][43]&=~(1<<d)
            for group in GROUPS:
                if mask(a[i],group)>>d&1:inherited.setdefault((i,group),set()).add(d)
    # Restore two motorway continuations along the old west edge, before selecting exits.
    for y in (17,39):
        i=y
        assert 'motorway' in votes[ROAD,i,3]
        for u,d in ((i,3),(i+1,0)):
            a[u][32 if a[u][32] else 31]|=1<<d
    # A blind parallel spur from the Beijing v2 clip, beyond the actual trunk exit.
    assert (ROAD,32,5) in votes
    a[31][31]=a[31][32]=0
    for k in ROAD:a[32][k]&=~1
    # The railway passes the shore of Yanqi Lake inside the coarse water hex.
    # Bypass that hex by its landward edge and use the next actual rail cell beyond the frame.
    station=51*H+22
    assert (RAIL,station,0) in votes and a[station-1][10] and full[source[station]+g['H']-1][33]
    inherited[station,RAIL]={1}
    votes[RAIL,station,1]={'雁栖湖岸铁路绕水接图外轨道':1.0}
    # Move the crowded south interchange inwards. Keep the two distinct motorway crossings.
    def join(u,v,connect):
        for i,j in ((u,v),(v,u)):
            k=32 if not a[i][31] else 31
            bit=1<<nb[i].index(j)
            if connect:a[i][k]|=bit
            else:a[i][k]&=~bit
    left,right=47*H+49,48*H+49
    join(left,right,False)
    for i,j in [(left-H-1,left-1),(left-1,right-1),(right-1,right+H-1)]:
        join(i,j,True)
    terminals=write_terminals(a,nb,votes,inherited)
    simplify_frame(a,nb,terminals)
    for (i,group),(d,kind,n) in list(terminals.items()):
        if kind=='出图' and (i,group) not in inherited and mask(a[i],group).bit_count()>2:
            for slot in group:a[i][slot]&=~(1<<d)
            del terminals[i,group]
    validate(a,nb,terminals)
    natural={(23,49):'丁家洼河',(41,0):'天河',(51,16):'沙河'}
    for i,near in enumerate(nb):
        if -1 in near:
            for group in GROUPS:
                m=mask(a[i],group)
                assert m.bit_count() in (0,2) or (group==HYDRO and m.bit_count()==1 and keys[i] in natural),(keys[i],group,m)
    from collections import Counter
    print('terminals',Counter((k[1][0],t[1]) for k,t in terminals.items()))
    tiles=np.vstack([np.hstack([np.asarray(Image.open(EXTRA/f'{x}-{y}.png'),dtype=float) for x in range(1680,1689)]) for y in range(768,778)])
    dem=tiles[:,:,0]*256+tiles[:,:,1]+tiles[:,:,2]/256-32768
    def sample(xy):
        x,y=proj.transform(*xy.T,direction='INVERSE')
        r=((1-np.arcsinh(np.tan(np.radians(y)))/np.pi)*1024-768)*256-.5
        c=((x+180)/360*2048-1680)*256-.5
        assert 0<min(r)<=max(r)<dem.shape[0]-1 and 0<min(c)<=max(c)<dem.shape[1]-1,(min(r),max(r),min(c),max(c))
        return map_coordinates(dem,[r,c],order=1)
    cliffs=escarpments(a,nb,pts,2.5,sample)
    print('cliffs',Counter((k,zone[i]) for i,d,j,k,*_ in cliffs),cliffs[:5])
    validate(a,nb,terminals)
    # Retain named canals where the source supports the entire through segment.
    for i,v in enumerate(a):
        if not v[22]:continue
        evidence=[votes.get((HYDRO,i,d),{}) for d in range(6) if v[22]>>d&1]
        if all(s and all(n.endswith(('渠','运河')) for n in s) for s in evidence):
            v[24],v[22]=v[22],0
    print('canal',sum(bool(v[24]) for v in a),'cliffs',len(cliffs))
    # Recover the source label category independently of its old prefix.
    labels={}
    chinese={}
    with (BASE/'北京地名索引 v2.csv').open(encoding='utf-8-sig') as f:
        for r in list(csv.reader(f))[1:]:
            x,y=int(r[0]),int(r[1])-y0
            if not(0<=x<W and 0<=y<H):continue
            i=x*H+y
            raw=r[3]
            s=r[4][2:]
            wet=raw.endswith('水库')
            if raw=='城子' and zone[i]=='门头沟区':
                s='Mentougou'
            prefix='#2' if wet else '#1' if s=='BEIJING' else '#0' if r[4][:2]=='#0' or s in ('Mentougou','Yanqing','Yanchi','Zhaitang','Badaling Airport','Huairou','Kangzhuang') else '#3'
            labels[i]=prefix+s
            chinese[i]=('门头沟（城子）' if s=='Mentougou' else raw)
            assert wet==bool(a[i][10]),(raw,keys[i])
            if r[7]=='地名':assert (a[i][14] or a[i][15]) and not a[i][6]
    for x,y,cn,en in [(51,21,'雁栖湖','Yanqi Lake')]:
        i=x*H+y
        assert a[i][10] and i not in labels
        labels[i]='#2'+en
        chinese[i]=cn
    for i,v in enumerate(a):
        assert all(0<=k<=254 for k in v)
        assert not (v[5] and v[6]) and not ((v[14] or v[15]) and v[6])
        assert bool(v[41]&8)==(not g['inside'][source[i]])
        assert not v[38]&16
        for d,j in enumerate(nb[i]):
            for k in (5,6,8,12,14,15,27,28,43):
                assert bool(v[k]>>d&1)==(j>=0 and bool(a[j][k]>>((d+3)%6)&1))
    for group in GROUPS:
        graph=nx.Graph([(i,j) for i,v in enumerate(a) for d,j in enumerate(nb[i]) if j>i and mask(v,group)>>d&1])
        if group==HYDRO:assert nx.is_forest(graph)
        parent=nx.Graph([(i,j) for i,k in enumerate(source) for d,j in enumerate(nb[i]) if j>i and mask(full[k],group)>>d&1])
        for component in nx.connected_components(parent):
            remaining=sorted(component.intersection(graph))
            if remaining:assert all(nx.has_path(graph,remaining[0],i) for i in remaining)
        print('network',group[0],graph.number_of_edges(),list(map(len,nx.connected_components(graph))))
    doc.find('HEADER').set('name',NAME)
    doc.find('HEADER/description').text='Mentougou and Yanqing | Beijing 2026 | 2.5 km per hex | Map only. Exclusion Zone 1 outside Beijing. See credits in Meta.'
    doc.find('CALENDAR').set('startYear','2026')
    m=doc.find('MAP')
    m.clear()
    m.attrib.update(version='100',offsetx='0',offsety='0',minx='0',miny='0',maxx=str(W-1),maxy=str(H-1))
    def loc(i):return '%d,%d'%keys[i]
    for i,v in enumerate(a):
        ET.SubElement(m,'CELL',loc=loc(i),b='/'+'/'.join(map(str,v)))
    for k,(i,s) in enumerate(sorted(labels.items()),1):
        assert s.isascii() and len(s)<=24
        ET.SubElement(m,'PLACE',ID=str(k),loc=loc(i),name=s)
    ET.indent(doc,space='\t')
    text='<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(doc,encoding='unicode').replace(' />','/>')+'\n'
    sources=beijing_sources()
    for row in sources:
        p=row['local']
        if p=='inputs/bj.json' or p.startswith('inputs/build/1'):
            code='110000' if p=='inputs/bj.json' else Path(p).stem
            row['url']=f'https://geo.datav.aliyun.com/areas_v3/bound/{code}_full.json'
        row['title']='北京冻结地理输入与来源说明'
    for f in [BASE/'Beijing 2.5km v2.gam',BASE/'北京地名索引 v2.csv',
              ROOT/'reference/terrain/地形分析/地图编码说明.md',ROOT/'reference/terrain/地形分析/第二轮核验.md',
              ROOT/'requirements.txt',ROOT/'atlas.py',*[ROOT/'src'/s for s in ('coast.py','mvt.py','prepare_v2.py','edge_terrain.py','map_export.py','source_archive.py')],
              *sorted(f for f in D.iterdir() if f.is_file())]:
        rel=f.relative_to(ROOT).as_posix()
        sources.append(dict(path=rel,local=rel,title='北京 v2 母图、格边规则及复算程序'))
    for x in range(1680,1689):
        for y in range(768,778):
            rel=f'out/WestBJInputs/{x}-{y}.png'
            sources.append(dict(path=rel,local=rel,title='AWS Terrarium z11 断崖剖面',url=f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/11/{x}/{y}.png'))
    for path,url in [('tests/test_edge_terrain.py',''),('out/HispaniolaInputs/HT.zip','https://download.geonames.org/export/dump/HT.zip'),
                     ('out/Hispaniola-1962-v01/Hispaniola 1962 5km v01.mml',''),
                     ('releases/Germany-1985/Germany 1985 15km.gam','')]:
        if (ROOT/path).is_file():
            sources.append(dict(path='regression/'+Path(path).name,local=path,url=url,title='独立回归测试，非本图地理输入'))
    for f in ['mouth.png','README.md','regression.txt']:
        if (EXTRA/f).is_file():
            rel='out/WestBJInputs/'+f
            sources.append(dict(path=rel,local=rel,title='用户河口截图' if f.endswith('png') else '复核与设计说明'))
    OUT.mkdir(parents=True,exist_ok=True)
    gam=OUT/(NAME+'.gam')
    mml=save_pair(gam,text,sources=sources,meta_name='Beijing West 2026')
    for path in (gam,mml):
        root=ET.parse(path).getroot()
        if path==gam:
            assert root.find('ENVIRONMENT').get('scale')=='0' and root.find('CALENDAR').get('startYear')=='2026'
        else:assert [el.tag for el in root]==['MAP']
        cells=root.findall('MAP/CELL')
        assert [c.get('loc') for c in cells]==[loc(i) for i in range(W*H)]
        read=[list(map(int,c.get('b')[1:].split('/'))) for c in cells]
        assert read==a
        validate(read,nb,terminals)
        assert [(c.get('loc'),c.get('name')) for c in root.findall('MAP/PLACE')]==[(loc(i),s) for i,s in sorted(labels.items())]
    def table(file,header,rows):
        with (OUT/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            wr=csv.writer(f)
            wr.writerow(header.split())
            wr.writerows(rows)
    table('Labels','格 区县 原名 游戏地名 字色',[(loc(i),zone[i],chinese[i],s,'蓝' if s.startswith('#2') else '黄') for i,s in sorted(labels.items())])
    table('Grid','X Y 母图X 母图Y 经度 纬度 区县 均高 地名 断崖 大断崖 水道 公路 铁路 边界 受限区1',
          [(*p,*g['keys'][source[i]],round(ll[0][i],6),round(ll[1][i],6),zone[i],round(altitude[i]),labels.get(i,''),a[i][19],a[i][20],
            *[mask(a[i],k) for k in GROUPS],a[i][43],int(bool(a[i][41]&8))) for i,p in enumerate(keys)])
    table('Cliffs','高侧格 区县 朝向 低侧格 级别 400米落差m 两侧高差m',[(loc(i),zone[i],DIRECTIONS[d],loc(j),'大断崖' if k==20 else '断崖',s,h) for i,d,j,k,s,h in cliffs])
    table('Terminals','格 类型 判定 指向 方向位 相邻格 依据',
          [(loc(i),['水道','公路','铁路'][GROUPS.index(group)],kind,DIRECTIONS[d],1<<d,'图外' if nb[i][d]<0 else loc(nb[i][d]),n)
           for (i,group),(d,kind,n) in sorted(terminals.items())]+[(loc(x*H+y),'水道','源线止于本格','','','',n) for (x,y),n in natural.items()])
    table('Coverage','区 面积平方公里 相交格数 包含格数 图外面积平方公里',[(DISTRICTS[k],round(poly.area,3),len(parts[k]),len(set(source)&set(parts[k])),0) for k,poly in targets.items()])
    if (EXTRA/'README.md').is_file():shutil.copyfile(EXTRA/'README.md',OUT/'README.md')
    if (D/'preview.py').is_file():
        from .preview import render
        render(OUT,NAME,W,H,keys,nb,a,zone,altitude,labels,chinese,terminals,cliffs)
    return OUT,NAME
