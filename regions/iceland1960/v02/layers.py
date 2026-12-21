"""Publish sea-access overlays derived from the exported cells."""
import base64
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance

D=Path(__file__).resolve().parent


def export_layers(out,name,img,cells,access,rows,pos,font):
    paths=access.routes
    data={'routes':paths,'normal':sorted(access.normal),'amph':sorted(access.amphibious_only),
          'reason':{i:rows[i]['basis'] for i in access.normal|access.amphibious_only},
          'inland':[i for i,r in enumerate(rows) if r['water']=='封闭水体'],'cells':cells}
    html=(D/'preview.html').read_text('utf8')
    if name.endswith('v03'):
        html=html.replace('V02','V03').replace('冰岛 1960 · 港口与登陆区','冰岛 1960 · v03 地名与登陆区')
        data['fonts']={i:r['label'][:2] for i,r in enumerate(rows) if r['label']}
    b64=base64.b64encode((out/(name+'.png')).read_bytes()).decode()
    (out/(name+'.html')).write_text(html.replace('__PNG__',b64).replace('__DATA__',
         json.dumps(data,ensure_ascii=False,separators=(',',':'))),'utf8')
    chart=img.copy()
    box=(0,238,img.width,2058)
    chart.paste(ImageEnhance.Brightness(img.crop(box)).enhance(.72),box)
    d=ImageDraw.Draw(chart)
    def point(i):
        return tuple(round(x*2) for x in pos(i))
    for port,path in paths.items():
        d.line([point(i) for i in [port]+path],fill='#ffcc72',width=3)
    for group,color,r in [(access.amphibious_only,'#ff9186',7),(access.normal,'#58f6d7',8),(paths,'#ffd06a',10)]:
        for i in sorted(group):
            x,y=point(i)
            d.ellipse((x-r,y-r,x+r,y+r),fill=color,outline='#112a3b',width=2)
            if i in paths:
                d.ellipse((x-4,y-4,x+4,y+4),fill='#102f40')
    d.rectangle((0,2064,img.width,img.height),fill='#102f40')
    for x,t,c in [(58,f'{len(paths)}   PORTS   /   DEEP-WATER ROUTES','#ffd06a'),
                  (570,f'{len(access.normal)}   ORDINARY LANDINGS','#58f6d7'),
                  (1020,f'{len(access.amphibious_only)}   AMPHIBIOUS ONLY','#ff9186')]:
        d.text((x*2,2134),t,font=font(18,True),fill=c,anchor='lm')
    d.text((116,2210),'Ports count toward ordinary landings.   •   Each route runs from a port-adjacent deep hex to the map edge.',
           font=font(16),fill='#b8d4d7',anchor='lm')
    chart.save(out/'Coastal access.png')
    chart.resize((1152,912),Image.Resampling.LANCZOS).save(out.parent/('Iceland-'+name[-3:]+'-review.png'))
