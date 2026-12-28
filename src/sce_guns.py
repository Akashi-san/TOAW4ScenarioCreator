"""Opt-in, conservative gun variants for new SCE 151 designs."""
import struct
from . import sce


def weapon_row(node):
    def get(key):
        return int(node.findtext(key))
    flags = [sum(sce.number(node.findtext('FLAG'+str(j)), 0, 255) << (8*(j%4))
                 for j in range(i, i+4)) for i in (0, 4)]
    return struct.pack('<16I', get('EQUIP1'), get('EQUIP2'), *flags,
                       *(get(k) for k in 'AT AP AA DF ARTY_RNG EARLY_RNG SAM_RNG NUKE VOL WEIGHT SHELL_W ARMOR'.split()))


def gun_variants(image, database, parents):
    """Use only spare slots. Clone a towed/light gun with compatible stats and artwork.
    parents maps new ITEM to (source ITEM, AP reference ITEM).
    database is the UNITS_DATABASE element of the matching scenario EQP.
    """
    if len(database) != 5000 or len(image) != sce.SIZE:
        raise ValueError('Incomplete equipment table')
    index = sce.equipment_index(image)
    changes = []
    for i, (source, fire) in parents.items():
        if not 0 < source < i < 5000 or not 0 < fire < i or source in parents or fire in parents:
            raise ValueError('Bad equipment slot')
        pos = sce.EQ+156*i
        if (sce.text(image,pos,36),sce.text(image,pos+36,28)) != ('Spare Equipment','Do not use'):
            raise ValueError('Target slot occupied')
        for j in (source, fire):
            base = sce.EQ+156*j
            if (database[j].tag != f'ITEM_{j}' or weapon_row(database[j]) != image[base-64:base]
                    or database[j].findtext('NAME') != sce.text(image,base,36)):
                raise ValueError('Unmatched reference gun')
        row = database[i]
        label = row.findtext('NAME')
        if row.tag != f'ITEM_{i}' or not label or label in index:
            raise ValueError('Invalid or duplicate variant')
        index[label] = [i]
        template = sce.EQ+156*source
        ref = sce.EQ+156*fire
        raw = weapon_row(row)
        allowed = bytearray(image[template-64:template])
        # Only permit a change to range, AP and removal of the air transport flag.
        allowed[32:36] = raw[32:36]
        allowed[20:24] = image[ref-44:ref-40]
        if not raw[13] & 1:
            allowed[13] &= 254
        if raw != allowed or not raw[9] & 32 or not 1 <= int(row.findtext('ARTY_RNG')) <= 255:
            raise ValueError('Unsupported weapon change')
        # Keep the target slot's opaque tail. Copy cached AP from the known reference.
        block = bytearray(image[template-64:template+84])
        block[:64] = raw
        block[140:144] = image[ref+76:ref+80]
        sce.name(block,64,36,label)
        sce.name(block,100,28,row.findtext('COUNTRY'))
        changes.append((pos, block))
    for pos,block in changes:
        image[pos-64:pos+84] = block
