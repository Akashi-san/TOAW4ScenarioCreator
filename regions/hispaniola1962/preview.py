"""Offline terrain sheet, search and coastal access overlay."""
from PIL import Image, ImageFont, ImageDraw
from functools import lru_cache
from pathlib import Path
import json, math, base64, io

def render(out,name,W,H,keys,nb,a,labels,access,nation,group,height,lon,lat):
    w,h=3640,2240
    img=Image.new('RGB',(w,h),'#0c2431')
    d=ImageDraw.Draw(img)
    @lru_cache(None)
    def font(size,bold=False):
        for fam in (['segoeuib.ttf','DejaVuSans-Bold.ttf'] if bold else ['segoeui.ttf','DejaVuSans.ttf']):
            try:return ImageFont.truetype(fam,size)
            except OSError:pass
        return ImageFont.load_default(size=size)
    def txt(x,y,s,size,col='#fff4d4',bold=False,anchor='lm',halo=0):
        d.text((x,y),s,font=font(size,bold),fill=col,anchor=anchor,stroke_width=halo,stroke_fill='#112735')
    def pos(i):
        x,y=keys[i]
        return (round(1820+(x-81)*12.5*math.sqrt(3)),round(180+(y-x%2*.5)*25))
    def disk(i,r,c,line='#112735'):
        x,y=pos(i)
        d.ellipse((x-r,y-r,x+r,y+r),fill=c,outline=line,width=3)
    txt(54,68,'HISPANIOLA',68,bold=True)
    txt(564,77,'HAITI    /    DOMINICAN REPUBLIC',30,'#90ced0',True)
    txt(3584,69,'1962     ·     5 KM / HEX     ·     163 × 77     /     01',33,'#f5c374',True,'rm')
    colors={11:('#153c50','深水'),10:('#40859a','浅水'),15:('#b4512e','密集城区'),14:('#edaa57','城镇'),
            7:('#6b5650','高山'),6:('#907457','山地'),5:('#ab996f','丘陵'),8:('#619689','沼泽'),
            1:('#d4b17c','旱地'),12:('#c0c776','农田'),27:('#5b885c','森林'),26:('#3d7058','常绿林')}
    data=[]
    def corner(i,t):
        x,y=pos(i)
        return (round(x+14.46*math.cos(t*math.pi/3)),round(y+14.46*math.sin(t*math.pi/3)))
    for i,v in enumerate(a):
        c=next((c for c in colors if v[c]),0)
        fill=colors.get(c,('#a0b480','平地'))[0]
        d.polygon([corner(i,k) for k in range(6)],fill=fill,outline='#1b4558' if v[11] else '#357489' if v[10] else '#797d62')
        x,y=pos(i)
        if (v[26] or v[27]) and c in (5,6,7):
            d.polygon([(x-5,y+4),(x,y-6),(x+5,y+4)],fill='#315e4c')
        extra=[t for k,t in [(31,'公路'),(32,'高级公路'),(33,'铁路'),(22,'河流'),(43,'国界')] if v[k]]
        if v[38]&2:extra.append('机场')
        data.append([x,y,labels.get(i,'')[2:],nation.get(i,''),group(i),
            ' · '.join([t for k,(_,t) in colors.items() if v[k]]+extra) or '平地',
            round(float(lon[i]),3),round(float(lat[i]),3),round(height[i]) if i in nation else None])
    for i,v in enumerate(a):
        for k,j in enumerate(nb[i]):
            if i>=j:continue
            start,end=pos(i),pos(j)
            if v[22]&(1<<k):d.line([start,end],'#1f6d9a',5)
    for i,v in enumerate(a):
        for k,j in enumerate(nb[i]):
            if i>=j:continue
            start,end=pos(i),pos(j)
            if v[43]&(1<<k):
                seg=[corner(i,k-2),corner(i,k-1)]
                d.line(seg,'#fff2c2',10)
                d.line(seg,'#9d164e',6)
            if (v[31]|v[32])&(1<<k):
                d.line([start,end],'#694b38',6 if v[32] else 4)
                d.line([start,end],'#ff9a47' if v[32] else '#fff3bf',4 if v[32] else 2)
    for i,v in enumerate(a):
        for k,j in enumerate(nb[i]):
            if i>=j or not v[33]&(1<<k): continue
            x,y=pos(i)
            X,Y=pos(j)
            if (v[31]|v[32])&(1<<k):x+=4;X+=4;y+=3;Y+=3
            d.line((x,y,X,Y),'#20212c',4)
            for r in (.25,.75):
                cx=x+r*(X-x)
                cy=y+r*(Y-y)
                dx,dy=(Y-y)*.17,(x-X)*.17
                d.line((cx-dx,cy-dy,cx+dx,cy+dy),'#171924',3)
    for i in labels:
        if i not in nation:continue
        disk(i,10 if i in access.routes else 7,'#ffd476' if i in access.routes else '#fff7d3')
        x,y=pos(i)
        if i in access.routes:disk(i,4,'#173647')
        if a[i][38]&2:txt(x,y-11,'+',25,'#fff',True,'mm',2)
    txt(70,221,'N',30,bold=True,anchor='mm')
    d.polygon([(70,250),(56,310),(70,295),(84,310)],fill='#fff1c9')
    for j in range(4):
        d.rectangle((3000+125*j,1986,3235+125*j,1997),'#ffe4a4' if j%2==0 else '#7598a4')
    for j,t in enumerate(['0','50','100 km']):txt(3000+j*250,2028,t,24,anchor='mm')
    for j,(color,t) in enumerate([('#fff3bf','Road'),('#ff9a47','Main highway'),('#242531','Railway'),('#9d164e','Border'),('#438dbf','River'),('#ffd476','Port'),('#40859a','Shallows')]):
        x=54+j*400
        d.rectangle((x,2159,x+42,2183),color,outline='#b3c6c7')
        txt(x+58,2170,t,30)
    txt(3580,2170,'NATURAL EARTH   /   AWS   /   GADM   /   GEONAMES',23,'#86bec7',False,'rm')
    buf=io.BytesIO()
    img.save(buf,format='PNG')
    encoded=base64.b64encode(buf.getvalue()).decode()
    # Rank labels. Keep town markers and previously placed text clear.
    boxes=[(x-9,y-10,x+9,y+9) for x,y,t,c,*_ in data if t and c]
    layout=[]
    for i,t in sorted(labels.items(),key=lambda kv:('1203'.index(kv[1][1]),kv[0] not in access.routes,kv[0])):
        x,y=pos(i)
        size={'1':36,'0':26,'2':30,'3':20}[t[1]]
        if i in access.routes:size=max(size,25)
        col='#8ddcff' if t.startswith('#2') else '#ffe087'
        s=t[2:]
        tw=round(font(size,True).getlength(s)/2)+6
        th=size//2+5
        spots=[(x+u*(tw+9),y+v*(th+10)) for u,v in [(1,0),(-1,0),(0,-1),(0,1),(1,-1),(-1,1),(1,1),(-1,-1)]]
        if i not in nation:spots.insert(0,(x,y))
        for cx,cy in spots:
            if not (40+tw<cx<w-40-tw and 160+th<cy<2070-th):continue
            if any(cx+tw>l and cx-tw<r and cy+th>top and cy-th<b for l,top,r,b in boxes):continue
            boxes.append((cx-tw,cy-th,cx+tw,cy+th))
            txt(cx,cy,s,size,col,True,'mm',3)
            layout.append([i,cx,cy,size,col])
            break
    for i in sorted(labels.keys()-{row[0] for row in layout}):
        x,y=pos(i)
        layout.append([i,x,y-21,16,'#8ddcff' if i not in nation else '#ffe087'])
    img.save(out/(name+'.png'))
    payload=dict(cells=data,labels=layout,routes=access.routes,normal=sorted(access.normal-access.routes.keys()),
                 amph=sorted(access.amphibious_only))
    template=Path(__file__).with_name('preview.html').read_text('utf8')
    (out/(name+'.html')).write_text(template.replace('__IMG__',encoded).replace('__DATA__',json.dumps(payload,ensure_ascii=False,separators=(',',':'))),'utf8')
    print('indexed labels',len(layout))
