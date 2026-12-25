"""Offline printable overview and an explorable hex/formation viewer."""
import base64,json,math
from PIL import Image, ImageDraw, ImageFont
from .north_map import H

def preview(m,army,out,plans):
    scale=32
    w,h=2280,1990
    im=Image.new('RGB',(w,h),'#224859')
    dr=ImageDraw.Draw(im)
    def pt(i):
        x,y=m.xy(i)
        return round(41+scale*.8660254*x),round(59+scale*y-16*(x%2))
    def font(size,bold=False):
        try:return ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf',size)
        except OSError:return ImageFont.load_default(size=size)
    def hexagon(i):
        x,y=pt(i)
        return [(round(x+18.7*math.cos(k*math.pi/3)),round(y+18.7*math.sin(k*math.pi/3))) for k in range(6)]
    def label(x,y,s,size,fill,stroke,bold=False):
        dr.text((x,y),s,font=font(size,bold),fill=fill,stroke_width=2,stroke_fill=stroke,anchor='mm')
    for i,r in enumerate(m.a):
        color=('#316479' if r[11] else '#6da3ae' if r[10] else '#78865e' if r[27] else
               '#a2b299' if r[8] else '#b49e79' if r[5] else '#dad4ad' if r[12] else '#e4dbbc')
        dr.polygon(hexagon(i),fill=color,outline='#427385' if i in m.water else '#c6bf9e')
    for layer in [22,23,25,31,32,33,43]:
        for i,r in enumerate(m.a):
            if not r[layer]:continue
            x,y=pt(i)
            for d,j in enumerate(m.nb[i]):
                if not r[layer]>>d&1:continue
                ang=(d*60-90)*math.pi/180
                v=(x+16*math.cos(ang),y+16*math.sin(ang))
                if layer==43:
                    if i in m.red:
                        dx,dy=9*math.sin(ang),-9*math.cos(ang)
                        dr.line((v[0]+dx,v[1]+dy,v[0]-dx,v[1]-dy),'#9b3a31',5)
                else:
                    ink={22:'#438aa4',23:'#357799',25:'#245a78',31:'#be986f',32:'#bf7144',33:'#605d52'}[layer]
                    dr.line((x,y,*v),ink,{22:3,23:6,25:6,31:2,32:4,33:2}[layer])
                    if layer==33:
                        qx,qy=(x+v[0])/2,(y+v[1])/2
                        dr.line((qx-2*math.sin(ang),qy+2*math.cos(ang),qx+2*math.sin(ang),qy-2*math.cos(ang)),ink,1)
    for i,r in enumerate(m.a):
        x,y=pt(i)
        if r[14] or r[15]:
            a=9 if r[15] else 5
            dr.rectangle((x-a,y-a,x+a,y+a),'#5b4439','#fff4db',2)
        if r[38]&1:dr.ellipse((x-7,y-7,x+7,y+7),'#143d54','#fff0c9',3)
        if r[38]&2:
            dr.line((x-8,y,x+8,y),'#3b3632',3)
            dr.line((x,y-8,x,y+8),'#3b3632',3)
    occupied=[]
    for i,name in sorted(m.labels.items(),key=lambda kv:-m.a[kv[0]][44]):
        x,y=pt(i)
        water=name.startswith('#2')
        large=name.startswith('#1')
        size=24 if large else 18 if water or m.a[i][44]>=8 else 15
        labeltext=name[2:]
        width=dr.textlength(labeltext,font=font(size,True))
        def position():
            for dy in (-19,19,-35,35,-50,50):
                for dx in (0,30,-30,65,-65,100,-100):
                    u=max(width/2+6,min(w-6-width/2,x+dx))
                    v=y+dy
                    box=(u-width/2-4,v-size/2-2,u+width/2+4,v+size/2+2)
                    if box[1]<8 or box[3]>h-8:continue
                    if not any(b[0]<box[2] and b[2]>box[0] and b[1]<box[3] and b[3]>box[1] for b in occupied):
                        occupied.append(box)
                        return u,v
            return x,y-16
        u,v=position()
        if abs(u-x)>20 or abs(v-y)>20:dr.line((x,y,u,v),'#544f46',1)
        label(u,v,labeltext,size,'#b8eeff' if water else '#fff4c1','#19435b' if water else '#3c392e',True)
    dr.rectangle((34,h-69,291,h-17),'#1b3845')
    label(251,h-43,'25 km',17,'white','#1b3845',True)
    dr.line((48,h-43,208,h-43),'white',3)
    for x in range(48,209,32):dr.line((x,h-49,x,h-37),'white',2)
    title=army.doc.find('HEADER').get('name')
    png=out/(title+'.png')
    im.save(png)
    data={'xy':[pt(i) for i in range(len(m.a))],'labels':{i:k[2:] for i,k in m.labels.items()},
          'units':army.units,'points':[r[44] for r in m.a],'side':[r[39] for r in m.a],
          'landings':[1 if i in m.access.normal else 2 if i in m.access.amphibious_only else 0 for i in range(len(m.a))],
          'routes':[[[m.loc[v.replace('_',' ')] for v in r[k].split()] for k in ['Core','Flank','Reserve']] for r in plans]}
    doc=HTML.replace('@@IMAGE@@',base64.b64encode(png.read_bytes()).decode()).replace('@@DATA@@',json.dumps(data,ensure_ascii=False).replace('</','<\\/'))
    (out/(title+'.html')).write_text(doc.replace('Hamburg 1989 Meta/',title+' Meta/'),encoding='utf8')

HTML="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>北德战役 · Hamburg 1989</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f1e8;color:#1b3137;font:15px/1.6 "Microsoft YaHei",sans-serif}header{padding:15px 24px;background:#132f39;color:white;display:flex;align-items:center;justify-content:space-between;gap:16px}h1{font-size:23px;letter-spacing:1px;margin:0}header span{color:#c6dddf}small{font-size:12px;color:#657671}header small{color:#f2ca82;letter-spacing:3px}main{display:grid;grid-template-columns:minmax(0,1fr) 335px;height:calc(100vh - 89px)}section{overflow:auto;background:#254f62}canvas{display:block;width:100%;cursor:crosshair}aside{padding:20px;overflow:auto}button,select{font:inherit;color:inherit;background:#fffdf8;border:1px solid #c2ccc6;border-radius:5px;padding:5px 10px}button{cursor:pointer}button:hover{background:#daebe7}input{accent-color:#17635d}input[type=range],select{width:100%}hr{border:0;border-top:1px solid #cbd0c5;margin:16px 0}label{display:inline-block;margin:5px 6px 4px 0}b,strong{color:#203940}p{margin:6px 0 12px}.red{color:#a43a2f}.blue{color:#195485}#details{font-size:13px;white-space:pre-wrap;overflow-wrap:anywhere}.info{padding:12px 0;border-top:1px solid #c8cabc}a{color:#23635f}#read{min-height:50px}h2{font-size:17px;margin:8px 0}@media(max-width:800px){main{display:flex;flex-direction:column;height:auto}section{max-height:65vh}header{flex-wrap:wrap}aside{height:auto}}
</style>
<header><div><small>NORTHERN PASSAGE　/　1989</small><h1>汉堡与石勒苏益格-荷尔斯泰因</h1></div><span>架空测试版　·　5 km / 格　·　24 天</span></header>
<main><section><canvas id="board" width="2280" height="1990"></canvas></section>
<aside><button id="minus">−</button> <button id="fit">适宽</button> <button id="plus">＋</button>　<small>点击格子查看编制</small>
<hr><strong>计划入场　<span id="day"></span></strong>
<input type="range" min="1" max="24" value="1" id="turn">
<div id="totals"></div><small>显示截至当日的计划入场位置，不模拟战斗和移动。</small>
<p><label><input id="forces" type="checkbox" checked>部署</label><label><input id="shore" type="checkbox">登陆格</label><label><input id="score" type="checkbox">分值</label></p>
<select id="plan"><option value="-1">关闭目标路线</option></select>
<p><small>实线为主线，虚线为侧翼，点线为预备队。圆点为港口，十字为机场。登陆格中白色为常规，金色为仅两栖。</small></p>
<div id="read"></div><div id="details"></div><hr>
<a href="OOB.csv">部队表</a>　<a href="Plans.csv">五轨事件</a>　<a href="Hamburg 1989 Meta/00 资料索引.html">来源</a>
<p><small>林地、农田和潮滩为示意。道路使用现代地理底图修订，未完成逐线历史复原。</small></p>
</aside></main>
<script>
const D=@@DATA@@, by=id=>document.getElementById(id),c=by('board'),ctx=c.getContext('2d'),im=new Image(),ink=['','#ac3b31','#184d7d'];
let z=1,pick=-1,visible=[];
['华约 · 易北河','华约 · 沿海','华约 · 湖区','华约 · 桥头','华约 · 屏障','北约 · 警戒线','北约 · 海湾','北约 · 弧线','北约 · 南翼','北约 · 运河'].forEach((v,i)=>by('plan').add(new Option(v,i)));
function draw(){
ctx.drawImage(im,0,0);const t=Number(by('turn').value);by('day').textContent='9 月 '+t+' 日';
visible=D.units.filter(u=>u[7]<=t);const stacks={};for(const u of visible){(stacks[u[8]*60+u[9]]??=[]).push(u)}
let n=visible.filter(u=>u[0]===1).length;by('totals').innerHTML='<b class="red">华约 '+n+'</b>　<b class="blue">北约 '+(visible.length-n)+'</b>　共 '+visible.length+' 支';
ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 17px Arial';
D.xy.forEach(([x,y],i)=>{if(by('shore').checked&&D.landings[i]){ctx.fillStyle=D.landings[i]===1?'white':'#ffb431';ctx.fillRect(x-5,y-5,10,10)}
if(by('forces').checked&&stacks[i]){ctx.lineWidth=2;ctx.strokeStyle='white';ctx.fillStyle=ink[stacks[i][0][0]];ctx.fillRect(x-13,y-10,26,20);ctx.strokeRect(x-13,y-10,26,20);ctx.fillStyle='white';ctx.fillText(stacks[i].length,x,y+1)}
if(by('score').checked&&D.points[i]){ctx.fillStyle='#142e39';ctx.fillRect(x-14,y-11,28,22);ctx.fillStyle='#ffde8c';ctx.fillText(D.points[i],x,y)}
});
let p=Number(by('plan').value);
if(p>=0)D.routes[p].forEach((a,j)=>{ctx.strokeStyle=ink[p<5?1:2];ctx.lineWidth=6;ctx.setLineDash([[],[15,9],[5,8]][j]);ctx.beginPath();a.forEach((i,n)=>ctx[n?'lineTo':'moveTo'](...D.xy[i]));ctx.stroke();ctx.setLineDash([]);a.forEach((i,n)=>{let [x,y]=D.xy[i];ctx.fillStyle=ctx.strokeStyle;ctx.beginPath();ctx.arc(x,y,12,0,2*Math.PI);ctx.fill();ctx.fillStyle='white';ctx.fillText(n+1,x,y)})});
if(pick>=0){let [x,y]=D.xy[pick];ctx.lineWidth=5;ctx.strokeStyle='#ffe376';ctx.beginPath();ctx.arc(x,y,19,0,2*Math.PI);ctx.stroke();
by('read').textContent=(D.labels[pick]||'未命名格')+' · '+Math.floor(pick/60)+','+pick%60+' · '+D.points[pick]+' 分';
by('details').textContent=(stacks[pick]||[]).map(u=>u[1]+' / '+u[2]+' / '+u[4]+'  T'+u[7]+'\\n'+u[14].split(' | ').join(' · ')).join('\\n\\n')||'本格无计划入场单位。'}}
c.onclick=e=>{let r=c.getBoundingClientRect(),x=(e.clientX-r.left)*c.width/r.width,y=(e.clientY-r.top)*c.height/r.height,b=Infinity;D.xy.forEach(([a,d],i)=>{let s=(x-a)**2+(y-d)**2;if(s<b){b=s;pick=i}});draw()};
for(const id of ['turn','forces','score','shore','plan'])by(id).oninput=draw;
for(const id of ['plus','minus','fit'])by(id).onclick=()=>{z=id==='fit'?1:Math.max(1,Math.min(4,z*(id==='plus'?1.35:1/1.35)));c.style.width=(z*100)+'%'};
im.onload=draw;im.src='data:image/png;base64,@@IMAGE@@';
</script></html>"""
