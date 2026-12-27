"""Build the local test series. Every invocation needs a new output directory."""
import argparse, csv, hashlib, json
from pathlib import Path
from xml.etree import ElementTree as ET
from . import sce
from .map_export import save_pair

SHELL = Path('out/Lab1224/Event Lab L.sce')
FIX = Path('out/SCE-v12/Cedar Plain 1943 5km v01/Cedar Plain.gam')
ROOT = Path('out/Hamburg')

def table(path,head,rows):
    with path.open('x',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow(head.split())
        w.writerows(rows)

def check_counter_ids(doc, image):
    for force in doc.findall('OOB/FORCE'):
        side = int(force.get('ID')) - 1
        for unit in force.findall('FORMATION/UNIT'):
            slot = side * 10000 + int(unit.get('ID')) - 1
            packed, = sce.read(image, sce.UNIT + slot * 500 + 408, 1)
            if divmod(packed, 128) != (int(unit.get('COLOR')), sce.icon(unit)):
                raise ValueError(f'Counter color or icon mismatch in slot {slot}')


def check_dispositions(doc, image):
    """Compare every formation objective and deployment with the compiled slots."""
    from .scenario_rules import FLAGS
    for side, force in enumerate(doc.findall('OOB/FORCE')):
        flag = FLAGS[force.get('NAME')]
        if int(force.get('flag')) != flag or sce.read(image, sce.FORCE+64*side+60, 1) != (flag,):
            raise ValueError('Force flag mismatch')
        for form in force.findall('FORMATION'):
            off = sce.FORM + 6140*(side*2000+int(form.get('ID'))-1)
            if sce.read(image,off+164)[0] != sce.ORDERS.index(form.get('ORDERS')):
                raise ValueError(f'Order mismatch: {form.get("NAME")}')
            for track in form.findall('OBJECTIVES'):
                base = off + 176 + 12*99*(int(track.get('TRACK'))-1)
                for j, node in enumerate(track):
                    xy = int(node.get('X')), int(node.get('Y'))
                    if sce.read(image, base+12*j, 2) != xy:
                        raise ValueError(f'Objective mismatch: {form.get("NAME")}/{j+1}')
            for unit in form.findall('UNIT'):
                slot = sce.UNIT + 500*(side*10000+int(unit.get('ID'))-1)
                packed_name = bytes(image[slot:slot+20]).split(b'\0',1)[0].decode('cp1252')
                if packed_name != unit.get('NAME'):
                    raise ValueError(f'Unit name mismatch: {unit.get("NAME")}')
                expected = tuple(int(unit.get(k, 999)) for k in ('X','Y','STATUS','GOINGTOX','GOINGTOY'))
                if sce.read(image, slot+444, 3) + sce.read(image, slot+460, 2) != expected:
                    raise ValueError(f'Deployment mismatch: {unit.get("NAME")}')


def source_files(extras):
    items=[SHELL,FIX,Path('src/sce.py'),Path('src/sce_icons.py'),Path('src/north.py'),
           Path('src/map_export.py'),Path('src/source_archive.py'),Path('atlas.py'),*extras]
    regional = any(p.name == 'north_region.py' for p in extras)
    if regional:
        items.extend([Path('src/counter_colors.py'), Path('src/counter_colors.csv'), Path('src/north_colors.py'),
                      Path('src/cold_war_oob.py'), Path('COLD_WAR_OOB.md'),
                      Path('src/infantry.py'), Path('src/north_infantry.py'), Path('src/north_infantry.csv'),
                      Path('src/scenario_rules.py'), Path('src/scenario_review.py'), Path('src/designations.py')])
    return items

def save(doc,out,extras=()):
    title=doc.find('HEADER').get('name')
    gam=out/(title+'.gam')
    items=source_files(extras)
    regional=any(p.name=='north_region.py' for p in extras)
    sources=[dict(local=p.as_posix(),path=p.as_posix(),title=p.name) for p in items]
    ET.indent(doc,space='\t')
    pair=save_pair(gam,'<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(doc,encoding='unicode'),sources=sources)
    m=ET.parse(pair).getroot()
    assert [x.tag for x in m]==['MAP']
    assert ET.canonicalize(ET.tostring(m[0]),strip_text=True)==ET.canonicalize(ET.tostring(doc.find('MAP')),strip_text=True)
    image=sce.build(sce.load(SHELL),ET.parse(gam).getroot())
    check_counter_ids(doc, image)
    if regional:
        from .north_infantry import check_equipment
        check_equipment(doc, image)
        check_dispositions(doc, image)
    report=sce.publish(gam.with_suffix('.sce'),image,m[0])
    report['title']=title
    print(report)
    events=doc.findall('EVENTS/EVENT')
    audit=[]
    for i,e in enumerate(events):
        raw=sce.read(image,sce.EVENT+180*i,10)
        assert raw[0]==sce.TRIGGERS[e.get('TRIGGER')] and raw[9]==sce.EFFECTS[e.get('EFFECT')]
        assert raw[1:4]==tuple(int(e.get(k,0)) for k in ('X','Y','VALUE'))
        audit.append([i+1,e.get('TRIGGER'),e.get('EFFECT'),*raw,e.get('NEWS','')])
    table(out/(title+' events.csv'),'ID Trigger Effect Code X Y Value LinkRaw TurnRaw Chance Variable State EffectCode News',audit)
    with (out/(title+' build.json')).open('x') as f:json.dump(report,f,indent=2)

def add_event(doc,trigger,effect,**args):
    events=doc.find('EVENTS')
    return ET.SubElement(events,'EVENT',ID=str(len(events)+1),TRIGGER=trigger,EFFECT=effect,
                         **{k:str(v) for k,v in args.items()})

def lab(mode):
    doc=ET.parse(FIX).getroot()
    h=doc.find('HEADER')
    h.set('name','Junction '+mode)
    h.find('description').text='Five-track control. Amber and Cobalt. Compare starting tracks, then inspect the five east-west lanes. No combat orders required.'
    for side,force in enumerate(doc.findall('OOB/FORCE')):
        for j,a in enumerate(force.findall('FORMATION')):
            a.set('ORDERS','Attack')
            for n,t in enumerate(a.findall('OBJECTIVES')):
                t[:]=[]
                for k,x in enumerate([15,21,28],1):
                    y=2+4*n+2*j
                    x=36-x if side else x
                    ET.SubElement(t,'OBJECTIVE',ID=str(k),X=str(x),Y=str(y),DESCRIPTION=f'{x},{y}')
    # Preserve the original four events, including event 2 for the Amber reinforcement.
    if mode=='Clock':
        for n,(a,c) in enumerate([(2,4),(4,3),(1,2),(3,1),(0,0)]):
            for side,v in enumerate((a,c),1):
                add_event(doc,'Turn',f'Force {side} track',TURN=n,VALUE=v,NEWS=f'F{side} route {v+1}')
    if mode in ('Control','Hold','Empty','Clash'):
        for side in (1,2):
            add_event(doc,'Turn',f'Force {side} track',TURN=0,VALUE=0)
        if mode!='Control':
            for side,x,v in [(1,10,4),(2,26,2)]:
                parent=add_event(doc,f'{side} occupies','News only',X=36-x if mode=='Empty' else x,Y=8)
                add_event(doc,'Event activated',f'Force {3-side} track',CONTINGENCY=parent.get('ID'),VALUE=v)
                if mode=='Clash':
                    add_event(doc,f'{side} occupies',f'Force {3-side} track',X=x,Y=8,VALUE=1)
    if mode=='Cross':
        for side,x,v in [(1,19,4),(2,18,2)]:
            add_event(doc,f'{side} occupies',f'Force {3-side} track',X=x,Y=8,VALUE=v,NEWS=f'Crossing F{side}')
    if mode in ('Gate','Race'):
        for side,x,y,v in [(1,19,8,4),(2,18,14,2)]:
            force=doc.findall('OOB/FORCE')[side-1]
            unit=force.find('.//UNIT[@ID="3"]')
            unit.attrib.update(X=str(37-x),Y=str(y),STATUS='8')
            doc.find(f'MAP/CELL[@loc="{x},{y}"]').set('b',
                '/'+ '/'.join(map(str,[*sce.cell(doc.find(f'MAP/CELL[@loc="{x},{y}"]'))[:44],3,0,0,0])))
            ET.SubElement(doc.find('MAP'),'PLACE',ID=str(side+4),loc=f'{x},{y}',name=f'#0Gate {side}')
            parent=add_event(doc,f'{side} occupies','News only',X=x,Y=y,NEWS=f'Gate {side} changed')
            add_event(doc,'Event activated',f'Force {3-side} track',CONTINGENCY=parent.get('ID'),VALUE=v,
                      NEWS=f'F{3-side} track {v+1}')
            if mode=='Race':
                add_event(doc,f'{side} occupies',f'Force {3-side} track',X=x,Y=y,VALUE=1)
    return doc

def occupation_probe():
    """Test copy only. Clear the trigger hex and its ring, preserve every event and objective."""
    from .north_region import init, Army, plans_and_events
    from .north_map import Region
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        m=Region()
        doc=init()
        a=Army(doc,m,Path(tmp))
        m.export(doc,Path(tmp))
        for row in a.roster:a.formation(row)
        a.finish()
        plans_and_events(doc,m,Path(tmp))
    head=doc.find('HEADER')
    head.set('name','Hamburg Probe')
    head.find('description').text=('DIAGNOSTIC COPY ONLY. Modified deployment near Schwerin. '
        'Start in local two-player mode. Leave Force 1 still. Move the NATO battalion from 60,40 to 61,41. '
        'Check events 20-22 and Force 1 track 5 at the next turn.')
    for unit in doc.find('OOB/FORCE').findall('FORMATION')[0].findall('UNIT'):
        unit.set('X',str(int(unit.get('X'))+4))
    unit=doc.find('OOB/FORCE[@ID="2"]/FORMATION/UNIT[@ID="11"]')
    unit.attrib.update(X='60',Y='40',STATUS='8')
    cell=doc.find('MAP/CELL[@loc="60,40"]')
    raw=bytearray(sce.cell(cell))
    raw[39]=1
    cell.set('b','/'+'/'.join(map(str,raw)))
    return doc

def main(argv):
    if not __debug__:raise SystemExit('Assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['lab','gate','probe','build','colors','infantry'])
    p.add_argument('version')
    p.add_argument('--fixed-end',action='store_true',
                   help='Build the optional 24-day cutoff variant. Default: native TOAW calendar.')
    from .scenario_review import MODES
    p.add_argument('--mode', dest='workflow', choices=MODES, help='Required for build')
    p.add_argument('--approve', metavar='REVIEW', help='Previously reviewed two-step folder name')
    args=p.parse_args(argv)
    if args.mode=='build' and not args.workflow:
        p.error('请先选择制作模式 --mode one-step 或 --mode two-step')
    if args.mode!='build' and args.workflow:
        p.error('--mode applies only to build')
    if args.approve is not None:
        if args.workflow!='two-step' or not args.approve.isascii() or not args.approve.replace('-','').isalnum():
            p.error('--approve requires two-step and a review folder name')
        if not (ROOT/args.approve/'Review.json').is_file():
            p.error('No such review')
    if args.fixed_end and args.mode!='build':p.error('--fixed-end applies only to build')
    if not args.version.isascii() or not args.version.replace('-','').isalnum():p.error('New version name required')
    if args.mode == 'infantry':
        from .north_infantry import report
        report(ROOT/args.version)
        return
    if args.mode == 'colors':
        from .north_colors import report
        report(ROOT/args.version)
        return
    required = [SHELL, FIX]
    if args.mode in ('build', 'probe'):
        required.extend(ROOT/'inputs'/name for name in (
            'places.csv', 'formations.csv', 'plans.csv', 'orders.json', 'designations.csv', 'land.geojson', 'lakes.geojson',
            'denmark-border.geojson', 'narrative.json', 'Briefing.bmp', '照片来源.md',
            'rivers_lake_centerlines.geojson', 'roads.geojson', 'railroads.geojson'))
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        p.error('Restore local inputs from Meta (see README.md): ' + ', '.join(missing))
    out=ROOT/args.version
    out.mkdir(parents=True, exist_ok=False)
    if args.mode=='lab':
        for mode in ('Control','Clock','Empty','Hold','Clash','Cross'):
            save(lab(mode),out)
    elif args.mode=='gate':
        for mode in ('Gate','Race'):
            save(lab(mode),out)
    elif args.mode=='probe':
        from .north_map import INPUT
        extra=[Path('src')/x for x in ('north_map.py','north_region.py','coast.py','edge_terrain.py')]
        save(occupation_probe(),out,extra+sorted(INPUT.glob('*.*')))
    else:
        from .north_region import build
        build(out,workflow=args.workflow,approved=ROOT/args.approve if args.approve else None,
              fixed_end=args.fixed_end)
    with (out/'SHA256SUMS').open('x',encoding='utf8') as f:
        for path in sorted(out.rglob('*')):
            if path.is_file() and path.name!='SHA256SUMS':
                f.write(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.relative_to(out).as_posix()+'\n')
