import sys,os,json,math
from pathlib import Path
from math import *
def tile(lon,lat,z):
 return (lon+180)/360*2**z,(1-asinh(tan(radians(lat)))/pi)/2*2**z
import requests,concurrent.futures as cf
os.makedirs('tiles',exist_ok=True)
def get(job):
 z,x,y,u=job
 p=Path(f'tiles/{z}-{x}-{y}')
 if p.exists():return
 for _ in range(3):
  try:
   r=requests.get(u.format(z=z,x=x,y=y),timeout=30)
   if r.ok and len(r.content)>100:
    p.write_bytes(r.content);return
  except Exception:pass
 print('fail',z,x,y,flush=True)
jobs=[]
for z,u in [(9,'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'),(10,json.load(open('free'))['tiles'][0])]:
 l,t=tile(115.38,41.09,z);r,b=tile(117.56,39.4,z)
 jobs.extend((z,x,y,u) for x in range(int(l),int(r)+1) for y in range(int(t),int(b)+1))
print(len(jobs),flush=True)
with cf.ThreadPoolExecutor(6) as ex:list(ex.map(get,jobs))


