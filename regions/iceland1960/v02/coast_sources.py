from pathlib import Path
from urllib.request import Request, urlopen
import hashlib, json

D=Path(__file__).resolve().parent
cache=D.parents[2]/'out/IcelandCoast'
sources={
    'habitats.html.txt': ('https://www.natt.is/en/flora-funga/habitat-types/coastal-habitat-types','冰岛海岸生境、坡度与波浪暴露'),
    'south.html.txt': ('https://www.vegagerdin.is/en/the-transportation-system/sailing-and-harbour-matters/harbours/landeyjahofn','南部海岸波浪与泥沙限制，仅参考自然条件'),
    'coasts.pdf': ('https://www.vliz.be/imisdocs/publications/31791.pdf','冰岛海岸类型的区域差异'),
    'west.pdf': ('https://nsv.is/wp-content/uploads/2021/11/Code-of-Conduct-and-safety-around-Breidafjo%CC%88rdur-Bay.pdf','西部布雷扎湾浅滩和岛屿')
}
def fetch():
    cache.mkdir(exist_ok=True,parents=True)
    path=D/'coast_sha256.json'
    hashes=json.loads(path.read_text()) if path.exists() else {}
    for name,(url,_) in sources.items():
        dest=cache/name
        if dest.exists():continue
        try:
            b=urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=35).read()
            if not (b.startswith(b'%PDF') if name.endswith('.pdf') else b'<html' in b.lower()):raise ValueError('format')
            if name in hashes and hashlib.sha256(b).hexdigest()!=hashes[name]:raise ValueError('source changed')
            dest.write_bytes(b)
            print(name,len(b),flush=True)
        except Exception as e:print(name,e,flush=True)
