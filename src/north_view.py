"""Offline printable overview and an explorable hex/formation viewer."""
import base64,json,math
from PIL import Image, ImageDraw, ImageFont
from .north_map import H
from .designations import FIELDS

def review_data(m, army):
    plans = army.config['briefs']
    if len(plans) != 5 or any(len(p) != 3 or not all(p) for p in plans):
        raise ValueError('Each of five plans needs a name and two explanations')
    tracks = []
    expected = {(side, name, n) for side, name, *_ in army.manifest for n in range(1,6)}
    for side, name, n, role, route, coords in army.tracks:
        expected.remove((side, name, n))
        points = [int(x)*H+int(y) for x,y in (xy.split(',') for xy in coords.split())]
        if not points and role != 'air':
            raise ValueError(f'Missing route: {name}/{n}')
        tracks.append([side, name, n, route, points])
    if expected:
        raise ValueError(f'Missing formation tracks: {expected}')
    status = {f"{force.get('ID')}/{u.get('ID')}": u.get('STATUS')
              for force in army.doc.findall('OOB/FORCE') for u in force.findall('FORMATION/UNIT')}
    names = {f'{s}/{uid}':dict(zip(FIELDS.split(), fields, strict=True))
             for s,uid,*fields in army.identity_rows}
    return dict(names=names, lift=army.lift, briefs=plans, tracks=tracks, formations=army.manifest, notes=army.config['notes'],
                sea=army.config['sea'], air=army.config['air'], status=status, fort=[r[37] for r in m.a])


def preview(m,army,out):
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
                    if i < j:
                        dx,dy=9*math.sin(ang),-9*math.cos(ang)
                        dr.line((v[0]+dx,v[1]+dy,v[0]-dx,v[1]-dy),'#9b3a31' if r[39]!=m.a[j][39] else '#66558d',5 if r[39]!=m.a[j][39] else 3)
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
          'units':[u + [rule.id, rule.service, *rule.swatch]
                   for u in army.units for rule in [army.colors[u[0],u[3]]]],'points':[r[44] for r in m.a],'side':[r[39] for r in m.a],
          'landings':[1 if i in m.access.normal else 2 if i in m.access.amphibious_only else 0 for i in range(len(m.a))],
          **review_data(m, army)}
    doc=HTML.replace('@@IMAGE@@',base64.b64encode(png.read_bytes()).decode()).replace('@@DATA@@',json.dumps(data,ensure_ascii=False).replace('</','<\\/'))
    (out/(title+'.html')).write_text(doc.replace('Hamburg 1989 Meta/',title+' Meta/'),encoding='utf8')

HTML="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>北德战役 · Hamburg 1989</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f1e8;color:#1b3137;font:15px/1.6 "Microsoft YaHei",sans-serif}header{padding:15px 24px;background:#132f39;color:white;display:flex;align-items:center;justify-content:space-between;gap:16px}h1{font-size:23px;letter-spacing:1px;margin:0}header span{color:#c6dddf}small{font-size:12px;color:#657671}header small{color:#f2ca82;letter-spacing:3px}main{display:grid;grid-template-columns:minmax(0,1fr) 335px;height:calc(100vh - 89px)}section{overflow:auto;background:#254f62}canvas{display:block;width:100%;cursor:crosshair}aside{padding:20px;overflow:auto}button,select{font:inherit;color:inherit;background:#fffdf8;border:1px solid #c2ccc6;border-radius:5px;padding:5px 10px}button{cursor:pointer}button:hover{background:#daebe7}input{accent-color:#17635d}input[type=range],select{width:100%}hr{border:0;border-top:1px solid #cbd0c5;margin:16px 0}label{display:inline-block;margin:5px 6px 4px 0}b,strong{color:#203940}p{margin:6px 0 12px}.red{color:#a43a2f}.blue{color:#195485}#details{font-size:13px;white-space:pre-wrap;overflow-wrap:anywhere}.info{padding:12px 0;border-top:1px solid #c8cabc}a{color:#23635f}#read{min-height:50px}h2{font-size:17px;margin:8px 0}@media(max-width:800px){main{display:flex;flex-direction:column;height:auto}section{max-height:65vh}header{flex-wrap:wrap}aside{height:auto}}
#roster{padding:24px;max-width:1600px;margin:auto}summary{cursor:pointer;font-weight:bold;padding:10px 0}
table{border-collapse:collapse;background:white;width:100%;font-size:14px}td,th{padding:7px 10px;text-align:left;border-bottom:1px solid #dcded9;vertical-align:top}th{background:#e2e9e6}td:first-child{min-width:135px}#paths{font-size:13px}#paths div{margin-bottom:10px}#brief{border-left:3px solid #819595;padding-left:10px}header a{color:#f2ca82}.scroll{overflow:auto}#focus{margin-top:6px}
</style>
<header id="top"><div><small>NORTHERN PASSAGE　/　1989</small><h1>汉堡与石勒苏益格-荷尔斯泰因</h1></div><span>架空测试版　·　5 km / 格　·　24 天</span><a href="#roster">战斗序列与代表算子 ↓</a></header>
<main><section><canvas id="board" width="2280" height="1990"></canvas></section>
<aside><button id="minus">−</button> <button id="fit">适宽</button> <button id="plus">＋</button>　<small>点击格子查看编制</small>
<hr><strong>计划入场　<span id="day"></span></strong>
<input type="range" min="1" max="24" value="1" id="turn">
<div id="totals"></div><small>外框按国家、内条按军种示意，堆叠显示首枚。点格可查每枚的 COLOR。色值以游戏为准。显示计划入场，不模拟战斗和移动。</small>
<p><label><input id="forces" type="checkbox" checked>部署</label><label><input id="shore" type="checkbox">登陆格</label><label><input id="score" type="checkbox">分值</label></p>
<select id="plan"><option value="-1">关闭目标路线</option></select>
<p>独立轨迹图　<a href="Track-01.png" target="_blank">01</a>　<a href="Track-02.png" target="_blank">02</a>　<a href="Track-03.png" target="_blank">03</a>　<a href="Track-04.png" target="_blank">04</a>　<a href="Track-05.png" target="_blank">05</a></p>
<select id="focus"><option value="">全部编队</option></select>
<p><small>红箭头为华约，蓝箭头为北约。编号为路径点，重叠时可单选编队。空军无地面路径时用空心圈标驻场。路径显示全期计划，日期只筛选算子。港口为圆点，机场为十字。登陆格白色为常规，金色为仅两栖。</small></p>
<div id="brief"></div><details><summary>各编队路径点与坐标</summary><div id="paths"></div></details>
<div id="read"></div><div id="details"></div><hr>
<a href="OOB.csv">部队表</a>　<a href="Components.csv">分队编制</a>　<a href="Lift.csv">投送估算</a>　<a href="Borders.csv">边境筑垒</a>　<a href="Designations.csv">番号依据</a>　<a href="CounterColors.csv">兵牌配色</a>　<a href="Objectives.csv">路径点表</a>　<a href="TrackPoints.csv">图上编号对照</a>
<p><small>林地、农田和潮滩为示意。道路使用现代地理底图修订，未完成逐线历史复原。</small></p>
</aside></main>
<article id="roster"><a href="#top">↑ 返回地图</a><h2>战斗序列</h2><p id="notes"></p>
<h2>空海运估算</h2><p>按满编计算，同方同回合同类任务合计检查。游戏内装载和电脑行动需另验。</p><div class="scroll" id="lift"></div><h2>编队</h2><div class="scroll" id="groups"></div>
<h2>番号考证</h2><p id="evidence"></p><details><summary>展开番号、来源和编制取舍</summary><div class="scroll" id="sources"></div></details>
<h2>代表算子</h2>
<p>按阵营、国家、军种、图标、级别和装备组合各选一枚。装备列显示现有量 / 满编量。点击编队名可返回地图查看该编队的计划。</p>
<div class="scroll" id="sample"></div><details><summary>展开全部算子</summary><div class="scroll" id="all"></div></details></article>
<script>
const D=@@DATA@@, by=id=>document.getElementById(id),c=by('board'),ctx=c.getContext('2d'),im=new Image(),ink=['','#ac3b31','#184d7d'];
let z=1,pick=-1,visible=[];
const sides=['','华约','北约'];
D.briefs.forEach(([v],i)=>by('plan').add(new Option((i+1)+' · '+v,i+1)));
by('plan').value='1';
for(const [s,f] of D.formations)by('focus').add(new Option(sides[s]+' · '+f,s+'/'+f));
by('notes').textContent=D.notes+' 第 1 回合运力（华约 / 北约） 空运 '+D.air.join(' / ')+'，海运 '+D.sea.join(' / ')+'。';
function list(id,head,rows){
 const table=document.createElement('table'),titles=table.insertRow();
 for(const title of head.split(' ')){const th=document.createElement('th');th.textContent=title;titles.append(th)}
 for(const [s,f,...items] of rows){
  const row=table.insertRow(),link=document.createElement('a');
  link.href='#top';link.textContent=sides[s]+' · '+f;link.className=s===1?'red':'blue';
  link.onclick=()=>{by('focus').value=s+'/'+f;if(by('plan').value==='-1')by('plan').value='1';draw()};
  row.insertCell().append(link);
  for(const value of items){
  const cell=row.insertCell();
  if(typeof value==='string'&&/^https?:[/][/]/.test(value)){
   const source=document.createElement('a');source.textContent=new URL(value).hostname;
   source.href=value;source.target='_blank';source.rel='noopener noreferrer';cell.append(source);
  }else cell.textContent=value;
 }
 }
 by(id).append(table);
}
list('lift','编队 入场 运力类型 起点 满编估重（吨）',D.lift);
list('groups','阵营与编队 国家 入场 角色 命令 编组基准 算子数',D.formations);
const types=new Set(),sample=[],all=[],sources=[],counts={};
for(const u of D.units){
 const [s,country,f,id,name,icon,size,t,x,y,prof,ready,supply,support,equip,color,service]=u;
 const key=JSON.stringify([s,country,service,icon,size,equip]),i=x*60+y,status=D.status[s+'/'+id];
 const ref=D.names[s+'/'+id];
 if(ref){
  sources.push([s,f,name,ref.Full,ref.Evidence,ref.Basis,ref.URL]);
  counts[ref.Evidence]=(counts[ref.Evidence]||0)+1;
 }
 const row=[s,f,country+' / '+service+' #'+color,ref?name+' · '+ref.Full+'（'+ref.Evidence+'）':name,icon+' · '+size,'T'+t+' ('+x+','+y+')',
 (status==='4'?'E':status==='1'?(icon==='Garrison'?'守备增援':'增援'):status)+' / '+D.fort[i],prof+' / '+ready+' / '+supply,equip];
 if(!types.has(key)){sample.push(row);types.add(key)}all.push(row);
}
by('evidence').textContent='收录 '+sources.length+' 个算子　'+Object.entries(counts).map(([k,v])=>k+' '+v).join('　')+'。番号依据仅说明身份，游戏部署、配属和装备数量另行审阅。';
list('sources','编队 短名 全称 判定 说明 资料',sources);
const head='编队 国家/军种/色号 算子 图标与层级 入场与坐标 状态/筑垒 熟练/战备/补给 装备';
list('sample',head,sample);list('all',head,all);
function describe(parent,text,s){
 const el=document.createElement('div');el.className=s===1?'red':'blue';el.textContent=text;parent.append(el);
}
function paths(){
 const n=Number(by('plan').value),filter=by('focus').value,brief=by('brief'),keys=by('paths');
 brief.replaceChildren();keys.replaceChildren();if(n<1)return;
 for(const s of [1,2])describe(brief,D.briefs[n-1][s],s);
 const dots=[],seen=new Set();
 ctx.save();
 for(const [s,f,plan,names,points] of D.tracks){
  if(plan!==n || (filter && filter!==s+'/'+f))continue;
  const coords=points.length?points:[...new Set(D.units.filter(u=>u[0]===s&&u[2]===f).map(u=>u[8]*60+u[9]))];
  describe(keys,sides[s]+' · '+f+' · '+(names||'驻场，无地面路径')+'　'+coords.map(i=>'('+Math.floor(i/60)+','+i%60+')').join(' → '),s);
  const key=s+'/'+coords.join(',');if(seen.has(key))continue;seen.add(key);
  ctx.strokeStyle=ctx.fillStyle=ink[s];ctx.lineWidth=filter?6:4;
  let prev;
  for(const [j,i] of coords.entries()){
   const [px,y]=D.xy[i],x=px+(filter?0:s===1?-6:6);
   if(prev && points.length){
    const [a,b]=prev,angle=Math.atan2(y-b,x-a);
    ctx.beginPath();ctx.moveTo(a,b);ctx.lineTo(x,y);ctx.stroke();
    ctx.save();ctx.translate(a+.62*(x-a),b+.62*(y-b));ctx.rotate(angle);
    ctx.beginPath();ctx.moveTo(10,0);ctx.lineTo(-9,9);ctx.lineTo(-9,-9);ctx.closePath();ctx.fill();ctx.restore();
   }
   dots.push([s,x,y,points.length?j+1:0]);prev=[x,y];
  }
 }
 for(const [s,x,y,num] of dots){
  ctx.beginPath();ctx.arc(x,y,filter?13:10,0,2*Math.PI);ctx.strokeStyle=ink[s];ctx.lineWidth=3;
  if(!num){ctx.stroke();continue}
  ctx.fillStyle=ink[s];ctx.fill();ctx.fillStyle='white';ctx.fillText(num,x,y);
 }
 ctx.restore();
}
function draw(){
ctx.drawImage(im,0,0);const t=Number(by('turn').value);by('day').textContent='9 月 '+t+' 日';
visible=D.units.filter(u=>u[7]<=t);const stacks={};for(const u of visible){(stacks[u[8]*60+u[9]]??=[]).push(u)}
let n=visible.filter(u=>u[0]===1).length;by('totals').innerHTML='<b class="red">华约 '+n+'</b>　<b class="blue">北约 '+(visible.length-n)+'</b>　共 '+visible.length+' 支';
ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 17px Arial';
D.xy.forEach(([x,y],i)=>{if(by('shore').checked&&D.landings[i]){ctx.fillStyle=D.landings[i]===1?'white':'#ffb431';ctx.fillRect(x-5,y-5,10,10)}
if(by('forces').checked&&stacks[i]){const top=stacks[i][0];
ctx.lineWidth=1;ctx.strokeStyle='#fff';ctx.fillStyle=top[17];ctx.fillRect(x-14,y-11,28,22);ctx.strokeRect(x-14,y-11,28,22);
ctx.fillStyle=top[18];ctx.fillRect(x-10,y-7,20,14);ctx.lineWidth=3;ctx.strokeStyle='#111';
ctx.strokeText(stacks[i].length,x,y+1);ctx.fillStyle='#fff';ctx.fillText(stacks[i].length,x,y+1)}
if(by('score').checked&&D.points[i]){ctx.fillStyle='#142e39';ctx.fillRect(x-14,y-11,28,22);ctx.fillStyle='#ffde8c';ctx.fillText(D.points[i],x,y)}
});
paths();
if(pick>=0){let [x,y]=D.xy[pick];ctx.lineWidth=5;ctx.strokeStyle='#ffe376';ctx.beginPath();ctx.arc(x,y,19,0,2*Math.PI);ctx.stroke();
by('read').textContent=(D.labels[pick]||'未命名格')+' · '+Math.floor(pick/60)+','+pick%60+' · '+D.points[pick]+' 分 · 筑垒 '+D.fort[pick];
by('details').textContent=(stacks[pick]||[]).map(u=>u[1]+' / '+u[16]+' · COLOR '+u[15]+' / '+u[2]+' / '+u[4]+' '+(D.names[u[0]+'/'+u[3]]?.Full||'')+'  T'+u[7]+'\\n'+u[14].split(' | ').join(' · ')).join('\\n\\n')||'本格无计划入场单位。'}}
c.onclick=e=>{let r=c.getBoundingClientRect(),x=(e.clientX-r.left)*c.width/r.width,y=(e.clientY-r.top)*c.height/r.height,b=Infinity;D.xy.forEach(([a,d],i)=>{let s=(x-a)**2+(y-d)**2;if(s<b){b=s;pick=i}});draw()};
for(const id of ['turn','forces','score','shore','plan','focus'])by(id).oninput=draw;
for(const id of ['plus','minus','fit'])by(id).onclick=()=>{z=id==='fit'?1:Math.max(1,Math.min(4,z*(id==='plus'?1.35:1/1.35)));c.style.width=(z*100)+'%'};
im.onload=draw;im.src='data:image/png;base64,@@IMAGE@@';
</script></html>"""
