"""Save a TOAW scenario and its map-only companion together."""
from pathlib import Path
from xml.etree import ElementTree as ET


def export_mml(gam):
    gam = Path(gam)
    if gam.suffix.lower() != '.gam':
        raise ValueError('Expected a .gam file')
    root = ET.parse(gam).getroot()
    if root.tag != 'GAME' or len(root.findall('MAP')) != 1:
        raise ValueError('Expected one GAME/MAP')
    doc = ET.Element('GAME')
    doc.append(root.find('MAP'))
    ET.indent(doc, space='\t')
    mml = gam.with_suffix('.mml')
    xml = ET.tostring(doc, encoding='unicode').replace(' />', '/>')
    mml.write_text('<?xml version="1.0"?>\n' + xml + '\n', encoding='utf-8')
    return mml


def save_pair(gam, text, *, sources, meta_name=None):
    if __package__:
        from .source_archive import archive
    else:
        from source_archive import archive
    gam = Path(gam)
    archive(gam.parent / ((meta_name or gam.stem)+' Meta'), sources)
    gam.write_text(text, encoding='utf-8-sig')
    return export_mml(gam)
