"""Font choice follows the named feature, independent of shore access and ports."""
from pathlib import Path
import hashlib
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
LAKES = {'Thingvallavatn', 'Myvatn', 'Thorisvatn'}


def add_sources(inputs, root):
    for item in sorted(D.iterdir()):
        if item.is_file():
            rel = item.relative_to(root).as_posix()
            inputs.append(dict(path='project/'+rel, local=rel, title='v03 地名规则与核查'))
    screenshot = root/'out/Iceland-v02-labels.png'
    if screenshot.exists():
        if hashlib.sha256(screenshot.read_bytes()).hexdigest() != '0d8f1931178eb1452503075024de426251e6c526a5213181392d23f3fc923abc':
            raise ValueError('Check v02 screenshot')
        inputs.append(dict(path='feedback/Iceland-v02-labels.png',local='out/Iceland-v02-labels.png',
                           title='用户提供的 v02 游戏截图，核对湖名及居民点字体'))


def recolor(label):
    body = label[2:]
    if body in LAKES:
        return '#2'+body
    if label.startswith('#2'):
        return '#0'+body
    return label


def audit(path, previous):
    root = ET.parse(path)
    cells = {item.get('loc'):list(map(int,item.get('b')[1:].split('/')))
             for item in root.findall('MAP/CELL')}
    records = []
    blue = set()
    for place in root.findall('MAP/PLACE'):
        loc = place.get('loc')
        row = cells[loc]
        old = previous[loc]
        label = place.get('name')
        name = label[2:]
        assert old[2:] == name
        # All named water cells in this Iceland edition are lakes.
        if row[10] or row[11]:
            assert name in LAKES and label == '#2'+name
            blue.add(name)
            feature = '湖泊'
        else:
            assert label[:2] in ('#0','#1','#3')
            feature = ('港镇' if row[38]&1 else '居民点' if row[14] or row[15]
                       else '机场' if row[38]&2 else '陆地地标')
        records.append([*loc.split(','),name,feature,old,label,'蓝色' if name in LAKES else '黄色'])
    assert blue == LAKES and len(records) == len(previous) == 63
    assert sum(r[4].startswith('#2') and r[5].startswith('#0') for r in records) == 21
    assert sum(r[4] != r[5] for r in records) == 24
    return records
