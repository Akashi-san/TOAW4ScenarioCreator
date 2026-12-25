"""Portable Beijing v2 workflow. Run from any working directory."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
BASE = ROOT / 'baseline'
STEM = 'Beijing 2.5km v2'

def check(directory, stem=STEM):
    gam, mml = [ET.parse(directory / (stem + ext)).getroot() for ext in ('.gam', '.mml')]
    if [e.tag for e in mml] != ['MAP'] or mml.tag != 'GAME':
        raise ValueError('MML must contain only GAME/MAP')
    def canonical(root):
        return ET.canonicalize(ET.tostring(root.find('MAP')), strip_text=True)
    if canonical(gam) != canonical(mml):
        raise ValueError('GAM and MML maps differ')
    m = gam.find('MAP')
    cells, names = m.findall('CELL'), m.findall('PLACE')
    dims = [(int(m.get('min'+k)), int(m.get('max'+k))) for k in 'xy']
    expected = {f'{x},{y}' for x in range(dims[0][0],dims[0][1]+1) for y in range(dims[1][0],dims[1][1]+1)}
    if len(cells)!=len(expected) or {c.get('loc') for c in cells}!=expected:
        raise ValueError('Grid coverage')
    if any(len(c.get('b').lstrip('/').split('/'))!=48 for c in cells):
        raise ValueError('CELL field count')
    if any(not p.get('name').isascii() or len(p.get('name'))>24 for p in names):
        raise ValueError('Invalid place name')
    print(f'{directory}: {len(cells)} cells, {len(names)} places, matching GAM/MML')
    return canonical(gam)

def verify():
    for line in (ROOT/'SHA256SUMS').read_text('utf8').splitlines():
        digest, name = line.split('  ',1)
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Frozen file changed: '+name)
    return check(BASE)

def build(full):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        data = work/'data'
        shutil.copytree(ROOT/'inputs',data)
        for name in ['Beijing 2.5km.gam','北京乡镇街道索引.csv']:
            shutil.copy2(BASE/name,work/name)
        def run(script):
            subprocess.run([sys.executable,'-X','utf8',str(ROOT/'src'/script)],cwd=data,check=True)
        run('mvt.py')
        if full:
            run('make.py')
            for name in ['Beijing 2.5km.gam','北京乡镇街道索引.csv']:
                shutil.copy2(data/name,work/name)
        for script in ['prepare_v2.py','beijing_v2.py','preview_v2.py']:
            run(script)
        rebuilt = check(work)
        out=ROOT/'out'
        out.mkdir(exist_ok=True)
        for name in (STEM+'.gam',STEM+'.mml','北京地名索引 v2.csv','北京地图预览 v2.html'):
            shutil.copy2(work/name,out/name)
        shutil.copytree(work/(STEM+' Meta'),out/(STEM+' Meta'),dirs_exist_ok=True)
        return rebuilt

if __name__=='__main__':
    if sys.argv[1:2] == ['north']:
        from src.north import main
        main(sys.argv[2:])
        raise SystemExit(0)
    if sys.argv[1:2] == ['sce-tests']:
        if not __debug__ or len(sys.argv) != 2:
            raise SystemExit('Run python atlas.py sce-tests without additional options or -O.')
        import unittest
        suite = unittest.TestSuite(
            unittest.defaultTestLoader.discover(str(ROOT/'tests'), pattern=pattern)
            for pattern in ('test_sce.py', 'test_tracks.py')
        )
        raise SystemExit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
    if sys.argv[1:2] == ['sce']:
        from src.sce import main
        main(sys.argv[2:])
        raise SystemExit(0)
    parser=argparse.ArgumentParser(epilog='Additional commands: sce --help, sce-tests, north --help')
    parser.add_argument('action',choices=['edge-tests','beijingwest','hispaniola1962','verify','build','reproduce','germany1985','iceland1960','iceland1960-v02','iceland1960-v03'])
    parser.add_argument('--full',action='store_true',help='rebuild the v1 source map first')
    parser.add_argument('--fetch',action='store_true',help='download missing Iceland inputs and verify hashes')
    args=parser.parse_args()
    if args.fetch and args.action not in ('iceland1960','iceland1960-v02','iceland1960-v03'):
        parser.error('--fetch requires iceland1960')
    if args.action=='verify':
        verify()
    elif args.action in ('iceland1960-v02','iceland1960-v03'):
        if not __debug__:
            raise SystemExit('Run without -O to enable map validation.')
        if args.fetch:
            from regions.iceland1960.fetch import main
            from regions.iceland1960.v02.coast_sources import fetch
            main()
            fetch()
        from regions.iceland1960.v02.build import build_v02
        directory, stem = build_v02(revision=args.action.split('-')[-1])
        check(directory,stem)
    elif args.action=='iceland1960':
        if not __debug__:
            raise SystemExit('Run without -O to enable map validation.')
        if args.fetch:
            from regions.iceland1960.fetch import main
            main()
        subprocess.run([sys.executable,'-X','utf8',str(ROOT/'regions/iceland1960/build.py')],check=True)
        check(ROOT/'out'/'Iceland-1960','Iceland 1960 5km')
    elif args.action=='edge-tests':
        if not __debug__:
            raise SystemExit('Run without -O to enable map validation.')
        import unittest
        suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern='test_edge_terrain.py')
        if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
            raise SystemExit(1)
    elif args.action=='beijingwest':
        if not __debug__:
            raise SystemExit('Run without -O to enable map validation.')
        from regions.beijingwest.build import build_map
        check(*build_map())
    elif args.action=='hispaniola1962':
        if not __debug__:
            raise SystemExit('Run without -O to enable map validation.')
        from regions.hispaniola1962.build import build_map
        check(*build_map())
    elif args.action=='germany1985':
        if not __debug__:
            raise SystemExit('Run without -O to enable map validation.')
        script=ROOT/'regions'/'germany1985'/'build.py'
        subprocess.run([sys.executable,'-X','utf8',str(script)],check=True)
        check(ROOT/'out'/'Germany-1985','Germany 1985 15km')
    elif args.action=='build':
        build(args.full)
    else:
        original=verify()
        if original!=build(args.full):
            raise SystemExit('Generated map differs from the frozen map. Inspect out/.')
        print('Frozen MAP reproduced successfully.')
