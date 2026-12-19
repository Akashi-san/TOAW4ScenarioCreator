import sys,os,json,math
from pathlib import Path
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
inside=active.copy()
active=np.ones(len(keys),bool)
idx=np.arange(len(keys))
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

from xml.etree import ElementTree as ET
root=ET.parse('../Beijing 2.5km.gam').getroot()
old=np.array([list(map(int,e.get('b')[1:].split('/'))) for e in root.findall('MAP/CELL')])
assert np.all((old[:,38]&16==0)==inside)
oldnames={int(u)*H+int(v):e.get('name') for e in root.findall('MAP/PLACE') for u,v in [e.get('loc').split(',')]}
cityloc=xy(116.3975,39.9087)
center=np.linalg.norm(pts-cityloc,axis=1)
# County polygons, snapped independently on each side of the frozen municipal edge.
outside={}
for fn in sorted(Path('build').glob('1?????.json')):
 for f in json.load(open(fn,encoding='utf8'))['features']:
  poly=transform(xy,shape(f['geometry'])).buffer(0)
  if poly.intersects(sh.box(-96,-98,96,98)):
   code=str(f['properties']['adcode'])
   outside[code]=poly;dists[code]=f['properties']['name']
zone=np.zeros(len(keys),int)
for polygons,sel in [(ds,inside),(outside,~inside)]:
 ix=idx[sel]
 best=np.zeros(len(ix))
 for code,poly in polygons.items():
  match=np.flatnonzero(sh.intersects(hexes[ix],poly))
  if len(match):
   area=sh.area(sh.intersection(hexes[ix[match]],poly))
   wins=area>best[match];loc=match[wins]
   zone[ix[loc]]=int(code);best[loc]=area[wins]
 for i in ix[best==0]:
  zone[i]=int(min(polygons,key=lambda k:polygons[k].distance(Point(pts[i]))))
print('districts',len(set(zone)),[dists[str(k)] for k in sorted(set(zone)) if k>=120000])
# Using the source routes to score duplicate and adjacent tracks.
edges={k:Counter() for k in [22,23,31,32,33]}
def trace(g,kind):
 for line in parts(g):
  if line.geom_type!='LineString' or line.length<.03:continue
  pp=sh.get_coordinates(sh.segmentize(line,.22))
  dd,route=tree.query(pp)
  for k in np.flatnonzero(route[:-1]!=route[1:]):
   i,j=int(route[k]),int(route[k+1])
   if i not in nb[j] or lakes[i] or lakes[j] or max(dd[k:k+2])>1.47:continue
   a,b=sorted((i,j))
   vec=pp[min(len(pp)-1,k+5)]-pp[max(k-4,0)]
   straight=abs(vec@(pts[j]-pts[i]))/(2.5*max(.001,np.linalg.norm(vec)))
   edges[kind][a,b]+=round(1+straight*3,4)
for t,n,g in data['transportation']:
 if t!='secondary':trace(gc(g),33 if t=='rail' else 32 if t in ['motorway','trunk'] else 31)
for t,n,g in data['waterway']:
 trace(gc(g),23 if n in ('永定河','潮白河','北运河','拒马河','白河','潮河') else 22)
ext=[]
for t,n,g in data['place']:
 if t not in ('city','town') or not n or g.geom_type!='Point':continue
 p=gc(g);d,i=tree.query((p.x,p.y))
 if d<1.45 and not inside[i] and not lakes[i]:
  ext.append((int(i),n,t))
ext.sort(key=lambda r:(r[2],r[0]))
print('outside towns',len(ext),[n for i,n,t in ext if t=='city'])
print('edges',[(k,len(v)) for k,v in edges.items()])
save=['inside','old','oldnames','zone','dists','edges','ext','center','pts','keys','lakes','urban','forest','farm','wet','altitude','relief','nb','W','H','proj']
pickle.dump({k:globals()[k] for k in save},open('build/v2geo','wb'))

