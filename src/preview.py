import sys,os,json,math
from pathlib import Path
from math import *
def tile(lon,lat,z):
 return ((lon+180)/360*2**z,(1-asinh(tan(radians(lat)))/pi)/2*2**z)
import pickle,numpy as np
pts,keys,a,idx,net,label,audit,altitude=pickle.load(open('build/view','rb'))
from xml.etree import ElementTree as ET
r=ET.parse('Beijing 2.5km.gam').getroot()
assert len(r.findall('MAP/PLACE'))==len(label)
for el,(x,y),v in zip(r.findall('MAP/CELL'),keys,a):
 assert el.get('loc')==f'{x},{y}' and list(map(int,el.get('b')[1:].split('/')))==list(v)
assert len({o.get('loc') for o in r.findall('MAP/PLACE')})==len(label)
assert all((n[:-2] if n.endswith('街道') else n) in label[x*77+y] for c,d,n,x,y,*_ in audit)
print('Verified',len(idx),len(audit),max(len(n.encode()) for n in label.values()))
features={5:'丘陵',6:'山地',8:'沼泽',10:'浅水',12:'农田',14:'城镇',15:'大城市',22:'河流',23:'大河',27:'森林',28:'疏林',31:'公路',32:'高级公路',33:'铁路',38:'机场'}
colors={5:'#b6b58a',6:'#988975',8:'#89b7ac',10:'#609fb8',12:'#e4d9a3',14:'#d49b75',15:'#b46956',27:'#679073',28:'#99ac7a'}
cells=[]
for i in idx:
 cl='#ece5c8'
 for k,col in colors.items():
  if a[i,k]:cl=col
 cells.append([int(i),round(pts[i,0],3),round(-pts[i,1],3),cl,' · '.join(n for j,n in features.items() if a[i,j]),label.get(i,'')[2:],int(altitude[i])])
payload=json.dumps([cells,{str(k):list(v) for k,v in net.items()},audit],ensure_ascii=False,separators=(',',':'))
Path('北京地图预览.html').write_text("""<!doctype html><html lang=zh-CN><meta charset=utf-8><title>北京 · 六角格地图</title>
<style>*{box-sizing:border-box}body{margin:0;font:14px system-ui;color:#243f3c;background:#f4f3ed}aside{background:#fffefa;position:absolute;top:0;bottom:0;width:290px;padding:25px;overflow:auto}main{position:absolute;inset:0 0 0 290px}canvas{width:100%;height:100%;touch-action:none;cursor:grab}h1{letter-spacing:2px;margin:8px 0}small{letter-spacing:2px;font-weight:bold;color:#647974}p{line-height:1.7}button,input{border:1px solid #c0cac5;background:#fffefa;padding:9px;color:inherit;border-radius:6px}button{cursor:pointer}button:hover{background:#ebf1eb}input[type=search]{width:100%;margin:12px 0}input{accent-color:#285842}label{display:inline-block;width:48%;margin:5px 0}section{border-top:1px solid #ddd;margin:18px 0;padding-top:14px}#hits{max-height:145px;overflow:auto}#hits button{display:block;width:100%;text-align:left;border:0}footer{font-size:11px;color:#687977;line-height:1.6;margin-top:22px}i{display:inline-block;width:11px;height:11px;margin-right:5px;border-radius:2px}#key{line-height:2.1}#key span{display:inline-block;width:48%}</style>
<aside><small>TOAW IV　/　87 × 77</small><h1>北京市域</h1>2.5 公里 / 格　·　343 个乡级单位
<input id=q type=search placeholder="查找区、乡镇或街道"><div id=hits></div>
<button id=plus>＋</button> <button id=minus>－</button> <button id=home>全图</button>
<section id=opts></section><div id=key></div><section id=detail>滚轮缩放，拖动平移。点击格子查看地形和地名，放大后显示更多标注。</section>
<footer>游戏地图示意 · 地名参考点不等于精确驻地<br>北京市民政局 · DataV · AWS Terrain Tiles<br>© OpenStreetMap contributors<br>OpenFreeMap · OpenMapTiles · pyecharts</footer></aside><main><canvas></canvas></main>
<script>
const [cells,net,places]=DATA, el=s=>document.getElementById(s), cv=document.querySelector('canvas'), ctx=cv.getContext('2d'),by=new Map(cells.map(r=>[r[0],r]));
let z=1,ox=0,oy=0,w,h,focusId=-1,drag=null;
const path=new Path2D();for(let i=0;i<6;i++)path.lineTo(1.4434*Math.cos(i*Math.PI/3),1.4434*Math.sin(i*Math.PI/3));path.closePath();
for(let t of ['水系','公路','铁路','格网','地名','机场'])el('opts').innerHTML+='<label><input id="'+t+'" type=checkbox checked>'+t+'</label>';
el('opts').onchange=draw;
for(let [n,c] of Object.entries({山地:'#988975',丘陵:'#b6b58a',森林:'#679073',疏林:'#99ac7a',农田:'#e4d9a3',水面:'#609fb8',城镇:'#d49b75',大城市:'#b46956'}))el('key').innerHTML+='<span><i style="background:'+c+'"></i>'+n+'</span>';
function home(){w=cv.clientWidth;h=cv.clientHeight;cv.width=w*devicePixelRatio;cv.height=h*devicePixelRatio;z=Math.min(w,h)/193;ox=w/2;oy=h/2;draw()}
function draw(){let c=ctx,u=devicePixelRatio;c.setTransform(u,0,0,u,0,0);c.clearRect(0,0,w,h);c.translate(ox,oy);c.scale(z,z);
for(let [id,x,y,col] of cells){c.save();c.translate(x,y);c.fillStyle=col;c.fill(path);c.lineWidth=.085;c.strokeStyle=el('格网').checked?'#39483642':col;c.stroke(path);c.restore()}
for(let [k,n,color,l] of [[22,'水系','#3b8db7',.18],[23,'水系','#2476a6',.34],[31,'公路','#fff8df',.14],[32,'公路','#b05327',.22],[33,'铁路','#3a4141',.14]]){
 if(!el(n).checked)continue;c.beginPath();for(let [i,j] of net[k]){c.moveTo(by.get(i)[1],by.get(i)[2]);c.lineTo(by.get(j)[1],by.get(j)[2])}c.lineWidth=l;c.strokeStyle=color;c.stroke();if(k==33){c.setLineDash([.35,.35]);c.lineWidth=.07;c.strokeStyle='white';c.stroke();c.setLineDash([])}}
c.setTransform(u,0,0,u,0,0);c.textAlign='center';c.lineJoin='round';let taken=[];
for(let [id,x,y,col,t,n] of [...cells].sort((a,b)=>priority(b)-priority(a))){let X=x*z+ox,Y=y*z+oy;if(X<-60||X>w+60||Y<-20||Y>h+20)continue;
if(t.includes('机场')&&el('机场').checked){c.fillStyle='#28476a';c.font='18px sans-serif';c.fillText('✈',X,Y-6)}
if(id==focusId){c.strokeStyle='#bf2626';c.lineWidth=3;c.beginPath();c.arc(X,Y,z*1.1,0,7);c.stroke()}
if(!n||!el('地名').checked)continue;
let s=z<9?n.split('·')[0]:n;c.font=(id==focusId?'bold 15':'bold 12')+'px Microsoft YaHei';let r=c.measureText(s).width/2+4;
if(taken.some(([a,b,d])=>Math.abs(a-X)<r+d&&Math.abs(b-Y)<16))continue;taken.push([X,Y,r]);c.lineWidth=3;c.strokeStyle='#fffef1';c.strokeText(s,X,Y+4);c.fillStyle='#173634';c.fillText(s,X,Y+4)}}
function priority(r){return r[0]==focusId?10:r[5].startsWith('北京')?7:/水库|镇|乡/.test(r[5])?3:1}
function zoom(k,x=w/2,y=h/2){let s=Math.max(1,Math.min(85,z*k))/z;ox=x+(ox-x)*s;oy=y+(oy-y)*s;z*=s;draw()}
function pick(i,center){let [,x,y,col,t,n,e]=by.get(i);focusId=i;if(center){z=35;ox=w/2-x*z;oy=h/2-y*z}el('detail').innerHTML='<b>'+ (n||'地图格')+'</b><p>('+Math.floor(i/77)+', '+i%77+')　均高约 '+e+' 米<br>'+(t||'开阔地')+'</p>'+places.filter(r=>r[3]*77+r[4]==i).map(r=>r[1]+' · '+r[2]).join('<br>');draw()}
cv.onwheel=e=>{e.preventDefault();zoom(Math.exp(-e.deltaY*.0015),e.offsetX,e.offsetY)};
cv.onpointerdown=e=>{drag=[e.offsetX,e.offsetY,ox,oy];cv.setPointerCapture(e.pointerId)};
cv.onpointermove=e=>{if(drag){ox=drag[2]+e.offsetX-drag[0];oy=drag[3]+e.offsetY-drag[1];draw()}};
cv.onpointerup=e=>{if(drag&&Math.hypot(ox-drag[2],oy-drag[3])<4){let best=1.45,i=-1;for(let [id,x,y] of cells){let d=Math.hypot(x-(e.offsetX-ox)/z,y-(e.offsetY-oy)/z);if(d<best){best=d;i=id}}if(i>=0)pick(i,false)}drag=null}
el('q').oninput=e=>{let s=e.target.value.trim(),hits=el('hits');hits.innerHTML='';if(!s)return;for(let r of places.filter(r=>(r[1]+r[2]).includes(s))){let b=document.createElement('button');b.textContent=r[1]+' · '+r[2];b.onclick=()=>pick(r[3]*77+r[4],true);hits.append(b)}}
el('home').onclick=home;el('plus').onclick=()=>zoom(1.5);el('minus').onclick=()=>zoom(.667);window.onresize=home;home()
</script></html>""".replace('DATA',payload),encoding='utf8')

