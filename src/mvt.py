import sys,os,json,math
from pathlib import Path
from math import *
def tile(lon,lat,z):
 return ((lon+180)/360*2**z,(1-asinh(tan(radians(lat)))/pi)/2*2**z)
import mapbox_vector_tile as m,pickle
from collections import defaultdict,Counter
from shapely.geometry import shape,box
from shapely.affinity import affine_transform
out=defaultdict(list)
for p in sorted(Path('tiles').glob('10-*')):
 z,x,y=map(int,p.name.split('-'))
 layers=m.decode(p.read_bytes(),default_options={'y_coord_down':True})
 for key in ['place','transportation','waterway','water','landcover','landuse','aerodrome_label']:
  if key not in layers: continue
  E=layers[key]['extent']
  for f in layers[key]['features']:
   pr=f['properties']; t=pr.get('class','')
   if key=='transportation' and t not in ['motorway','trunk','primary','secondary','rail']:continue
   if key=='landuse' and t not in ['residential','industrial','commercial']:continue
   g=shape(f['geometry'])
   if not g.is_valid:g=g.buffer(0)
   g=g.intersection(box(0,0,E,E))
   if g.is_empty:continue
   g=affine_transform(g,[1/E,0,0,1/E,x,y])
   out[key].append((t,pr.get('name:zh') or pr.get('name') or '',g))
pickle.dump(out,open('build/geo','wb'))
for k,v in out.items():print(k,Counter(t for t,n,g in v))

