"""A two-step approval covers the reviewed files, source inputs and build options."""
import hashlib
import json
from pathlib import Path

MODES = ('one-step', 'two-step')
MANIFEST = 'Review.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def material(folder):
    return {p.relative_to(folder).as_posix(): digest(p) for p in sorted(folder.rglob('*'))
            if p.is_file() and p not in (folder/MANIFEST, folder/'SHA256SUMS')}


def release_allowed(out, mode, approved, sources, **options):
    if mode not in MODES or (approved and mode != 'two-step'):
        raise ValueError('Choose one-step or two-step. Only two-step accepts approval.')
    if not any(out.glob('*.html')) or not (out/'Objectives.csv').is_file() or not (out/'OOB.csv').is_file():
        raise ValueError('Review is missing map, OOB or objectives')
    snapshot = dict(mode=mode, options=options, files=material(out),
                    sources={p.as_posix(): digest(p) for p in sorted(set(sources))})
    if approved is not None:
        original = json.loads((approved/MANIFEST).read_text(encoding='utf8'))
        if (original.get('stage') != 'review' or material(approved) != original['files']
                or original != dict(snapshot, stage='review')):
            raise ValueError('Review or inputs changed. Request a new review and approval.')
        snapshot['approved'] = approved.name
    release = mode == 'one-step' or approved is not None
    snapshot['stage'] = 'release' if release else 'review'
    (out/MANIFEST).write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding='utf8')
    return release
