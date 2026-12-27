"""Printable objective-track sheets drawn from the exact tracks used by the OOB."""
from collections import defaultdict
from functools import lru_cache
from math import pi, cos, sin, hypot
from PIL import Image, ImageDraw, ImageFont
from .north_map import H
from .north import table

INK = '#132e3c'
PAPER = '#fcfbf6'
TEXT = '#415c66'
COL = {1:'#b92736', 2:'#1354a0'}
S = 2
MW, MH = 2400, 2100
SW, TOP = 1350, 154
PAGE = (MW+SW, TOP+MH+96)


@lru_cache(None)
def font(size, strong=False):
    for family in (('msyhbd.ttc','Dengb.ttf','NotoSansCJK-Bold.ttc') if strong else
                   ('msyh.ttc','Deng.ttf','NotoSansCJK-Regular.ttc')):
        try:
            return ImageFont.truetype(family, size*S)
        except OSError:
            pass
    raise OSError('Install a CJK font for the Chinese plan sheets')


def point(i):
    x,y = divmod(i,H)
    return (45+x*33.6*.8660254, TOP+60+y*33.6-16.8*(x%2))


def scale(p):
    return tuple(round(v*S) for v in p)


def pen(draw):
    def label(x,y,t,size=25,color=INK,bold=False,anchor='lm',halo=0,stroke=PAPER):
        draw.text(scale((x,y)),t,fill=color,font=font(size,bold),anchor=anchor,
                  stroke_width=round(S*halo),stroke_fill=stroke)
    def line(pts,c,w=1):
        draw.line(list(map(scale,pts)),fill=c,width=round(S*w),joint='curve')
    def dot(x,y,r,c,edge=None,w=1):
        draw.ellipse(scale((x-r,y-r,x+r,y+r)),fill=c,outline=edge,width=round(w*S))
    return label,line,dot


def backdrop(m):
    img = Image.new('RGB',scale(PAGE),PAPER)
    draw = ImageDraw.Draw(img)
    label,line,dot = pen(draw)
    draw.rectangle(scale((0,TOP,MW,TOP+MH)),fill='#adcfd9')
    for i,r in enumerate(m.a):
        x,y=point(i)
        col=('#adcfd9' if r[11] else '#c0dfe0' if r[10] else '#bccfc1' if r[8]
             else '#d0dbc6' if r[27] else '#e8dfc8' if r[5] else '#f1eddd')
        poly=[scale((x+19.7*cos(k*pi/3),y+19.7*sin(k*pi/3))) for k in range(6)]
        draw.polygon(poly,fill=col,outline='#a9cad2' if i in m.water else '#e0dfd2')
    for layer in [31,32,22,23,25,43]:
        for i,r in enumerate(m.a):
            if not r[layer]:continue
            x,y=point(i)
            for d,j in enumerate(m.nb[i]):
                if j<0 or not r[layer]>>d&1:continue
                X,Y=point(j)
                u,v=(x+X)/2,(y+Y)/2
                if layer==43:
                    dx,dy=(Y-y)*.23,(x-X)*.23
                    line([(u-dx,v-dy),(u+dx,v+dy)],'#735e47' if r[39]!=m.a[j][39] else '#66558d',3)
                else:
                    c,w={31:('#cebea4',1.4),32:('#c3a582',2.3),22:('#87b7ca',2.8),
                         23:('#74a8c0',4),25:('#65a3bf',7)}[layer]
                    line([(x,y),(u,v)],c,w)
    for i,r in enumerate(m.a):
        x,y=point(i)
        if r[14] or r[15]:dot(x,y,6 if r[15] else 3,'#817a6c')
        if r[38]&1:dot(x,y,6,PAPER,'#276577',3)
        if r[38]&2:
            line([(x-8,y),(x+8,y)],INK,3)
            line([(x,y-8),(x,y+8)],INK,3)
    draw.rectangle(scale((0,0,MW+SW,TOP-1)),fill=INK)
    draw.rectangle(scale((0,TOP+MH,MW+SW,PAGE[1])),fill=INK)
    label(54,TOP+MH+46,'目标点编号见右表    /    实线箭头为目标先后，虚线箭头为空降或登陆投送。连线不表示实际行军或航行路线。',27,'white')
    label(MW+SW-52,TOP+MH+46,'同号方案并列对照    ·    双方 PO 可独立切换轨迹',27,'#bcd8dc',anchor='rm')
    label(130,TOP+103,'N',32,INK,True,'mm')
    draw.polygon([scale(p) for p in [(130,TOP+135),(111,TOP+196),(130,TOP+182),(149,TOP+196)]],fill=INK)
    for x in (75,243,411):line([(x,TOP+MH-88),(x,TOP+MH-62)],INK,4)
    line([(75,TOP+MH-75),(411,TOP+MH-75)],INK,6)
    label(75,TOP+MH-117,'0',24)
    label(243,TOP+MH-117,'25',24,anchor='mm')
    label(411,TOP+MH-117,'50 km',24,anchor='mm')
    return img


def groups(army,n):
    routes={1:defaultdict(list),2:defaultdict(list)}
    missions={r['Name']:r.get('Mission','') for r in army.roster}
    seen=set()
    for s,name,num,role,route,xy in army.tracks:
        if num!=n:continue
        points=tuple(int(x)*H+int(y) for x,y in (p.split(',') for p in xy.split()))
        category=missions[name] or role
        if role=='air':
            assert not points
            points=tuple(dict.fromkeys(u[8]*H+u[9] for u in army.units if (u[0],u[2])==(s,name)))
        assert points and (s,name) not in seen
        seen.add((s,name))
        style=category if category in ('air','drop','landing','border','cover','garrison','sea') else 'land'
        routes[s][style,points].append(name)
    assert seen=={(s,name) for s,name,*_ in army.manifest}
    return routes


def arrows(draw,paths):
    label,line,dot=pen(draw)
    edges=set()
    for s,table in paths.items():
        for (style,pts),names in table.items():
            if style=='air':continue
            for k,(a,b) in enumerate(zip(pts,pts[1:])):
                edges.add((s,a,b,style if k==0 and style in ('drop','landing') else ''))
    obstacles=[]
    for s,a,b,kind in sorted(edges,key=lambda e:(not e[3],e)):
        x,y=point(a)
        X,Y=point(b)
        length=hypot(X-x,Y-y)
        dx,dy=(X-x)/length,(Y-y)/length
        bend=0
        if kind=='landing':bend=length*.34
        elif kind=='drop':bend=length*(-.17 if y>TOP+1350 else .16)
        elif any(c!=s and {a,b}=={i,j} for c,i,j,_ in edges):
            bend=19 if (s==1)==(a<b) else -19
        def at(t):
            off=bend*4*t*(1-t)
            return (x+t*(X-x)-dy*off,y+t*(Y-y)+dx*off)
        tint=COL[s]
        width=7 if kind else 6
        count=max(12,int(length/3))
        curve=[at(j/count) for j in range(count+1)]
        obstacles.extend(curve[::5])
        for color,w in [(PAPER,width+4),(tint,width)]:
            if kind:
                for j in range(0,count,10):line(curve[j:j+7],color,w)
            else:line(curve,color,w)
        for frac in ([.3,.72] if length>530 else [.52]):
            cx,cy=at(frac)
            ax,ay=at(frac+.01)
            norm=hypot(ax-cx,ay-cy)
            ux,uy=(ax-cx)/norm,(ay-cy)/norm
            size=min(15,max(6,(length-25)/3))
            for z,col in ((size+2.8,PAPER),(size,tint)):
                draw.polygon([scale((cx+ux*z*d-uy*z*q,cy+uy*z*d+ux*z*q))
                              for d,q in ((1.2,0),(-.8,.86),(-.8,-.86))],fill=col)
    return obstacles

def annotate(m,draw,paths,obstacles):
    label,line,dot=pen(draw)
    sides=defaultdict(set)
    for s,table in paths.items():
        for kind,pts in table:
            for i in pts:sides[i].add(s)
    numbers={i:f'{n:02d}' for n,i in enumerate(sorted(sides,key=lambda i:point(i)[::-1]),1)}
    boxes=[(60,TOP+56,191,TOP+210),(40,TOP+MH-170,461,TOP+MH)]
    for i,key in numbers.items():
        x,y=point(i)
        boxes.append((x-22,y-22,x+22,y+22))
        c=COL[min(sides[i])]
        dot(x,y,19,PAPER,c,4)
        if len(sides[i])==2:
            draw.arc(scale((x-19,y-19,x+19,y+19)),90,270,fill=COL[2],width=4*S)
        label(x,y-1,key,19,INK,True,'mm')
    for i in sorted(m.labels,key=lambda j:(j not in numbers,-m.a[j][44],j)):
        x,y=point(i)
        name=m.labels[i][2:]
        water=m.labels[i].startswith('#2')
        if i not in numbers and m.a[i][44]<6 and name not in ('North Sea','Baltic Sea','Kiel Bay','Elbe','Lubeck Bay'):continue
        size=29 if m.a[i][44]>=15 else 23 if i in numbers else 21
        if water and 'Sea' in name:size=35
        width=font(size,True).getlength(name)/S
        candidates=[]
        for level in range(4 if i in numbers else 1):
            for dx,dy in [(0,-40),(0,40),(width/2+28,0),(-width/2-28,0),
                          (width/2,-40),(-width/2,40),(-width/2,-40),(width/2,40)]:
                u=x+dx
                v=y+dy+level*36*(1 if dy>0 else -1)
                box=(u-width/2-5,v-size*.65-3,u+width/2+5,v+size*.65+3)
                l,t,r,b=box
                if l<12 or t<TOP+12 or r>MW-14 or b>TOP+MH-12:continue
                if any(l<c and r>a and t<d and b>z for a,z,c,d in boxes):continue
                hits=sum(l-5<ox<r+5 and t-5<oy<b+5 for ox,oy in obstacles)
                candidates.append((hits*80+hypot(dx,dy)*.16+level*5,u,v,box))
        if not candidates:continue
        cost,u,v,box=min(candidates)
        if cost>60 and i not in numbers:continue
        boxes.append(box)
        if abs(v-y)>54:
            line([(x,y+20*(1 if v>y else -1)),(u,v)],TEXT,1.5)
        label(u,v,name,size,'#42768a' if water else INK if i in numbers else TEXT,
              True,'mm',2.5,'#c6e2e8' if water else PAPER)
    return numbers


def sidebar(draw,army,n,paths,numbers,plans):
    label,line,dot=pen(draw)
    title,red,blue=army.config['briefs'][n-1]
    label(52,75,f'0{n}   /   05',47,'#efc375',True)
    label(344,72,title,62,'white',True)
    label(MW-56,76,'HAMBURG    /    1989     +     目标轨迹',34,'#ccdee2',True,'rm')
    label(MW+48,76,'1989.09.01     ·     5 km / hex     ·     24 回合',33,'white',True)
    label(PAGE[0]-50,76,'北德战役推演',31,'#ccdee2',anchor='rm')
    x=MW+44
    end=PAGE[0]-46
    tags={'land':'地面','garrison':'守备','border':'边防','cover':'掩护','drop':'空降','landing':'登陆','sea':'舰艇','air':'驻场'}
    index=['land','drop','landing','border','cover','garrison','sea','air']
    for s in (1,2):
        table=paths[s]
        top=TOP+(s-1)*MH/2
        tint=COL[s]
        line([(MW,top),(PAGE[0],top)],tint,7)
        side='华约' if s==1 else '北约'
        label(x,top+59,side,46,tint,True)
        label(x+142,top+62,f'{sum(map(len,table.values()))} 个编队',27,TEXT)
        trigger=next(r['Trigger'] for r in plans if int(r['Side'])==s and int(r['Plan'])==n)
        event='第 1 回合启用' if n==1 else '对方占领 '+trigger+' 后切换'
        label(end,top+62,event,28,tint,True,'rm')
        lines=['']
        for c in (red if s==1 else blue):
            if font(30).getlength(lines[-1]+c)>S*(end-x-24) and c not in '，。':lines.append('')
            lines[-1]+=c
        for j,t in enumerate(lines):label(x,top+123+44*j,t,30)
        y=top+123+44*len(lines)+25
        label(x,y,'任务',23,TEXT,True)
        label(x+98,y,'编队  /  共用路线合列',23,TEXT,True)
        label(end,y,'目标点序列  ·  驻场仅标位置',23,TEXT,True,'rm')
        y+=28
        budget=top+MH/2-25-y
        ordered=sorted(table.items(),key=lambda t:index.index(t[0][0]))
        for size in range(26,16,-1):
            entries=[]
            for (kind,pts),names in ordered:
                chain=(' · ' if kind=='air' else ' → ').join(numbers[i] for i in pts)
                span=end-x-132-font(27,True).getlength(chain)/S
                block=['']
                for name in names:
                    sep='   /   ' if block[-1] else ''
                    if font(size).getlength(block[-1]+sep+name)>span*S:
                        block.append(name)
                    else:
                        block[-1]+=sep+name
                entries.append((kind,chain,block,max(30,len(block)*(size+5)+3)))
            spare=budget-sum(item[-1] for item in entries)
            if spare>=0:break
        if spare<0:raise ValueError('Too many formation routes for chart sidebar')
        for kind,chain,block,minimum in entries:
            height=minimum+spare/len(entries)
            line([(x,y),(end,y)],'#d2dcda',1.5)
            mid=y+height/2
            label(x,mid,tags[kind],24,tint,True)
            label(end,mid,chain,27,tint,True,'rm')
            for j,t in enumerate(block):label(x+98,mid+(j-(len(block)-1)/2)*(size+5),t,size)
            y+=height


def check_points(doc, points):
    """A sheet must account for each actual objective of every formation, in order."""
    marked=defaultdict(list)
    stations=defaultdict(set)
    for track,side,name,kind,j,marker,x,y,label in points:
        key=(side,name,track)
        if kind=='air':
            stations[key].add((x,y))
        else:
            marked[key].append((j,x,y))
    for force in doc.findall('OOB/FORCE'):
        side=int(force.get('ID'))
        for form in force.findall('FORMATION'):
            for track in form.findall('OBJECTIVES'):
                key=side,form.get('NAME'),int(track.get('TRACK'))
                expected=[tuple(int(p.get(k)) for k in ('ID','X','Y')) for p in track]
                if expected:
                    if marked.pop(key,[])!=expected:
                        raise ValueError(f'Chart objectives do not match OOB: {key}')
                else:
                    bases={(int(u.get('X',u.get('GOINGTOX'))),int(u.get('Y',u.get('GOINGTOY'))))
                           for u in form.findall('UNIT')}
                    if stations.pop(key,set())!=bases:
                        raise ValueError(f'Airfield mismatch: {key}')
    if marked or stations:
        raise ValueError('Unexpected tracks in plan charts')


def render(m,army,out,plans):
    base=backdrop(m)
    points=[]
    for n in range(1,6):
        img=base.copy()
        draw=ImageDraw.Draw(img)
        paths=groups(army,n)
        numbers=annotate(m,draw,paths,arrows(draw,paths))
        sidebar(draw,army,n,paths,numbers,plans)
        for side,grouped in paths.items():
            for (kind,seq),names in grouped.items():
                for name in names:
                    for j,i in enumerate(seq,1):
                        points.append([n,side,name,kind,j if kind!='air' else '',numbers[i],
                                       *m.xy(i),m.labels.get(i,'  ')[2:]])
        img.resize(PAGE,Image.Resampling.LANCZOS).save(out/f'Track-{n:02d}.png',dpi=(240,240))
    check_points(army.doc,points)
    table(out/'TrackPoints.csv','Track Force Formation Type Objective Marker X Y Name',points)
