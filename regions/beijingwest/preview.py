"""Render the read-back edge masks into independent offline layers."""
import base64, io, json, math
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from src.edge_terrain import DIRECTIONS, HYDRO, ROAD, RAIL, mask


def render(out,name,W,H,keys,nb,a,zone,altitude,labels,chinese,terminals,cliffs):
    step=54
    dx=math.sqrt(3)*step/2
    w,h=2560,3060
    layers={k:Image.new('RGBA',(w,h)) for k in ['底图','水系','道路','铁路','区界','断崖','接水与出图','地名']}
    base=layers['底图']
    d=ImageDraw.Draw(base)
    d.rectangle((0,0,w,h),fill='#102b35')
    @lru_cache(None)
    def font(sz):
        for fam in ['msyhbd.ttc','DejaVuSans-Bold.ttf']:
            try:return ImageFont.truetype(fam,sz)
            except OSError:pass
        return ImageFont.load_default(size=sz)
    def text(x,y,t,size,col='#f8edcf',anchor='lm',halo=0):
        d.text((x,y),t,font=font(size),fill=col,anchor=anchor,stroke_width=halo,stroke_fill='#142e34')
    def pos(i):
        x,y=keys[i]
        return (w/2+(x-25.5)*dx,211+(y-x%2*.5)*step)
    def point(i,k,r):
        x,y=pos(i)
        return x+math.sin(k*math.pi/3)*r,y-math.cos(k*math.pi/3)*r
    def circle(x,y,r,c):
        d.ellipse((x-r,y-r,x+r,y+r),fill=c,outline='#102b35',width=2)
    text(56,71,'门头沟  /  延庆',60)
    text(565,77,'北京西北部     ·     2026',33,'#9cd0c6')
    text(w-56,74,'TOAW IV    /    52 × 50    /    2.5 km per hex     ·     01',32,'#e3be83','rm')
    colors={10:('#5da3c0','浅水'),15:('#c57a58','密集城区'),14:('#e4b186','城镇'),6:('#978367','山地'),5:('#afb085','丘陵'),8:('#749d93','沼泽'),27:('#719578','森林'),28:('#a1ba83','疏林'),12:('#dbcf95','农田')}
    cells=[]
    for i,v in enumerate(a):
        x,y=pos(i)
        fill=next((c for k,(c,t) in colors.items() if v[k]),'#d5ceb2')
        if v[6]:
            shade=int(min(48,altitude[i]/37))
            fill=(167-shade,148-shade,121-shade//2)
        if v[41]&8:fill=Image.blend(Image.new('RGB',(1,1),fill),Image.new('RGB',(1,1),'#abbaba'),.38).getpixel((0,0))
        d.polygon([point(i,k+.5,step/math.sqrt(3)) for k in range(6)],fill=fill,outline='#717762',width=1)
        attrs=[t for k,(_,t) in colors.items() if v[k]]
        if v[38]&4:attrs.append('山峰')
        if v[38]&2:attrs.append('机场')
        if v[41]&8:attrs.append('受限区域 1')
        lines=[]
        for k,t in [(22,'河流'),(23,'大河'),(24,'运河'),(31,'公路'),(32,'高级公路'),(33,'铁路'),(19,'断崖'),(20,'大断崖')]:
            if v[k]:lines.append(t+' '+'、'.join(DIRECTIONS[j] for j in range(6) if v[k]>>j&1))
        cells.append([round(x),round(y),zone[i],chinese.get(i,''),labels.get(i,''),round(altitude[i]),' · '.join(attrs) or '平地',lines,[]])
    for i,near in enumerate(nb):
        for k,j in enumerate(near):
            for group,t,c,size in [(HYDRO,'水系','#15739f',9 if a[i][23] else 6),(ROAD,'道路','#c45421' if a[i][32] else '#fff4d4',6),(RAIL,'铁路','#243638',4)]:
                if not mask(a[i],group)>>k&1:continue
                d=ImageDraw.Draw(layers[t])
                end=point(i,k,step/2)
                start=pos(i)
                if group==ROAD and mask(a[i],HYDRO)>>k&1:
                    off=point(i,k+1.5,(1 if k<3 else -1)*-7)
                    end=tuple(v+b-s for v,b,s in zip(end,off,start))
                    start=off
                if group==RAIL and (mask(a[i],ROAD)|mask(a[i],HYDRO))>>k&1:
                    off=point(i,k+1.5,(1 if k<3 else -1)*6)
                    end=tuple(v+b-s for v,b,s in zip(end,off,start))
                    start=off
                if group==ROAD:d.line([start,end],'#725842',9)
                d.line([start,end],c,size)
                if group==RAIL:
                    for f in (.25,.75):
                        u,v=(s+(e-s)*f for s,e in zip(start,end))
                        X,Y=math.cos(k*math.pi/3)*6,math.sin(k*math.pi/3)*6
                        d.line((u-X,v-Y,u+X,v+Y),c,3)
            if j>i and a[i][43]>>k&1:
                d=ImageDraw.Draw(layers['区界'])
                main=a[i][41]!=a[j][41]
                d.line([point(i,k-.5,31.2),point(i,k+.5,31.2)],'#a81b4e' if main else '#99476c',6 if main else 3)
    d=ImageDraw.Draw(layers['断崖'])
    for i,k,j,slot,s,r in cliffs:
        major=slot==20
        c='#fff1bc' if major else '#432f29'
        p,q=point(i,k-.5,31.2),point(i,k+.5,31.2)
        if major:d.line([p,q],'#542527',12)
        d.line([p,q],c,5 if major else 4)
        for f in (.22,.5,.78):
            x,y=(u+(v-u)*f for u,v in zip(p,q))
            e=(x+math.sin(k*math.pi/3)*10,y-math.cos(k*math.pi/3)*10)
            if major:d.line([(x,y),e],'#542527',8)
            d.line([(x,y),e],c,3)
        cells[i][-1].append(f'向{DIRECTIONS[k]}降至 {keys[j]}，400 米内降 {s} 米，两侧差 {r} 米')
        cells[j][-1].append(f'{keys[i]} 为高侧，'+('大断崖' if major else '断崖'))
    d=ImageDraw.Draw(layers['接水与出图'])
    for (i,group),(k,kind,n) in terminals.items():
        x,y=point(i,k,step/2)
        if kind=='接水':circle(x,y,8,'#7af6ff')
        else:
            c='#67d6fa' if group==HYDRO else '#ffbb60' if group==ROAD else '#e8eae3'
            r=36 if group==HYDRO else 44 if group==ROAD else 52
            d.line([point(i,k,27),point(i,k,r)],c,5)
            d.polygon([point(i,k,r+5),point(i,k-.16,r-5),point(i,k+.16,r-5)],fill=c,outline='#183340')
        cells[i][-1].append(f'{kind} · {DIRECTIONS[k]} · {n}')
    d=ImageDraw.Draw(layers['地名'])
    boxes=[]
    for i,t in sorted(labels.items(),key=lambda e:('1203'.index(e[1][1]),zone[e[0]] not in ('门头沟区','延庆区'),e[0])):
        x,y=pos(i)
        label=chinese[i].replace('（城子）','').removesuffix('镇').removesuffix('乡')
        sz={'1':42,'2':32,'0':31,'3':24}[t[1]]
        r=font(sz).getlength(label)/2+8
        if a[i][38]&4:text(x,y,'▲',20,'#ffdb85','mm',2)
        elif a[i][38]&2:text(x,y,'✚',23,'#fff','mm',2)
        elif not a[i][10]:circle(x,y,5,'#ffeaa2')
        for cx,cy in [(x,y-26),(x,y+24),(x+r+6,y),(x-r-6,y)]:
            if cx-r<44 or cx+r>w-44 or cy<170 or cy>2890:continue
            if any(abs(cx-u)<r+rr and abs(cy-v)<(sz+ss)/2+8 for u,v,rr,ss in boxes):continue
            boxes.append((cx,cy,r,sz))
            text(cx,cy,label,sz,'#82e4ff' if t.startswith('#2') else '#ffdf7f','mm',3)
            break
    d=ImageDraw.Draw(base)
    for j,(c,t) in enumerate([('#a81b4e','北京市界'),('#1f91c3','水系'),('#7af6ff','接水'),('#fff4d4','公路'),('#d65d22','高级公路'),('#243638','铁路'),('#432f29','断崖'),('#fff1bc','大断崖')]):
        x=65+j*251
        d.rectangle((x,2953,x+42,2979),c,outline='#f3efcf')
        text(x+55,2965,t,28)
    d.line((2180,2966,2396,2966),'#f3efcf',7)
    text(2288,2929,'10 km',25,anchor='mm')
    text(2496,2966,'北 ↑',25,anchor='rm')
    text(65,3020,'格边短齿朝低侧    ·    图外箭头表示线路延伸    ·    市外为受限区域 1',23,'#aad1cd')
    result=base.copy()
    payload=[]
    for layer,img in layers.items():
        if img!=base:result.alpha_composite(img)
        buf=io.BytesIO()
        img.save(buf,format='PNG')
        payload.append([layer,base64.b64encode(buf.getvalue()).decode()])
    result.convert('RGB').save(out/(name+'.png'))
    template=Path(__file__).with_name('preview.html').read_text('utf8')
    (out/(name+'.html')).write_text(template.replace('__DATA__',json.dumps([cells,payload],ensure_ascii=False,separators=(',',':'))),'utf8')
