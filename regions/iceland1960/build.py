"""Iceland 1960. All projected distances in km, north up."""
from pathlib import Path
import csv, hashlib, json, sys, shutil
from xml.etree import ElementTree as ET
import networkx as nx
import numpy as np
import shapely as shp
from PIL import Image
from pyproj import Transformer
from scipy.spatial import cKDTree
from fetch import base, urls

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
sys.path.insert(1, str(ROOT/'src'))
from map_export import save_pair

out = ROOT/'out/Iceland-1960'
out.mkdir(exist_ok=True,parents=True)
name = 'Iceland 1960 5km'
hashes = json.loads((D/'sha256.json').read_text())
for f in urls:
    if not (base/f).is_file() or hashlib.sha256((base/f).read_bytes()).hexdigest()!=hashes[f]:
        raise ValueError('Missing or changed source: '+f+' (see README.md)')

W,H = 139,85
keys = [(x,y) for x in range(W) for y in range(H)]
p = np.array([((x-69)*5*np.sqrt(3)/2, (40-y+x%2*.5)*5) for x,y in keys])
grid = cKDTree(p)
proj = Transformer.from_crs(4326,'+proj=aeqd +lat_0=65 +lon_0=-19 +ellps=WGS84 +units=km',always_xy=True)
def xy(w,n):
    return np.array(proj.transform(-float(w),float(n)))
def to_geo(points):
    return proj.transform(*points.T,direction='INVERSE')
lon,lat = to_geo(p)
def adjacent(x,y):
    t=y-x%2
    return [i*H+j if 0<=i<W and 0<=j<H else -1 for i,j in
            ((x,y-1),(x+1,t),(x+1,t+1),(x,y+1),(x-1,t+1),(x-1,t))]
N=[adjacent(*k) for k in keys]
a=np.zeros((len(p),48),dtype=int)
def features(file):
    g=shp.from_geojson((base/(file+'.geojson')).read_bytes())
    box=shp.box(-25,63,-13,67)
    parts=[piece for f in g.geoms for piece in shp.get_parts(f) if piece.intersects(box)]
    shape=shp.union_all(parts)
    shp.prepare(shape)
    return shape
coast=features('land')
ice=shp.contains_xy(features('glaciated_areas'),lon,lat)
land=shp.contains_xy(coast,lon,lat)
# Terrarium tiles at z7. Sample a hexagon around each centre.
tiles=np.vstack([np.hstack([np.asarray(Image.open(base/f'{x}-{y}.png'),dtype=float)
                           for x in range(55,60)]) for y in range(31,35)])
dem=tiles[:,:,0]*256+tiles[:,:,1]+tiles[:,:,2]/256-32768
def elevation(offset):
    x,y=to_geo(p+offset)
    col=((64*(1+x/180)-55)*256).astype(int)
    row=((64*(1-np.arcsinh(np.tan(np.radians(y)))/np.pi)-31)*256).astype(int)
    return dem[row.clip(0,1023),col.clip(0,1279)]
samples=np.array([elevation((i,j)) for i in range(-2,3) for j in range(-2,3)
                  if np.hypot(i,j)<=2.55])
height=np.median(samples,axis=0).clip(min=0)
relief=np.ptp(samples.clip(min=0),axis=0)
def rows(file):
    for line in (D/file).read_text('utf-8-sig').splitlines():
        if line.strip() and not line.startswith('#'): yield line.split()
places=list(rows('places.txt'))
for label,w,n,kind in places:
    if 'I' in kind: land[grid.query(xy(w,n))[1]]=True
# Remove spurious specks except the two selected islands.
for i in np.where(land)[0]:
    if not any(j>=0 and land[j] for j in N[i]) and min(np.linalg.norm(p[i]-xy(w,n)) for _,w,n,k in places if 'I' in k)>3:
        land[i]=False
lakes={}
for label,w,n,count in [('Thingvallavatn',21.15,64.183,4),('Myvatn',16.985,65.60,2),
                        ('Thorisvatn',18.87,64.24,3)]:
    ids=grid.query(xy(w,n),count)[1]
    land[ids]=False
    lakes[label]=int(ids[0])
ice &= land
ids=np.where(land)[0]
assert np.all((lon[ids]>-25)&(lon[ids]<-13)&(lat[ids]>63)&(lat[ids]<67))
offshore=cKDTree(p[ids]).query(p)[0]
a[~land & (offshore<=10.01),10]=63
a[~land & (offshore>10.01),11]=63
def mask(i,pred):
    return sum(1<<d for d,j in enumerate(N[i]) if j>=0 and pred(j))
for i in range(len(p)):
    for field in [10,11]:
        if not a[i,11] and not a[i,field]:
            m=mask(i,lambda j:a[j,field])
            if m:a[i,field+25]=(63^m) or 64
for i in ids:
    h,r=height[i],relief[i]
    if ice[i]: a[i,38]|=64
    if h>1250 or (h>700 and r>580): a[i,7]=1
    elif r>320 or h>850: a[i,6]=1
    elif r>125: a[i,5]=1
    elif h>400: a[i,4]=1
    elif h<100 and lat[i]<63.95 and -18.7<lon[i]<-16.25: a[i,2]=1
labels={v:'#3'+k for k,v in lakes.items()}
index={}
for label,w,n,kind in places:
    candidates=ids
    if 'P' in kind:
        candidates=[i for i in ids if any(a[j,10] for j in N[i])]
    if kind=='G': candidates=np.where(ice)[0]
    delta,i=min((np.linalg.norm(p[i]-xy(w,n)),i) for i in candidates if i not in labels)
    if delta>4: print(label,'snap km',round(delta,1))
    assert delta<10,(label,delta)
    labels[i]=('#1' if label=='REYKJAVIK' else '#2' if 'U' in kind else '#3')+label.replace('_',' ')
    index[label]=int(i)
    if 'U' in kind or 'A' in kind: a[i,1:8]=0
    if 'U' in kind:a[i,14]=1
    if 'P' in kind:a[i,38]|=1
    if 'A' in kind:a[i,38]|=2
    if 'M' in kind:a[i,38]|=4
for field in [2,4,5,6,7,14]:
    for i in np.where(a[:,field])[0]:
        a[i,field]=mask(i,lambda j:a[j,field]) or 64

G=nx.Graph()
for i in ids:
    for j in N[i]:
        if j>=0 and land[j] and not (ice[i] or ice[j]):
            G.add_edge(int(i),int(j))
main=max(nx.connected_components(G),key=len)
points=np.array(sorted(main))
tree=cKDTree(p[points])
def locate(token):
    if token in index: return index[token]
    return int(points[tree.query(xy(*token.split(',')))[1]])
for mode,field in [('R',31),('F',22)]:
    network=nx.Graph()
    for kind,*stops in rows('routes.txt'):
        if kind!=mode:continue
        for start,end in zip(stops,stops[1:]):
            u,v=locate(start),locate(end)
            def cost(i,j,data):
                slope=abs(height[i]-height[j])/320 if mode=='R' else 0
                return (1+slope)*(.5 if network.has_edge(i,j) else 1)
            path=nx.shortest_path(G,u,v,weight=cost)
            assert len(path)<np.linalg.norm(p[u]-p[v])/5*2+6,(start,end,len(path))
            nx.add_path(network,path)
    # Remove tiny polygons from snapping. Preserve long road loops.
    for ring in sorted(nx.cycle_basis(network),key=len):
        if mode=='F' or len(ring)<9:
            for i,j in nx.utils.pairwise(ring+[ring[0]]):
                if network.has_edge(i,j):
                    network.remove_edge(i,j)
                    if nx.has_path(network,i,j):break
                    network.add_edge(i,j)
    if mode=='F': assert nx.is_forest(network)
    else:
        assert nx.has_path(network,index['REYKJAVIK'],index['Hofn'])
        assert nx.has_path(network,index['REYKJAVIK'],index['Vik'])
        assert not any(-17.55<lon[i]<-16.15 and lat[i]<64.1 for i in network)
    for i,j in network.edges:
        a[i,field]|=1<<N[i].index(j)
        a[j,field]|=1<<N[j].index(i)
    print(mode,network.number_of_edges(),'edges',nx.number_connected_components(network),'components')
for i,near in enumerate(N):
    for d,j in enumerate(near):
        for f in (2,4,5,6,7,14,22,31):
            assert bool(a[i,f]&(1<<d))==(j>=0 and bool(a[j,f]&(1<<((d+3)%6))))
assert not a[~land][:,[14,22,31,38]].any()
assert (np.count_nonzero(a[:,[2,4,5,6,7,10,11,14]],axis=1)<=1).all()
assert all(n.isascii() and len(n)<=24 for n in labels.values())
assert 4500<len(ids)<5000 and 400<ice.sum()<650
print(len(ids),'land',ice.sum(),'ice',len(labels),'labels')
doc=ET.parse(ROOT/'inputs/blank.gam').getroot()
doc.find('HEADER').set('name',name)
doc.find('HEADER/description').text='Iceland | 1960 | 5 km/hex | Map only'
doc.find('CALENDAR').set('startYear','1960')
doc.find('ENVIRONMENT').set('scale','1')
m=doc.find('MAP')
m.clear()
m.attrib.update(version='100',offsetx='0',offsety='0',minx='0',miny='0',maxx=str(W-1),maxy=str(H-1))
for (x,y),v in zip(keys,a):
    ET.SubElement(m,'CELL',loc=f'{x},{y}',b='/'+'/'.join(map(str,v)))
for k,(i,s) in enumerate(sorted(labels.items()),1):
    x,y=keys[i]
    ET.SubElement(m,'PLACE',ID=str(k),loc=f'{x},{y}',name=s)
ET.indent(doc,space='\t')
text='<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(doc,encoding='unicode').replace(' />','/>')+'\n'
sources=[]
for f,url in urls.items():
    title=('AWS Terrarium 海拔与起伏' if f.endswith('.png') else
           'Natural Earth 海岸、冰盖及水系对照' if f.endswith('.geojson') else
           'GeoNames CC BY 4.0 地名和坐标' if f=='IS.zip' else
           '1959 年干线、聚落与水系' if f=='1959.jpg' else
           '冰岛公路局桥梁与路网史' if f.startswith(('roads','bridges')) else '机场历史')
    sources.append(dict(path='data/'+f,url=url,local=(base/f).relative_to(ROOT).as_posix(),title=title))
for f in [ROOT/'inputs/blank.gam',ROOT/'atlas.py',ROOT/'requirements.txt',ROOT/'src/map_export.py',
          ROOT/'src/source_archive.py',ROOT/'reference/terrain/地形分析/地图编码说明.md',
          *sorted(f for f in D.iterdir() if f.is_file())]:
    rel=f.relative_to(ROOT).as_posix()
    sources.append(dict(path='project/'+rel,local=rel,title='地图构建与复算'))
save_pair(out/(name+'.gam'),text,sources=sources,meta_name='Iceland 1960')
with (out/'Grid.csv').open('w',encoding='utf-8-sig',newline='') as stream:
    writer=csv.writer(stream)
    writer.writerow(['x','y','longitude','latitude','land','median_m','relief_m','label','flags','road','river'])
    for i,(x,y) in enumerate(keys):
        writer.writerow([x,y,round(lon[i],6),round(lat[i],6),int(land[i]),round(height[i]) if land[i] else '',
                         round(relief[i]) if land[i] else '',labels.get(i,''),a[i,38],a[i,31],a[i,22]])
shutil.copyfile(D/'README.md',out/'README.md')
from preview import render
render(out,name,W,H,keys,a,labels,height,N,lon,lat)
