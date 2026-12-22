"""Hispaniola 1962. Geography in km. Local map inputs are kept under out/."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import csv, json, hashlib, math, re, shutil
import networkx as nx
import numpy as np
from PIL import Image
from pyproj import Transformer
import shapely as shp
from src import coast
from src.map_export import save_pair

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
base = ROOT/'out/HispaniolaInputs'
out = ROOT/'out/Hispaniola-1962-v01'
name = 'Hispaniola 1962 5km v01'
W,H = 163,77

def rows(f):
    for line in (base/f).read_text('utf-8-sig').splitlines():
        if line.strip() and not line.startswith('#'):
            yield line.split()

def build_map():
    out.mkdir(parents=True,exist_ok=True)
    keys = [divmod(i,H) for i in range(W*H)]
    nb = coast.neighbors(W,H)
    p = np.array([((x-81)*5*math.sqrt(3)/2,(38-y+.5*(x%2))*5) for x,y in keys])
    proj = Transformer.from_crs(4326,'+proj=aeqd +lat_0=18.90 +lon_0=-71.42 +ellps=WGS84 +units=km',always_xy=True)
    def xy(w,n):
        return np.array(proj.transform(-float(w),float(n)))
    def geo(points):
        return proj.transform(*points.T,direction='INVERSE')
    lon,lat = geo(p)
    def nearest(pt,allowed):
        return min(allowed,key=lambda i:((p[i,0]-pt[0])**2+(p[i,1]-pt[1])**2,i))
    world = shp.from_geojson((base/'land.geojson').read_bytes())
    parts = [g for f in world.geoms for g in shp.get_parts(f) if -74.6<g.centroid.x<-68.1 and 17.38<g.centroid.y<20.14]
    shape = shp.union_all(parts)
    shp.prepare(shape)
    land = set(map(int,np.flatnonzero(shp.contains_xy(shape,lon,lat))))
    assert 3480<len(land)<3750,len(land)
    # Preserve selected smaller islands at 5 km resolution.
    for x,y in [(73.65,18.07),(68.71,18.155),(71.51,17.60),(68.997,18.36),(72.75,20.055)]:
        land.add(nearest(xy(x,y),range(len(keys))))
    land.add(nearest(xy(73.63,18.07),range(len(keys))))
    water_names = {}
    for title,x,y,rx,ry,angle in [('Lago Enriquillo',71.58,18.49,15.8,5.0,-7),
                                  ('Etang Saumatre',72.0,18.586,11.8,3.6,-31),
                                  ('Lac de Peligre',71.94,18.904,6.5,2.2,-9),
                                  ('Laguna de Oviedo',71.37,17.79,3.5,2.5,45)]:
        c,s=math.cos(math.radians(angle)),math.sin(math.radians(angle))
        dx,dy=(p-xy(x,y)).T
        ids=set(map(int,np.flatnonzero(((dx*c+dy*s)/rx)**2+((dy*c-dx*s)/ry)**2<1)))
        if not ids: ids={nearest(xy(x,y),land)}
        if title=='Laguna de Oviedo':
            ids={nearest(xy(x,y),[j for j in land if set(nb[j])<=land])}
        land-=ids
        water_names[nearest(xy(x,y),ids)]='#2'+title
    sea=set(range(W*H))-land
    rim={i for i in sea if -1 in nb[i]}
    ocean=set(coast.flood(nb,sea,rim))
    print('lakes',[(t,keys[i],i in ocean) for i,t in water_names.items()])
    assert not ocean.intersection(water_names)
    shore={i for i in land if ocean.intersection(nb[i])}
    for t,w,n in [('ATLANTIC OCEAN',70.5,20.32),('CARIBBEAN SEA',73.14,17.62),('Gulf of Gonave',73.64,19.25),
                  ('Windward Passage',74.38,19.72),('Mona Passage',68.21,18.95),('Samana Bay',69.48,19.14),
                  ('Bay of Ocoa',70.63,18.28),('Gonave Channel',72.85,18.63),('Tortue Channel',72.85,20.00)]:
        water_names[nearest(xy(w,n),ocean)]='#2'+t
    haiti=shp.from_geojson((base/'border.json').read_bytes())
    shp.prepare(haiti)
    west=shp.contains_xy(haiti,lon,lat)
    nation={i:'HT' if lon[i]<-72.06 or (lon[i]<-71.60 and west[i]) else 'DO' for i in land}
    # Use the mouth of the Massacre and the Pedernales as endpoints even at differing shoreline resolutions.
    for i in land:
        if lat[i]>19.61 and lon[i]<-71.765: nation[i]='HT'
        if lat[i]<18.13 and lon[i]<-71.758: nation[i]='HT'
    for i in sorted(land):
        if all(nation.get(j)!=nation[i] for j in nb[i]) and land.intersection(nb[i]):
            nation[i]=nation[min(land.intersection(nb[i]))]
    tiles = np.vstack([np.hstack([np.asarray(Image.open(base/f'{x}-{y}.png'),dtype=float) for x in range(37,40)]) for y in range(56,58)])
    dem=tiles[:,:,0]*256+tiles[:,:,1]+tiles[:,:,2]/256-32768
    def sample(offset):
        x,y=geo(p+offset)
        col=((64*(1+x/180)-37)*256).astype(int)
        row=((64*(1-np.arcsinh(np.tan(np.radians(y)))/np.pi)-56)*256).astype(int)
        assert all(0<=row[i]<512 and 0<=col[i]<768 for i in land)
        return dem[row.clip(0,511),col.clip(0,767)]
    samples=np.array([sample((i,j)) for i in range(-2,3) for j in range(-2,3) if np.hypot(i,j)<=2.55])
    height=np.median(samples,axis=0).clip(min=0)
    relief=np.ptp(samples.clip(min=0),axis=0)
    a=[[0]*48 for _ in keys]
    def edge(i,j,k):
        a[i][k]|=1<<nb[i].index(j)
        a[j][k]|=1<<nb[j].index(i)
    # The frontier skirts Etang Saumatre. Keep the national boundary continuous at the shore.
    territory={**nation,**{i:('HT' if lon[i]<-71.86 else 'DO') for i in sea-ocean}}
    boundary=nx.Graph()
    for i in sorted(territory):
        x,y=keys[i]
        for k,j in enumerate(nb[i]):
            if j>i and j in territory and territory[i]!=territory[j]:
                edge(i,j,43)
                def vertex(t):
                    return (3*x+round(2*math.cos(t*math.pi/3)),2*y-x%2+round(2*math.sin(t*math.pi/3)/math.sqrt(3)))
                boundary.add_edge(vertex(k-2),vertex(k-1))
    assert nx.is_tree(boundary) and max(dict(boundary.degree).values())==2
    G=nx.Graph()
    G.add_nodes_from(sorted(land))
    for i in sorted(land):
        for j in nb[i]:
            if j>i and j in land:
                G.add_edge(i,j)
    main=max(nx.connected_components(G),key=len)
    print('land',len(land),'islands',[(len(c),round(lon[min(c)],2),round(lat[min(c)],2)) for c in nx.connected_components(G) if c!=main])
    labels=water_names.copy()
    index={}
    kinds={}
    points={}
    normalize=lambda t:re.sub('[^a-z]','',t.lower().replace('St-','Saint-'))
    for row in rows('places.txt'):
        if len(row)==1:
            country=row[0]
            names={}
            with ZipFile(base/(country+'.zip')) as z:
                for line in z.read(country+'.txt').decode().splitlines():
                    f=line.split('\t')
                    if f[6]=='P': names.setdefault(normalize(f[2]),[]).append((float(f[5]),float(f[4]),f[0]))
            continue
        token,x,y,kind=row
        target=xy(x,y)
        candidates=[(np.linalg.norm(target-xy(-w,n)),w,n,g) for w,n,g in names.get(normalize(token),[])]
        gid=''
        if candidates and min(candidates)[0]<4 and 'F' not in kind:
            _,w,n,gid=min(candidates)
            target=xy(-w,n)
        allowed=land if token=='Anse-a-Galets' else main
        if 'P' in kind or 'C' in kind: allowed=allowed&shore
        i=nearest(target,[j for j in allowed if j not in labels and nation[j]==country])
        dist=round(float(np.linalg.norm(target-p[i])),2)
        if dist>4:print(token,keys[i],dist)
        assert dist<10,(token,dist)
        labels[i]=('#1' if 'T' in kind else '#0' if 'M' in kind else '#3')+token.replace('_',' ')
        index[token]=i
        kinds[i]=kind
        points[i]=(gid,dist)
        if 'F' not in kind: a[i][15 if 'T' in kind else 14]=1
        if 'P' in kind: a[i][38]|=1
        if 'A' in kind: a[i][38]|=2
    for i in sorted(land):
        v=a[i]
        if v[15] and any(j in land and a[j][14] for j in nb[i]): v[14]=1
        if v[14] or v[15] or v[38]: continue
        h,r=height[i],relief[i]
        x,y=-lon[i],lat[i]
        if h>1750 or (r>920 and h>1100): v[7]=1
        elif h>1000 or r>440: v[6]=1
        elif r>145 or h>470: v[5]=1
        dry=(71.1<x<71.9 and y<18.63) or (x>72.95 and y>19.55) or (71.15<x<71.75 and y>19.58) or (70.4<x<71 and y<18.5)
        if dry and not any(v[5:8]): v[1]=1
        elif h<35 and r<145 and ((69.63<x<69.95 and 19.08<y<19.27) or (72.66<x<72.82 and 19.16<y<19.32) or (71.59<x<71.75 and y>19.77)): v[8]=1
        elif h>1450 and r<900: v[26]=1
        elif not dry and ((h>420 and x<71.65) or (x>73.8 and h>520) or (69.32<x<69.84 and 18.96<y<19.15)): v[27]=1
        elif not dry and h<300 and r<115 and ((x<69.6 and y<18.71) or (19.14<y<19.65 and 69.85<x<71.20) or (72.46<x<72.75 and 19.09<y<19.35) or (72.1<x<72.35 and 18.51<y<18.67) or (73.55<x<73.85 and y<18.33)): v[12]=1
    area=(1,5,6,7,8,12,14,15,26,27)
    for i in sorted(land):
        for k in area:
            if a[i][k]: a[i][k]=sum(1<<d for d,j in enumerate(nb[i]) if j in land and a[j][k]) or 64
    ports={i for i in land if a[i][38]&1}
    # Keep restricted shores behind shallows. Prefer approaches exposing only low shores.
    hard={i for i in shore-ports if height[i]>80 or relief[i]>225 or a[i][8] or
          (-69.95<lon[i]<-68.35 and lat[i]>18.78) or (lon[i]<-73 and lat[i]<18.38)}
    banks={i for i in ocean if (-70.03<lon[i]<-69.56 and 19.05<lat[i]<19.24)
           or (-72.95<lon[i]<-72.65 and 19.12<lat[i]<19.34) or (-71.76<lon[i]<-71.52 and 19.72<lat[i]<19.92)}
    # Open only port approaches, minimize incidental access to steep, reef and wetland shores.
    deep=set(coast.flood(nb,{j for j in ocean-banks if not shore.intersection(nb[j])},rim))
    lanes=nx.Graph()
    for i in sorted(ocean):
        for j in nb[i]:
            if j>i and j in ocean:lanes.add_edge(i,j)
    for port in sorted(ports):
        def penalty(i,j,data):
            return 1 if j in deep else (1+10*(j in banks)+80*len((shore-ports).intersection(nb[j]))+180*len(hard.intersection(nb[j])))
        dist,paths=nx.multi_source_dijkstra(lanes,sorted(deep),weight=penalty)
        target=min(ocean.intersection(nb[port]),key=lambda j:(dist[j],j))
        deep.update(paths[target])
    shallow=sea-deep
    coast.shorelines(nb,a,shallow,deep)
    def resolve(s):
        return index[s] if s in index else nearest(xy(*s.split(',')),main)
    routes=[(kind,stops) for kind,*stops in rows('routes.txt')]
    graphs={}
    high=set()
    terminals={}
    for field,modes in [(31,'HRX'),(33,'L'),(22,'F')]:
        net=graphs[field]=nx.Graph()
        for mode in modes:
            for kind,stops in routes:
                if kind!=mode:continue
                pts=list(map(resolve,stops))
                for k in [0,-1]: terminals.setdefault((field,pts[k]),[]).append(stops[k])
                for u,v in zip(pts,pts[1:]):
                    if u==v:continue
                    cross=nation[u]!=nation[v]
                    if field!=22: assert cross==(mode=='X'),(stops,keys[u],keys[v])
                    def cost(i,j,data):
                        border=nation[i]!=nation[j]
                        if border and not cross: return None
                        slope=abs(height[i]-height[j])/(210 if field==33 else 340)
                        if field==22: slope=max(0,height[j]-height[i])/70+height[j]/1400
                        return (1+slope)*(.63 if net.has_edge(i,j) else 1)+(10 if border else 0)
                    path=nx.shortest_path(G,u,v,weight=cost)
                    assert len(path)<np.linalg.norm(p[u]-p[v])/5*2+6,(stops,len(path))
                    if mode=='H': high.update(path)
                    for i,j in nx.utils.pairwise(path):
                        if field==22 and not net.has_edge(i,j) and i in net and j in net and nx.has_path(net,i,j): continue
                        net.add_edge(i,j)
        # Prune short loops while keeping all named stops connected.
        for i,j in list(net.edges):
            if net.degree(i)<2 or net.degree(j)<2:continue
            net.remove_edge(i,j)
            if j not in nx.single_source_shortest_path_length(net,i,cutoff=10 if field==31 else 14):
                net.add_edge(i,j)
        if field==31:
            while True:
                tips=[i for i in net if net.degree(i)==1 and i not in kinds]
                if not tips: break
                net.remove_nodes_from(tips)
        for i,j in net.edges:
            a[i][32 if field==31 and i in high else field]|=1<<nb[i].index(j)
            a[j][32 if field==31 and j in high else field]|=1<<nb[j].index(i)
        print(field,net.number_of_edges(),'components',nx.number_connected_components(net),'cross',[(keys[i],keys[j]) for i,j in net.edges if nation[i]!=nation[j]])
    print('off road',[(keys[i],labels[i]) for i in kinds if i not in graphs[31]])
    access=coast.inspect(nb,shallow,deep,ports,rim)
    print('ordinary',len(access.normal),'amphibious',len(access.amphibious_only),'hard',[(keys[i],round(height[i]),round(relief[i])) for i in hard&access.normal])
    assert nx.is_connected(graphs[31]) and nx.is_forest(graphs[22])
    assert all(i in labels for i in graphs[31] if graphs[31].degree(i)==1)
    assert sum(nation[i]!=nation[j] for i,j in graphs[31].edges)==3
    assert all(nation[i]==nation[j] for i,j in graphs[33].edges)
    assert all(p in graphs[31] for p in ports)
    assert len(set(labels.values()))==len(labels)
    for i,v in enumerate(a):
        for fields in [(1,5,6,7,8,10,11),(12,26,27),(31,32),(5,6,7,14),(5,6,7,15)]:
            assert sum(bool(v[k]) for k in fields)<=1,(keys[i],fields,v)
        if i in sea: assert not any(v[k] for k in (*area,22,31,32,33,38))
        for d,j in enumerate(nb[i]):
            for k in (*area,22,31,33,43):
                mask=lambda b:(b[31]|b[32]) if k==31 else b[k]
                assert bool(mask(v)&(1<<d))==(j>=0 and bool(mask(a[j])&(1<<((d+3)%6))))
            assert bool(v[43]&(1<<d))==(i in territory and j in territory and territory[i]!=territory[j])
    doc=ET.parse(ROOT/'inputs/blank.gam').getroot()
    doc.find('HEADER').set('name',name)
    doc.find('HEADER/description').text='Hispaniola | Haiti and Dominican Republic | 1962 | 5 km/hex | Map only'
    doc.find('CALENDAR').set('startYear','1962')
    doc.find('ENVIRONMENT').set('scale','1')
    m=doc.find('MAP')
    m.clear()
    m.attrib.update(version='100',offsetx='0',offsety='0',minx='0',miny='0',maxx=str(W-1),maxy=str(H-1))
    def loc(i):return '%d,%d'%keys[i]
    for i,v in enumerate(a):
        ET.SubElement(m,'CELL',loc=loc(i),b='/'+'/'.join(map(str,v)))
    for k,(i,s) in enumerate(sorted(labels.items()),1):
        assert s.isascii() and len(s)<=24,(s,len(s))
        ET.SubElement(m,'PLACE',ID=str(k),loc=loc(i),name=s)
    ET.indent(doc,space='\t')
    text='<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(doc,encoding='unicode').replace(' />','/>')+'\n'
    sources=[]
    for f,(url,title) in json.loads((base/'sources.json').read_text('utf8')).items():
        src=base/f
        assert src.stat().st_size
        sources.append(dict(path='data/'+f,url=url,title=title,local=src.relative_to(ROOT).as_posix()))
    for src in [ROOT/'inputs/blank.gam',ROOT/'atlas.py',ROOT/'requirements.txt',ROOT/'src/map_export.py',
                ROOT/'src/source_archive.py',ROOT/'src/coast.py',ROOT/'reference/terrain/地形分析/地图编码说明.md',
                *sorted(f for f in D.iterdir() if f.is_file())]:
        rel=src.relative_to(ROOT).as_posix()
        sources.append(dict(path='project/'+rel,local=rel,title='构建程序与编码依据'))
    gam=out/(name+'.gam')
    mml=save_pair(gam,text,sources=sources,meta_name='Hispaniola 1962')
    for path in (gam,mml):
        root=ET.parse(path).getroot()
        if path==gam:
            assert root.find('CALENDAR').get('startYear')=='1962' and root.find('ENVIRONMENT').get('scale')=='1'
        else: assert [e.tag for e in root]==['MAP']
        cells=root.findall('MAP/CELL')
        assert [c.get('loc') for c in cells]==[loc(i) for i in range(W*H)]
        read=[list(map(int,c.get('b')[1:].split('/'))) for c in cells]
        assert read==a
        assert [(e.get('loc'),e.get('name')) for e in root.findall('MAP/PLACE')]==[(loc(i),s) for i,s in sorted(labels.items())]
        assert all(s.startswith('#2')==(i in sea) for i,s in labels.items())
        access=coast.inspect(nb,{i for i,b in enumerate(read) if b[10]},{i for i,b in enumerate(read) if b[11]},
                             {i for i,b in enumerate(read) if b[38]&1},rim)
        assert access.deep==deep and access.ocean==ocean and access.normal|access.amphibious_only==shore
        assert set(access.routes)==ports and not any(deep.intersection(nb[i]) for i in access.amphibious_only)
    def table(file,head,lines):
        with (out/(file+'.csv')).open('w',encoding='utf-8-sig',newline='') as stream:
            w=csv.writer(stream)
            w.writerow(head.split())
            w.writerows(lines)
    def coords(seq):return ' '.join(loc(i) for i in seq)
    def neighbors(i,S):return coords(j for j in nb[i] if j in S)
    def group(i):
        if i in ports:return '港口'
        if i in access.normal:return '共用深水'
        if i in shore:return '仅两栖'
        if i in deep:return '外海深水'
        if i in ocean:return '沿岸浅水'
        return '内水' if i in sea else '内陆'
    table('Grid','x y lon lat 国家 分类 高程中位m 起伏m 地名 公路 高级公路 铁路 河流 国界 标志',
        [(*k,round(lon[i],6),round(lat[i],6),nation.get(i,''),group(i),round(height[i]) if i in land else '',
          round(relief[i]) if i in land else '',labels.get(i,''),*[a[i][f] for f in (31,32,33,22,43,38)]) for i,k in enumerate(keys)])
    table('Labels','格 国家 地名 编码 颜色 GeoNamesID 偏移km 锚地 机场',
        [(loc(i),nation.get(i,''),s[2:],s,'蓝' if i in sea else '黄',*points.get(i,('','')),a[i][38]&1,(a[i][38]&2)//2) for i,s in sorted(labels.items())])
    table('Ports','港口 国家 格 相邻可达深水 至图边路径格数 深水航道 共用航道普通岸格',
        [(labels[i][2:],nation[i],loc(i),neighbors(i,deep),len(path),coords(path),
          coords(sorted({j for k in path for j in nb[k] if j in access.normal-ports}))) for i,path in access.routes.items()])
    table('Landings','格 国家 地名 实际通行 陡岸滩涂等限制候选 可达深水 可达浅水',
        [(loc(i),nation[i],labels.get(i,'')[2:],group(i),int(i in hard),neighbors(i,deep),neighbors(i,ocean-deep)) for i in sorted(shore)])
    table('Networks','类型 分网 格 地名 方向数 邻格 端点或过境',
        [(k,n,loc(i),labels.get(i,'')[2:],g.degree(i),coords(sorted(g[i])),
          '过境' if any(nation[i]!=nation[j] for j in g[i]) else '端点' if g.degree(i)==1 else '')
         for k,g in graphs.items() for n,comp in enumerate(nx.connected_components(g),1) for i in sorted(comp)])
    print('border edges',sum(v[43].bit_count() for v in a)//2,'GeoNames',sum(bool(g) for g,_ in points.values()),'inland',len(sea-ocean))
    if (base/'README.md').is_file():shutil.copyfile(base/'README.md',out/'README.md')
    if (D/'preview.py').is_file():
        from .preview import render
        render(out,name,W,H,keys,nb,a,labels,access,nation,group,height,lon,lat)
    return out,name
