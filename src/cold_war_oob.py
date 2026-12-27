"""Late Cold War establishments. Calculate authorized strength before readiness.

Sources and scope are in COLD_WAR_OOB.md. A component is part of one counter,
not another independently deployed unit. Historical inventories are local inputs.
"""
from collections import Counter
from dataclasses import dataclass
from . import infantry

LINE = infantry.Group('squad', 'AT+')
LIGHT = infantry.Group('squad', 'AT')
RECON = infantry.Group('recon')
BMP1, BMP2 = 'BMP-1 ICV', 'BMP-2 ICV'
BRDM, BRM = 'BRDM-2 Scout', 'BRM'
AT3, AT5 = 'BRDM-2 Sagger SPATGM', 'BRDM-2 Spandrel SPATGM'
AT4 = 'AT-4 Spigot ATGM'
AGS, SAM, SA7 = 'Auto Grenade Launcher', 'SA-14/16 MPSAM', 'SA-7 MPSAM'
ZSU, ZU = 'ZSU-23-4 SPAAG', 'ZU-23 Dual 23mm AA Gun'
M120, M82, SPG = '120mm Mortar', '82mm Mortar', '73mm Recoilless'
GUN, SP, NONA = '122mm Howitzer', '2S1 122mm SP Gun', '2S9 120mm SP Mortar'
SAP, SUPPORT, TRUCK = 'Engineer Squad', 'Support Squad', 'Truck'
SKOT, TOPAS = 'OT-64 APC', 'OT-62C APC'
FM = 'FM 100-2-3 ch.4'
PL = 'Wiśniewski，机械化师及登陆师'
ASG = '波兰 ASG WP 3748/83'
EST = '游戏折算'
CFE = '1990-11-19 邻年回推'


@dataclass(frozen=True)
class Component:
    name: str
    count: int
    kit: dict
    basis: str


def services(support, trucks=0):
    return Component('通信、维修、运输、卫生等', 1,
                     {SUPPORT: support, **({TRUCK: trucks} if trucks else {})},
                     '沿用补给与车辆折算，专用指挥和保障车辆不作战车')


def soviet_ground(kind, variant, stock):
    tank = kind == 'TR'
    btr = variant == 'BTR'
    n = 1 if tank else 3
    if tank:
        yield Component('坦克营', 3, {'T-80': 31}, FM)
        yield Component('团部', 1, {'T-80': 1}, FM)
    else:
        yield Component('坦克营', 1, {'T-80': 31}, FM + ' 东欧后期制')
    yield Component('摩步营／步兵连', n*3, {LINE: 9}, FM)
    yield Component('摩步营／榴弹发射器排', n, {AGS: 6}, FM + ' AGS-17')
    yield Component('摩步营／防空排', n, {SAM: 9}, FM + ' 型号推定')
    yield Component('摩步营／迫击炮连', n, {M120: 6 if stock and not tank else 8},
                    CFE + ' 2S12' if stock and not tank else FM)
    if btr:
        yield Component('摩步营／载具合计', n, {'BTR-80 APC': 47}, FM)
        yield Component('摩步营／反坦克排', n, {AT4: 4, SPG: 2}, FM)
        yield Component('摩步连／便携反坦克组', n*3, {'AT-7 Saxhorn ATGM': 3}, FM)
    elif not stock:
        yield Component('摩步营／载具合计', n, {BMP2: 42}, FM + ' 含榴弹排与防空排')
    else:
        # Allocate only the known battalion totals. Do not invent a per-company mix.
        one, two, scout, bridges = stock
        if not 0 < two < n*42 or one < n*42-two+3 or scout < 1:
            raise ValueError('Inconsistent BMP/BRM inventory')
        yield Component('摩步营群／载具合计', 1, {BMP2: two, BMP1: n*42-two},
                        CFE + ' 按营42辆，型号分配推定')
        extra = {BMP1: one+two-n*42-3, BRM: scout-1}
        if any(extra.values()):
            yield Component('团内未细分配属车辆', 1, {k:v for k,v in extra.items() if v},
                            CFE + ' 已扣营、侦察连，不增加步兵班')
        if bridges:
            yield Component('工兵连／架桥车', 1, {'Tracked Bridge Carrier': bridges}, CFE + ' MT-55A代理')
    yield Component('侦察连／履带排', 1, {BRM: 1, BMP1: 3}, FM + ' BRM-1K代理')
    yield Component('侦察连／轮式排', 1, {BRDM: 4}, FM)
    yield Component('侦察连／下车组', 1, {RECON: 3}, EST + ' 不另加摩托车战斗班')
    yield Component('弹炮防空连', 1, {ZSU: 4, 'SA-13 SPSAM': 4}, FM + ' 采用传统弹炮连')
    if not tank:
        yield Component('反坦克导弹连', 1, {AT5: 9}, FM + ' 不重复计BMP自带导弹')
    yield Component('榴炮营／炮连', 3, {GUN if btr else SP: 6}, FM)
    yield Component('工兵连', 1, {SAP: 6}, EST)
    yield services(47, 54) if tank else services(53, 69)


def airborne(kind):
    if kind == 'Asslt':
        yield Component('徒步营／步兵连', 3, {LIGHT: 9}, FM)
        yield Component('徒步营／反坦克排', 1, {AT4: 6, SPG: 3}, FM)
        yield Component('徒步营／迫击炮连', 1, {M120: 8}, FM)
        yield Component('徒步营／榴弹排和防空排', 1, {AGS: 6, SAM: 9}, FM)
        yield services(8)
    elif kind == 'Para':
        yield Component('伞兵营／伞兵连', 9, {LIGHT: 9}, FM)
        yield Component('伞兵营／榴弹排和防空排', 3, {AGS: 6, SAM: 9}, FM)
        yield Component('全团步战车', 1, {'BMD-1': 70, 'BMD-2': 31}, CFE)
        yield Component('团属炮兵', 1, {NONA: 18}, CFE)
        yield Component('反坦克连', 1, {AT4: 6}, CFE + ' BTR-RD折算为可空运发射组')
        yield Component('团属侦察、工兵分队', 1, {RECON: 3, SAP: 3}, EST)
        yield Component('团属防空连', 1, {'20mm AA Gun': 6}, EST + ' ZU-23无空运标记，轻型炮代理')
        yield services(18, 12)
    elif kind == 'AirGun':
        yield Component('师炮兵团', 1, {NONA: 18, GUN: 6, AT4: 18}, CFE + ' BTR-RD折算')
        yield services(16, 30)


def polish_ground(kind, variant):
    tank = kind == 'TR'
    reserve = variant == 'SKOT-light'
    if tank:
        battalions = variant in ('T72', 'T55-bn')
        mbt = 'T-72' if variant == 'T72' else 'T-55'
        yield Component('坦克营' if battalions else '坦克连', 3 if battalions else 5,
                        {mbt: 31 if battalions else 16}, ASG + ' VIII–X')
        yield Component('团部', 1, {mbt: 1}, PL)
        if variant != 'T55-DZ':
            yield Component('机械化连', 1, {LINE: 9, BMP1: 10},
                            ASG + ' VIII–IX' if battalions else '装甲师配属一连推定')
    else:
        yield Component('坦克营', 1, {'T-55': 40}, ASG + ' V–VII')
        yield Component('机械化营', 3, {LINE: 27, BMP1 if variant == 'BWP' else SKOT: 31},
                        PL + ' 含营部车，BWP-1或SKOT代理')
        if reserve:
            yield Component('机械化营／支援连', 3, {M120: 3, M82: 3}, ASG + ' IV')
            yield Component('机械化营／反坦克排', 3, {SPG: 3}, EST + ' 缩编排')
            yield Component('机械化营／防空机枪排', 3, {'Dual AAMG': 2}, EST)
            yield Component('团属反坦克连', 1, {'85mm AT Gun': 6}, ASG + ' VII')
            yield Component('团属防空排', 1, {'Dual AAMG': 3}, ASG + ' VII 数量推定')
        else:
            yield Component('机械化营／迫击炮连', 3, {M120: 6}, ASG + ' II–III')
            yield Component('机械化营／防空排', 3, {'Wheeled Dual 23mm SPAAG': 2, SA7: 4},
                            ASG + ' II–III 车载ZU-23-2代理')
            if variant == 'SKOT':
                yield Component('机械化营／反坦克排', 3, {AT4: 6, SPG: 3, SKOT: 3}, ASG + ' III')
            yield Component('团属反坦克连', 1, {AT3: 6}, ASG + ' V–VI 车载型号推定')
        yield Component('团属榴炮连', 3 if variant == 'SKOT' else 2,
                        {SP if variant == 'BWP' else GUN: 6}, ASG + ' V–VII')
    yield Component('侦察连', 1, {RECON: 3, BRDM: 6}, ASG + ' V 排除两辆指挥车，下车组折算')
    if not reserve:
        tracked = variant in ('BWP','T72','T55-bn')
        yield Component('团属防空连', 1, {ZSU if tracked else ZU: 4 if tracked else 6,
                                      'SA-9 SPSAM': 4}, ASG + ' V–VI、VIII–X')
    yield Component('工兵连', 1, {SAP: 6}, EST)
    yield services(47, 54) if tank else services(53, 69)


def landing():
    yield Component('登陆连', 5, {TOPAS: 8, LINE: 8, M82: 3},
                    PL + ' 每辆战斗型TOPAS折一班，指挥车不作战车，迫击炮按师均分')
    yield Component('水陆坦克连', 1, {'PT-76 Light Amphibious Tank': 16}, PL)
    yield Component('团属迫击炮连', 1, {M120: 6}, 'Mazurek 师均分')
    yield Component('反坦克连', 1, {AT3: 6}, 'Mazurek 师均分')
    yield Component('侦察与工兵排', 1, {RECON: 2, BRDM: 3, SAP: 3}, EST)
    yield Component('防空排', 1, {SA7: 3, 'Dual AAMG': 4}, EST)
    yield services(18, 12)


# Divisional components stay separate from their constituent regiments.
DIVISIONAL = {
    ('SU','Rec','BRM'): ({BMP2: 16, BRM: 7, RECON: 12}, CFE, 10, 8),
    ('SU','Arty','2S3'): ({'2S3 152mm SP Gun': 54}, CFE, 23, 24),
    ('SU','Rocket','Grad'): ({'BM-21 122mm SPMRL': 18}, CFE, 18, 24),
    ('SU','AD','Kub'): ({'SA-6 SPSAM': 20}, FM + ' 5×4 推定', 12, 16),
    ('PL','AD','Osa'): ({'SA-8 SPSAM': 20}, PL + ' 5×4 推定', 12, 16),
    ('PL','AD','Kub'): ({'SA-6 SPSAM': 20}, PL + ' 5×4 推定', 12, 16),
    ('PL','AD','S60'): ({'57mm AA Gun': 24}, PL + ' 数量推定', 12, 24),
    ('PL','AD','ZU23'): ({ZU: 6}, 'Mazurek', 6, 8),
    ('PL','Gun','Grad'): ({'BM-21 122mm SPMRL': 8}, 'Mazurek', 16, 30),
    ('PL','Arty','M30'): ({GUN: 36, '152mm Howitzer': 12}, PL + ' 数量推定', 23, 48),
    ('PL','Arty','2S1'): ({SP: 36, '152mm Howitzer': 12}, ASG + ' 师炮兵团', 23, 24),
    ('PL','Gun','M30'): ({GUN: 36, '152mm Howitzer': 12}, PL + ' 数量推定', 16, 48),
    ('PL','Rec','mixed'): ({RECON: 12, BRDM: 7, BMP1: 10}, ASG + ' 侦察营，下车组折算', 10, 8),
}

VARIANTS = {
    ('SU','MR'): ('BMP','BTR'), ('SU','TR'): ('BMP',),
    ('SU','Para'): ('BMD',), ('SU','AirGun'): ('Nona',), ('SU','Asslt'): ('foot',),
    ('PL','MR'): ('SKOT','BWP','SKOT-light'), ('PL','TR'): ('T55','T55-DZ','T55-bn','T72'),
    ('PL','Marine'): ('TOPAS',),
}


def components(country, kind, year, profile=None):
    """Default to national structures. Local inventories replace, never add to, norms."""
    key = country, kind
    variants = VARIANTS.get(key)
    if profile is not None and (not isinstance(profile, dict) or not isinstance(profile.get('type'), str)):
        raise ValueError(f'Invalid establishment {profile}')
    local = dict(profile) if profile is not None else {}
    variant = local.pop('type', variants[0] if variants else None)
    stock = local.pop('inventory', None)
    if local or (stock is not None and (
            key not in {('SU','MR'), ('SU','TR')} or variant != 'BMP' or not isinstance(stock, list)
            or len(stock) != 4 or any(type(q) is not int or q < 0 for q in stock))):
        raise ValueError(f'Invalid establishment data for {key}: {profile}')
    if year not in (1988, 1989, 1990) or variant is None:
        if profile is not None:
            raise ValueError(f'Invalid period or missing profile for {key} {year}')
        return ()
    div = DIVISIONAL.get((*key, variant))
    if div:
        kit, basis, support, trucks = div
        return (Component('师直属／' + variant, 1, kit, basis), services(support, trucks))
    if not variants or variant not in variants:
        raise ValueError(f'Unknown establishment {key} {variant}')
    if country == 'SU':
        if kind in ('MR','TR'):
            return tuple(soviet_ground(kind, variant, stock))
        return tuple(airborne(kind))
    if kind == 'Marine':
        return tuple(landing())
    return tuple(polish_ground(kind, variant))


def aggregate(parts, index):
    totals = Counter()
    detail = []
    binding = {}
    for part in parts:
        for label, qty in part.kit.items():
            if any(type(x) is not int or x < 1 for x in (qty, part.count)):
                raise ValueError(f'Invalid establishment strength {part}')
            slot = label if isinstance(label, infantry.Group) else infantry.item_id(index, label)
            if binding.setdefault(slot, label) != label:
                raise ValueError(f'Equipment alias: {label}')
            totals[slot] += part.count * qty
            detail.append((part.name, part.count, slot, qty, qty * part.count, part.basis))
    if not 1 <= len(totals) <= 24:
        raise ValueError(f'Expected 1–24 equipment rows, found {len(totals)}')
    return dict(totals), detail
