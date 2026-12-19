import sys,os,json,math
from pathlib import Path
from map_export import save_pair
from math import *
def tile(lon,lat,z):
 return ((lon+180)/360*2**z,(1-asinh(tan(radians(lat)))/pi)/2*2**z)
import csv,re
dists={str(f['properties']['adcode']):f['properties']['name'] for f in json.load(open('bj.json',encoding='utf8'))['features']}
coords={}
for l in open('gh0',encoding='utf8',errors='ignore'):
 if '{"北京' in l:coords.update(json.loads(l.strip().rstrip(',')))
def short(n):return re.sub(r'(街道办事处|街道|地区办事处|地区|镇|乡)$','',n)
towns=[(c,dists[d],n,coords.get('北京'+dists[d][:-1]+short(n))) for c,n,d,*_ in csv.reader(open('gh1',encoding='utf8')) if c.startswith('11')]
import pickle
data=pickle.load(open("build/geo","rb"))
def ll(x,y):return (x*360/1024-180,degrees(atan(sinh(pi*(1-y/512)))))
osm=[(n,ll(g.x,g.y)) for t,n,g in data['place'] if g.geom_type=='Point' and n]
s=' '.join(re.sub('<[^>]+>',' ',open('admin.html',encoding='utf8').read()).split())
official={c:n for n,c in re.findall(r'([\u4e00-\u9fff]+)\s*[*＊]?\s*(110\d{6})',s)}
import numpy as np,shapely as sh
from shapely.geometry import Polygon,Point,shape
def transform(f,g):return sh.transform(g,lambda x,y:np.array([f(a,b) for a,b in zip(x,y)]).T,interleaved=False)
from pyproj import Transformer
from scipy.spatial import cKDTree
from collections import Counter,defaultdict
def gcj(lon,lat):
 x,y=lon-105,lat-35
 a=2/3*(20*sin(6*pi*x)+20*sin(2*pi*x))
 b=-100+2*x+3*y+.2*y*y+.1*x*y+.2*sqrt(abs(x))+a+2/3*(20*sin(pi*y)+40*sin(pi*y/3)+160*sin(pi*y/12)+320*sin(pi*y/30))
 c=300+x+2*y+.1*x*x+.1*x*y+.1*sqrt(abs(x))+a+2/3*(20*sin(pi*x)+40*sin(pi*x/3)+150*sin(pi*x/12)+300*sin(pi*x/30))
 return lon-c/(111320*cos(radians(lat))),lat-b/111050
proj=Transformer.from_crs(4326,'+proj=aeqd +lat_0=40.25 +lon_0=116.45 +ellps=WGS84 +units=km',always_xy=True)
def xy(lon,lat):return proj.transform(*gcj(lon,lat))
ds={str(f['properties']['adcode']):transform(xy,shape(f['geometry'])).buffer(0) for f in json.load(open('bj.json',encoding='utf8'))['features']}
city=sh.union_all(list(ds.values())).buffer(.02).buffer(-.02)
xmin,ymin,xmax,ymax=city.bounds
dx=2.5*sqrt(3)/2
W,H=ceil((xmax-xmin)/dx)+4,ceil((ymax-ymin)/2.5)+5
X=(xmax+xmin-(W-1)*dx)/2
Y=(ymax+ymin+(H-1.5)*2.5)/2
keys=[(i,j) for i in range(W) for j in range(H)]
pts=np.array([(X+dx*i,Y-2.5*(j-.5*(i%2))) for i,j in keys])
hexes=sh.polygons(pts[:,None,:]+2.5/sqrt(3)*np.array([(cos(d*pi/3),sin(d*pi/3)) for d in range(6)]))
active=sh.intersects(hexes,city)
idx=np.flatnonzero(active)
tree=cKDTree(pts)
print(W,H,city.area,city.bounds,len(idx))
alt={'六里桥':'丰台卢沟桥六里桥','宛平':'丰台宛平城','成寿寺':'丰台东铁匠营成寿寺','石榴庄':'丰台南苑石榴庄','看丹':'丰台新村看丹','五里店':'丰台卢沟桥五里店第一','青塔':'丰台卢沟桥青塔西里','新镇':'房山新','九棵树':'通州梨园九棵树','杨庄':'通州永顺杨庄村','潞邑':'通州永顺潞邑','于家务回族':'通州于家务','长哨营满族':'怀柔长哨营','喇叭沟门满族':'怀柔喇叭沟门'}
est={'前门街道':(116.402,39.893),'东四街道':(116.429,39.930),'椿树街道':(116.381,39.894),'月坛街道':(116.343,39.913),'新村街道':(116.300,39.844),'东风街道':(115.951,39.733),'西潞街道':(116.132,39.740),'旺泉街道':(116.633,40.130),'光明街道':(116.664,40.134),'儒林街道':(115.969,40.463),'百泉街道':(115.970,40.443),'香水园街道':(115.986,40.465),'向阳街道':(115.964,39.740),'滨河街道':(117.113,40.143),'新镇街道':(116.046,39.738),'花乡街道':(116.314,39.832),'玉泉营街道':(116.344,39.843),'潞源街道':(116.720,39.910),'通运街道':(116.685,39.913),'文景街道':(116.654,39.868),'临河里街道':(116.691,39.877)}
locs=[]
for code,n in sorted(official.items()):
 d=dists[code[:6]]
 old,p=next((a,p) for c,dd,a,p in towns if c==code or n==a=='首都机场街道')
 method='地名坐标库'
 if n in est:p=est[n];method='街道概位'
 if not p and short(old) in alt:p=coords['北京'+alt[short(old)]];method='原地名或社区近似'
 q=[a for s,a in osm if s==n and ds[code[:6]].distance(Point(proj.transform(*a)))<1]
 if q:p=q[0];method='OSM'
 if not p:raise ValueError(n)
 pos=proj.transform(*p) if method=='OSM' else xy(*p)
 
 if ds[code[:6]].distance(Point(pos))>.3:print('outside',d,n,p,round(ds[code[:6]].distance(Point(pos)),1))
 locs.append([code,d,n,method,pos])
print(Counter(v[3] for v in locs))
groups=defaultdict(list)
for c,d,n,m,pos in locs:groups[tree.query(pos)[1]].append(n)
print(len(groups),[v for v in groups.values() if len(v)>3])
from PIL import Image
from scipy.ndimage import map_coordinates
def toxy(x,y):
 return proj.transform(x*360/1024-180,np.degrees(np.arctan(np.sinh(np.pi*(1-y/512)))))
def gc(g):return sh.transform(g,toxy,interleaved=False)
def parts(g):
 if hasattr(g,'geoms'):
  for a in g.geoms:yield from parts(a)
 else:yield g
def maskpoly(rows,threshold):
 gg=[g for row in rows for g in parts(gc(row)) if g.geom_type=='Polygon' and g.area>.015]
 grid=sh.STRtree(gg)
 a,b=grid.query(hexes,predicate='intersects')
 frac=np.bincount(a,weights=sh.area(sh.intersection(hexes[a],np.array(gg)[b])),minlength=len(keys))/5.413
 return frac>threshold
def cover(k,t,th):return maskpoly([g for typ,n,g in data[k] if typ in t],th)
lakes=cover('water',['lake','pond'],.32)&active
urban=cover('landuse',['residential','industrial','commercial'],.22)
forest=cover('landcover',['wood'],.27)
farm=cover('landcover',['farmland'],.2)
wet=cover('landcover',['wetland'],.3)
dem=np.zeros((1024,1024))
for p in Path('tiles').glob('9-*'):
 _,i,j=map(int,p.name.split('-'));i=(i-420)*256;j=(j-191)*256
 rgb=np.array(Image.open(p),float)
 dem[j:j+256,i:i+256]=rgb[:,:,0]*256+rgb[:,:,1]+rgb[:,:,2]/256-32768
u,v=np.mgrid[-1.4:1.41:.2,-1.4:1.41:.2];s=(abs(v)<=1.25)&(abs(u)*sqrt(3)+abs(v)<=2.5)
lon,lat=proj.transform(pts[:,0,None]+u[s],pts[:,1,None]+v[s],direction='INVERSE')
heights=map_coordinates(dem,[((1-np.arcsinh(np.tan(np.radians(lat)))/pi)*256-191)*256-.5,((lon+180)/360*512-420)*256-.5],order=1)
altitude=heights.mean(1);relief=np.ptp(heights,axis=1)
print('elev',np.percentile(altitude[active],[0,25,50,75,100]),np.percentile(relief[active],[0,25,50,75,100]))
def adjacent(i):
 x,y=keys[i];t=y-x%2
 return [u*H+v if 0<=u<W and 0<=v<H else -1 for u,v in [(x,y-1),(x+1,t),(x+1,t+1),(x,y+1),(x-1,t+1),(x-1,t)]]
nb=[adjacent(i) for i in range(len(keys))]
net=defaultdict(set)
def trace(g,kind):
 for line in parts(g):
  if line.geom_type!='LineString' or line.length<.03:continue
  route=tree.query(sh.get_coordinates(sh.segmentize(line,.28)))[1]
  for a,b in zip(route,route[1:]):
   if a==b or not(active[a] and active[b]) or b not in nb[a]:continue
   net[kind].add(tuple(sorted((int(a),int(b)))))
for t,n,g in data['transportation']:
 if t=='secondary':continue
 trace(gc(g),33 if t=='rail' else 32 if t in ['motorway','trunk'] else 31)
for t,n,g in data['waterway']:
 trace(gc(g),23 if n in ('永定河','潮白河','北运河','拒马河','白河','潮河') else 22)
for k in list(net):net[k]={e for e in net[k] if not any(lakes[list(e)])}
a=np.zeros((len(keys),48),int)
a[~active,38]=16
a[lakes,10]=63
land=active&~lakes
def setlayer(i,sel):a[land&sel,i]=64
def nodes(k):return set(i for e in net[k] for i in e)
hi=nodes(32);major=nodes(23)
for k in [22,23,31,32,33]:
 for p,q in net[k]:
  for i,j in [(p,q),(q,p)]:
   slot=k
   if k==31 and i in hi:slot=32
   if k==22 and i in major:slot=23
   a[i,slot]|=1<<nb[i].index(j)

cityloc=xy(116.3975,39.9087)
def dist(pos):return np.linalg.norm(pts-pos,axis=1)
center=dist(cityloc)
majorurban=(center<9)|((center<14)&urban)
urban|=(center<13.5)&(relief<100)
for f in json.load(open('bj.json',encoding='utf8'))['features']:
 pos=xy(*f['properties']['center'])
 urban|=dist(pos)<3.7
 majorurban|=dist(pos)<1.9
for code,d,n,m,pos in locs:
 i=tree.query(pos)[1]
 if n.endswith('街道'):urban[i]=True
 elif relief[i]<95:urban[i]=True
urban|=majorurban
mount=(relief>=295)&~urban
hill=(relief>=105)&~mount&~urban
setlayer(6,mount);setlayer(5,hill)
setlayer(15,majorurban);setlayer(14,urban&~majorurban)
setlayer(27,forest&~mount&~urban&~wet)
setlayer(28,~forest&hill&~urban&~wet)
setlayer(8,wet&~urban&~mount&~hill)
setlayer(12,~urban&~forest&~mount&~hill&~wet&(farm|(altitude<120)))
for i in idx:
 for k in [5,6,8,12,14,15,27,28]:
  if a[i,k]:a[i,k]=sum(1<<q for q,j in enumerate(nb[i]) if j>=0 and a[j,k]) or 64
 if land[i]:
  m=sum(1<<q for q,j in enumerate(nb[i]) if j>=0 and lakes[j])
  if m:a[i,35]=(63^m) or 64
 for q,j in enumerate(nb[i]):
  if j>=0 and not active[j]:
   a[i,43]|=1<<q;a[j,43]|=1<<((q+3)%6)
airports={}
for t,n,g in data['aerodrome_label']:
 if n not in ['北京首都国际机场','北京大兴国际机场','北京八达岭机场','密云机场 (穆家峪)']:continue
 i=tree.query(gc(g).centroid.coords[0])[1]
 if land[i]:a[i,38]|=2;airports[i]=n.split(' ')[0]
print('layers',[(j,int(np.count_nonzero(a[:,j]))) for j in range(48) if a[:,j].any()],airports)
from xml.etree import ElementTree as ET
from xml.sax.saxutils import quoteattr
import io
names=defaultdict(list);label={};audit=[]
def resolve(i,row):
 c,d,n,m,pos=row
 nn=n[:-2] if n.endswith('街道') else n
 joined='·'.join(names[i]+[nn])
 if land[i] and len(joined.encode('utf8'))<=29:
  names[i].append(nn)
  lon,lat=proj.transform(*pos,direction='INVERSE')
  audit.append([c,d,n,*keys[i],round(lon,6),round(lat,6),m,round(math.dist(pts[i],pos),3)])
  return True
 return False
for row in sorted(locs,key=lambda r:r[2].endswith('街道')):
 if not any(resolve(int(i),row) for i in tree.query(row[-1],k=16)[1]):raise ValueError(row)
for i,ls in names.items():label[i]='#3'+'·'.join(ls)
def landmark(pos,title,eligible):
 for i in tree.query(pos,k=12)[1]:
  if i not in label and eligible[i] and math.dist(pos,pts[i])<3.1:
   label[int(i)]=title;break
capital=tree.query(cityloc)[1]
label[capital]='#1北京·'+label[capital][2:]
for i,n in airports.items():
 if i not in label:label[i]='#3'+n.replace('北京','').replace('国际','') 
for lon,lat,n in [(116.978,40.535,'密云水库'),(115.79,40.425,'官厅水库'),(116.624,40.344,'怀柔水库'),(117.31,40.19,'金海湖'),(116.264,40.266,'十三陵水库')]:landmark(proj.transform(lon,lat),'#2'+n,lakes)
for lon,lat,n in [(115.455,40.032,'东灵山'),(115.567,39.835,'百花山'),(116.69,40.735,'云蒙山'),(116.016,40.357,'八达岭'),(116.55,40.43,'慕田峪'),(117.233,40.68,'司马台')]:
 landmark(proj.transform(lon,lat),'#3'+n,land)
print('places',len(label),len(names),'max drift',sorted(audit,key=lambda r:-r[-1])[:4], 'bj',[(keys[k],v) for k,v in label.items() if v.startswith(('#1','#2'))])
template=Path(r'blank.gam').read_text(encoding='utf-8-sig')
head,tail=template.split('<MAP ',1);tail=tail.split('</MAP>',1)[1]
head=head.replace('name="New Scenario"','name="Beijing 2.5km"').replace('scale="4"','scale="0"')
head=re.sub('<description>.*?</description>','<description>Beijing | 2.5 km per hex | Map template. OpenStreetMap contributors, OpenFreeMap, OpenMapTiles, AWS Terrain Tiles, DataV. See map notes.</description>',head,flags=re.S)
lines=[f'<MAP version="100" offsetx="0" offsety="0" minx="0" miny="0" maxx="{W-1}" maxy="{H-1}">']
for (i,j),v in zip(keys,a):lines.append(f'\t\t<CELL loc="{i},{j}" b="/'+ '/'.join(map(str,v))+'"/>')
for z,(k,n) in enumerate(sorted(label.items()),1):
 i,j=keys[k];lines.append(f'\t\t<PLACE ID="{z}" loc="{i},{j}" name={quoteattr(n)}/>')
text=head+'\n'.join(lines)+'\n\t</MAP>'+tail
gam=Path('Beijing 2.5km.gam')
root=ET.fromstring(text)
assert root.find('ENVIRONMENT').get('scale')=='0'
assert len(root.findall('MAP/CELL'))==W*H and len(audit)==len(official)==343
assert len({r[0] for r in audit})==343
assert not np.any((a[:,31]>0)&(a[:,32]>0))
for i in range(len(keys)):
 for k,kk in [(22,23),(31,32),(33,33),(43,43)]:
  for q,j in enumerate(nb[i]):
   if (a[i,k]|a[i,kk])&(1<<q):assert j>=0 and (a[j,k]|a[j,kk])&(1<<((q+3)%6))
assert city.difference(sh.union_all(sh.set_precision(hexes[idx],.00001))).area<.01
from source_archive import beijing_sources
save_pair(gam, text, sources=beijing_sources())
with open('北京乡镇街道索引.csv','w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['行政区划代码','区','名称','格X','格Y','参考经度WGS84','参考纬度WGS84','定位依据','距格心km','游戏内地名'])
 for row in sorted(audit):w.writerow(row+[label[row[3]*H+row[4]][2:]])
print('net',[(k,len(v)) for k,v in net.items()],'town drift',max(r[-1] for r in audit if not r[2].endswith('街道')))
pickle.dump((pts,keys,a,idx,net,label,audit,altitude),open('build/view','wb'))

