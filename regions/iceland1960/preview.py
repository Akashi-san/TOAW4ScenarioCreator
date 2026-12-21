"""Offline overview plus a queryable hex sheet. No web or font downloads."""
import base64,json,math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def render(out,name,W,H,keys,a,labels,height,N,lon,lat,coastal=None):
    s=2
    img=Image.new('RGB',(1440*s,1140*s),'#102f40')
    d=ImageDraw.Draw(img)
    def font(sz,bold=False):
        for fam in (['segoeuib.ttf','DejaVuSans-Bold.ttf'] if bold else ['segoeui.ttf','DejaVuSans.ttf']):
            try:return ImageFont.truetype(fam,sz*s)
            except OSError:pass
        return ImageFont.load_default(size=sz*s)
    def text(x,y,t,sz,col='#f8f4df',anchor='lm',bold=False,halo=0):
        d.text((x*s,y*s),t,font=font(sz,bold),fill=col,anchor=anchor,stroke_width=halo*s,stroke_fill='#153448')
    def line(x,y,X,Y,c,w=1):
        d.line((x*s,y*s,X*s,Y*s),fill=c,width=round(w*s))
    def pos(i):
        x,y=keys[i]
        return 720+(x-69)*10.4*math.sqrt(3)/2,139+(y-x%2*.5)*10.4
    def disc(x,y,r,c):
        d.ellipse(((x-r)*s,(y-r)*s,(x+r)*s,(y+r)*s),fill=c)
    palette={'Ocean':'#12394d','Shallows':'#28647a','Lowland':'#a4b68a','Sand':'#ddc692','Barren':'#b7aa8b',
             'Hills':'#888c65','Mountains':'#7e6e5f','Alpine':'#574e49','Ice':'#d9f3f4','Town':'#f8db9f'}
    if coastal:
        access,rows=coastal
        palette['Shallows']='#438aa0'
    cells=[]
    for i,v in enumerate(a):
        x,y=pos(i)
        terrain='Ice' if v[38]&64 else next((t for k,t in [(11,'Ocean'),(10,'Shallows'),(14,'Town'),
            (7,'Alpine'),(6,'Mountains'),(5,'Hills'),(4,'Barren'),(2,'Sand')] if v[k]),'Lowland')
        corners=[(round((x+6.02*math.cos(k*math.pi/3))*s),round((y+6.02*math.sin(k*math.pi/3))*s)) for k in range(6)]
        d.polygon(corners,fill=palette[terrain],outline='#173d50' if v[11] else '#517788' if v[10] else '#ffffff' if terrain=='Ice' else '#817e69')
        cells.append([labels.get(i,'')[2:],terrain,round(float(height[i])) if not (v[10] or v[11]) else None,
                      round(float(lon[i]),3),round(float(lat[i]),3),int(v[38]),int(v[31]),int(v[22])])
    for field,color,width in [(22,'#287ea5',2.2),(31,'#fff0bf',3.6),(31,'#bf4a27',1.8)]:
        for i,v in enumerate(a):
            for k,j in enumerate(N[i]):
                if j>i and v[field]&(1<<k):line(*pos(i),*pos(j),color,width)
    for i,label in labels.items():
        x,y=pos(i)
        if a[i,14]:
            disc(x,y,4.7,'#102d3b')
            disc(x,y,2.8,'#ffcc78' if a[i,38]&1 else '#fff7df')
        if a[i,38]&2:
            text(x,y,'+',21,'#fff', 'mm',True,2)
        if a[i,38]&4:text(x,y,'^',16,'#fff','mm',True,2)
    offsets={'REYKJAVIK':(-13,-5),'Keflavik':(-13,10),'Vik':(0,20),'Vestmannaeyjar':(-15,13),
             'Selfoss':(12,-16),'Borgarnes':(12,-6),'Isafjordur':(-12,-25),'Patreksfjordur':(-15,15),
             'Stykkisholmur':(-14,0),'Holmavik':(-13,-16),'Siglufjordur':(-14,-18),'Akureyri':(-15,-12),
             'Husavik':(12,-4),'Grimsey':(12,-1),'Blonduos':(-12,10),'Raufarhofn':(12,0),
             'Seydisfjordur':(12,-6),'Hofn':(12,5),'Egilsstadir':(-13,0),'Djupivogur':(12,6),
             'Vatnajokull':(0,0),'Hofsjokull':(0,0),'Langjokull':(0,0),'Hekla(1491)':(9,-10),
             'Reykjahlid':(12,6),'Kirkjubaejarklaustur':(0,18)}
    corrected=name.endswith('v03')
    if corrected:
        offsets.update(Thingvallavatn=(13,-6),Thorisvatn=(-13,9),Myvatn=(10,22))
    for i,label in labels.items():
        t=label[2:]
        if t not in offsets:continue
        x,y=pos(i)
        dx,dy=offsets[t]
        if coastal:
            # The interactive sheet still indexes every place.
            if t in {'Siglufjordur','Stykkisholmur','Patreksfjordur'}:
                continue
            x+=dict(Raufarhofn=-39,Husavik=-18,Djupivogur=-32,
                    Borgarnes=22,Reykjahlid=7,Egilsstadir=-14).get(t,0)
            dx,dy={'REYKJAVIK':(28,9),'Keflavik':(-33,-3),'Isafjordur':(-17,-33),
                   'Akureyri':(-20,-12),'Blonduos':(10,24),'Reykjahlid':(0,-18),
                   'Kirkjubaejarklaustur':(-6,-24),'Seydisfjordur':(-23,15),'Djupivogur':(0,-24),
                   'Hofn':(12,24),'Raufarhofn':(0,-33),'Egilsstadir':(0,-18),
                   'Husavik':(0,45),'Borgarnes':(0,-30),'Grimsey':(0,-18),
                   'Vik':(0,24)}.get(t,(dx,dy))
        ice=t.endswith('jokull')
        color='#ffcf81' if t=='REYKJAVIK' else '#ffffff'
        if corrected:
            color='#58d9ff' if label.startswith('#2') else '#ffdf70'
        text(x+dx,y+dy,t.upper() if ice else t,18 if t=='REYKJAVIK' else 13 if ice else 15,
             color,('l' if dx>0 else 'r' if dx<0 else 'm')+'m',True,2)
    sheet='02     /     COASTAL ACCESS' if coastal else '01     /     MAP SHEET'
    if corrected:sheet='03     /     COASTAL ACCESS'
    text(58,35,'TOAW  IV     /     NORTH ATLANTIC                                     '+sheet,13,'#9dced6',bold=True)
    text(55,82,'ICELAND   1960',42,bold=True)
    text(1380,48,'5 km / hex     ·     139 × 85',23,anchor='rm',bold=True)
    text(1380,84,'65° N    19° W      /      Azimuthal equidistant',15,'#b8d4d7','rm')
    line(56,117,1384,117,'#63929b')
    text(1343,184,'N',15,anchor='mm',bold=True)
    line(1343,201,1343,252,'#eef4db',2)
    line(1343,201,1335,221,'#eef4db',2)
    line(1343,201,1351,221,'#eef4db',2)
    bar=1140 if coastal else 1100
    for j in range(4):line(bar+52*j,993,bar+52*(j+1),993,'#eff5e8' if j%2==0 else '#79aaba',6)
    for j,t in enumerate(['0','50','100 km']): text(bar+104*j,975,t,14,anchor='mm')
    line(56,1030,1384,1030,'#63929b')
    for j,t in enumerate(['Shallows','Lowland','Barren','Hills','Mountains','Alpine','Ice']):
        x=58+j*145
        disc(x+7,1065,7,palette[t])
        text(x+23,1065,t,15)
    line(1070,1065,1102,1065,'#f8885c',4)
    text(1114,1065,'Road',15)
    line(1215,1065,1247,1065,'#4ab1e4',4)
    text(1259,1065,'River',15)
    text(58,1106,'Amber dot   /   Anchorage          White dot   /   Town          +   Airfield          ^   Peak',15,'#b8d4d7')
    text(1380,1106,'1959 routes   ·   Natural Earth   ·   AWS Terrain   ·   GeoNames',14,'#b8d4d7','rm')
    png=out/(name+'.png')
    img.save(png)
    if coastal:
        from .v02.layers import export_layers
        export_layers(out,name,img,cells,access,rows,pos,font)
        return
    img.resize((1008,798),Image.Resampling.LANCZOS).save(out.parent/'overview.png')
    html=Path(__file__).with_name('preview.html').read_text('utf8')
    (out/(name+'.html')).write_text(html.replace('__PNG__',base64.b64encode(png.read_bytes()).decode()).replace('__DATA__',json.dumps(cells,separators=(',',':'))),'utf8')
