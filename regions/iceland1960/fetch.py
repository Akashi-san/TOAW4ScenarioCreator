from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen,Request
import json, hashlib
base=Path(__file__).resolve().parents[2]/'out/IcelandInputs'
urls={f'{x}-{y}.png':f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/7/{x}/{y}.png' for x in range(55,60) for y in range(31,35)}
urls['1959.jpg']='https://www.mapsland.com/maps/europe/iceland/large-detailed-administrative-divisions-map-of-iceland-with-roads-and-cities-1959.jpg'
for layer in ['land','glaciated_areas','lakes','rivers_lake_centerlines']:
    urls[layer+'.geojson']='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_'+layer+'.geojson'
urls.update({
 'roads.html.txt':'https://www.vegagerdin.is/en/about-us/operation/history',
 'bridges.html.txt':'https://www.vegagerdin.is/vegagerdin/starfsemi/frettir/hringnum-lokad-50-ar-fra-opnun-hringvegar',
 'akureyri.html.txt':'https://en.wikipedia.org/wiki/Akureyri_Airport',
 'IS.zip':'https://download.geonames.org/export/dump/IS.zip',
 'egilsstadir.html.txt':'https://en.wikipedia.org/wiki/Egilssta%C3%B0ir_Airport',
 'airports.pdf':'https://www.innanlandsflugvellir.is/media/1/atonskyrsla.pdf'})
hashes=json.loads(Path(__file__).with_name('sha256.json').read_text())
def fetch(item):
    n,u=item
    dest=base/n
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest()==hashes[n]:return
    if dest.exists():raise ValueError('Local input changed: '+n)
    try:
        b=urlopen(Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read()
        assert (n.endswith('.txt') and b'<html' in b.lower()) or b.startswith((b'\x89PNG',b'\xff\xd8',b'{',b'%PDF',b'PK'))
        if hashlib.sha256(b).hexdigest()!=hashes[n]: raise ValueError('Source changed. Review before updating hash.')
        dest.write_bytes(b)
        print(n,len(b),flush=True)
    except Exception as e:print(n,e,flush=True)
def main():
    base.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(6) as pool:list(pool.map(fetch,urls.items()))
