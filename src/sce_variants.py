"""Checked new-equipment aliases and stat variants for the 151 scenario shell."""
from . import sce
from .sce_guns import weapon_row

# Each new slot keeps the parent's equipment icons and flags. Never infer new
# class bits. Cached AP must remain paired with the same parent's AP.
FIELDS = {'AT':4, 'AA':6, 'DF':7, 'ARTY_RNG':8, 'SAM_RNG':10, 'ARMOR':15}


def install(image, database, specs):
    """Validate the entire EQP before applying declared spare-slot changes.

    specs maps target ITEM to (parent ITEM, {field: new integer value}).
    """
    if len(database) != 5000 or len(image) != sce.SIZE:
        raise ValueError('Incomplete equipment table')
    names = set(sce.equipment_index(image))
    changes = []
    for i, row in enumerate(database):
        if row.tag != f'ITEM_{i}':
            raise ValueError('Misordered database')
        dest = sce.EQ + 156*i
        if i not in specs:
            if weapon_row(row) != image[dest-64:dest]:
                raise ValueError(f'Undeclared equipment change {i}')
            continue
        source, updates = specs[i]
        if not 0 < source < i or source in specs or not updates.keys() <= FIELDS.keys():
            raise ValueError('Invalid reference or stat')
        if (sce.text(image,dest,36),sce.text(image,dest+36,28)) != ('Spare Equipment','Do not use'):
            raise ValueError('Target slot occupied')
        label = row.findtext('NAME')
        if not label or not label.strip() or label in names:
            raise ValueError('Empty or duplicate variant')
        names.add(label)
        parent = sce.EQ + 156*source
        if (database[source].findtext('NAME') != sce.text(image,parent,36)
                or sce.text(image,parent,36) in ('','Spare Equipment')):
            raise ValueError('Invalid parent')
        block = bytearray(image[parent-64:parent+84])
        if 'DF' in updates:
            # The native editor mirrors surface ship defense in two derived
            # fields. Other classes (e.g. tanks) can use a different second value.
            if source not in range(1337, 1351) or not (
                    sce.read(block, 28) == sce.read(block, 136) == sce.read(block, 144)):
                raise ValueError('DF changes require a supported stock ship')
            for offset in (136, 144):
                sce.put(block, offset, sce.number(updates['DF'], 0, 65535))
        for key,value in updates.items():
            sce.put(block,4*FIELDS[key],sce.number(value,0,65535))
        if weapon_row(row) != block[:64]:
            raise ValueError('EQP does not match declared variant')
        sce.name(block,64,36,label)
        sce.name(block,100,28,row.findtext('COUNTRY'))
        changes.append((dest,block))
    if len(changes) != len(specs):
        raise ValueError('Unknown target slot')
    for dest, block in changes:
        image[dest-64:dest+84] = block
