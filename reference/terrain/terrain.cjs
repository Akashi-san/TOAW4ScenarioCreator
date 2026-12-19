const fs=require('fs'),path=require('path'),crypto=require('crypto')
process.chdir(__dirname)
const roots=process.argv.slice(2).map(p=>path.resolve(p))
const blank='30x30空白地图.gam',sample='30x30地图全地形.gam'
const files=[blank,sample,...roots.flatMap(root=>fs.readdirSync(root,{recursive:true}).filter(f=>/\.(gam|mml)$/i.test(f)).sort().map(f=>path.join(root,f)))]
const seen=new Set()
function read(f){
 const buf=fs.readFileSync(f),xml=buf.toString(buf[0]===255?'utf16le':'utf8')
 const map=xml.match(/<MAP\b[^>]*>[\s\S]*?<\/MAP>/)?.[0]
 if(!map)return {dup:true,cells:new Map(),map:null}
 const cells=new Map(),digest=crypto.createHash('sha256')
 for(const [,loc,b] of map.matchAll(/<CELL\s+loc="(\d+,\d+)"\s+b="([^"]+)"/g)){
  const a=b.slice(1).split('/').map(Number)
  if(a.length!==48||a.some(v=>!Number.isInteger(v))||cells.has(loc))throw Error(f+loc)
  cells.set(loc,a);digest.update(loc+b+'\n')
 }
 if(!cells.size||cells.size!==(map.match(/<CELL\b/g)||[]).length)throw Error(f)
 const hash=digest.digest('hex'),dup=seen.has(hash);seen.add(hash)
 return {cells,dup,map}
}
function neighbors(x,y){
 const t=y-(x&1)
 return [[x,y-1],[x+1,t],[x+1,t+1],[x,y+1],[x-1,t+1],[x-1,t]].map(p=>p.join(','))
}
const count=(obj,key,n=1)=>obj[key]=(obj[key]||0)+n
function checkSample(cells,map){
 const model=new Map(Array.from(cells.keys(),k=>[k,Array(48).fill(0)]))
 const get=(x,y)=>model.get(x+','+y)
 for(let i=1;i<35;i++)get(i%3+1,Math.floor(i/3))[i]=64
 get(4,10)[11]=63
 get(3,11)[38]=1
 for(const [loc,a] of model){
  const ns=neighbors(...loc.split(',').map(Number)).map(k=>model.get(k))
  const mask=pred=>ns.reduce((m,n,d)=>pred(n)?m|1<<d:m,0)
  for(const i of areas)if(a[i])a[i]=i===30?((63^mask(n=>n&&n[i]))||64):(mask(n=>!n||n[i])||64)
  for(const i of [10,11])if(a[i])a[i]=63
  for(const i of [35,36])if(!a[11]&&!(i===35&&a[10])){
   const m=mask(n=>n&&n[i-25])
   if(m)a[i]=(63^m)||64
  }
 }
 const edge=(x,y,i,ds)=>get(x,y)[i]=ds.reduce((v,d)=>v|1<<dirs.indexOf(d),0)
 for(const x of [6,8])for(const y of [1,3,5,7])edge(x,y,20,rows[y][x-1].split('、'))
 edge(2,6,19,['右上']);edge(3,6,20,['上'])
 function link(x,y,i,u,v,j){
  const d=neighbors(x,y).indexOf(u+','+v)
  if(d<0)throw Error('Not adjacent')
  if([31,32].includes(i)&&get(x,y)[63-i]||[31,32].includes(j)&&get(u,v)[63-j])throw Error('Road conflict')
  get(x,y)[i]=(get(x,y)[i]&63)|(1<<d)
  get(u,v)[j]=(get(u,v)[j]&63)|(1<<((d+3)%6))
 }
 for(const [i,j] of [[21,22],[21,24],[22,23],[22,24],[22,25],[24,25],[31,32],[33,34]])link(i%3+1,Math.floor(i/3),i,j%3+1,Math.floor(j/3),j)
 link(12,1,43,11,2,43)
 get(11,1)[45]=20;get(13,1)[41]=8;get(15,1)[41]=16
 get(17,1)[37]=10;get(19,1)[37]=100
 const expected=['Jason','#1Jason','#2Jason','#3Jason','#0Jason'].map((s,i)=>['10,'+(i+1),s])
 for(let i=0;i<10;i++)expected.push([(11+i)+',4','#3#'+i+'Jason'])
 expected.push(['11,2','#1#0Jason'])
 const actual=[...map.matchAll(/<PLACE ID="(\d+)" loc="([^"]+)" name="([^"]*)"/g)].map(([,id,l,s])=>[+id,l,s])
 if(JSON.stringify(actual)!==JSON.stringify(expected.map(([l,s],i)=>[i+1,l,s])))throw Error('PLACE mismatch')
 let bad=[]
 for(const [k,a] of model)a.forEach((v,i)=>{if(v!==cells.get(k)[i])bad.push([k,i,v,cells.get(k)[i]])})
 if(bad.length||model.size!==900)throw Error(JSON.stringify(bad.slice(0,10)))
 console.log('900 x 48 values and 16 PLACE records match')
}
const rows=fs.readFileSync('地图-地形.csv','utf8').replace(/^\uFEFF/,'').trim().split(/\r?\n/).map(s=>s.split(','))
const labels=rows.flatMap(r=>r.slice(0,3)).map(s=>s.replace('Corpland','Cropland'))
if(labels.length!==36||labels[34]!=='Broken Rail')throw Error('Unexpected CSV layout')
const dirs=['上','右上','右下','下','左下','左上']
const lines=[[19],[20],[21,22,23,24,25],[31,32],[33,34],[43]]
const areas=[1,2,3,4,5,6,7,8,9,12,13,14,15,16,17,18,26,27,28,29,30]
const stats={},pairs={},example={},freq=Array.from({length:48},()=>({})),logs=[],links={},mix={},observed={},place={},diff=[],shore={},alt={},anchor={}
const air={},test={},exceptions=[],zero={},permap={},cross={},coasts={}
let total=0,changed=0
for(const f of files){
 const {cells,dup,map}=read(f),name=path.basename(f)
 logs.push([name,cells.size,!map?'无 MAP':dup?'重复':f===sample||f===blank?'校准':'统计'])
 if(dup)continue
 if(f===blank){if(cells.size!==900||[...cells.values()].some(a=>a.some(Boolean)))throw Error('Blank');continue}
 const ref=f===sample
 if(ref)checkSample(cells,map)
  if(!ref){
   total+=cells.size
   for(const [,icon,x,y] of fs.readFileSync(f,'utf8').matchAll(/<UNIT [^>]*? ICON="([^"]*(?:Fighter|Bomber)[^"]*)"[^>]*? X="(\d+)" Y="(\d+)"/gi)){
    const v=cells.get(x+','+y)?.[38]
    if(v!==undefined)count(air,name+' '+v)
   }
  }
 for(const [,p] of map.matchAll(/<PLACE [^>]*name="(#[0-9](?:#[0-9])?)/g))count(place,p)
 for(const [loc,a] of cells){
  const [x,y]=loc.split(',').map(Number)
  if(ref){
   if(a.some(Boolean))changed++
   a.forEach((v,i)=>{if(v)diff.push([loc,i,v,rows[y]?.[x-1]||'邻格',i<=36||i===43?dirs.filter((_,d)=>v&(1<<d)).join('、'):''])})
  }else{
   a.forEach((v,i)=>{if(v)count(freq[i],v)})
   const active=[]
   for(let i=1;i<=34;i++)if(a[i])active.push(i)
   if(a[38]&1)active.push(35)
   for(const i of active)for(const j of active)if(j>=i){
    const k=i+'-'+j;count(pairs,k);example[k]??=name+' ('+loc+')'
   }
   if(active.length)count(observed,active.join('+'))
  }
  const ns=neighbors(x,y).map(k=>cells.get(k))
  const mask=pred=>ns.reduce((m,n,d)=>pred(n)?m|(1<<d):m,0)
  const water=n=>n&&(n[10]||n[11])
  if(!ref&&a[30]){
   const m=mask(n=>n&&n[30])
   count(test,'fort');if(a[30]===((63^m)||64))count(test,'fort-ok')
  }
  if(a[0])count(zero,name+' '+a[0])
  if(a[38]&1&&(water(a)||!ns.some(water)))exceptions.push([name,loc,a[38],water(a)?'水中':'未临浅深水',ns.map((n,d)=>n&&n.slice(21,26).some(Boolean)?dirs[d]:'').filter(Boolean).join('、')])
  if(a[38]&1)count(anchor,water(a)?'水中':ns.some(water)?'临水':ns.some(n=>n&&n.slice(21,26).some(Boolean))?'仅临水道':'无邻水')
  for(const i of [35,36]){
   const m=mask(n=>n&&n[i-25])
   const expected=m?(63^m)||64:0
   const pred=a[11]||i===35&&a[10]?0:expected
   if(a[i]||pred){
    const key=(ref?'ref':'other')+i
    count(coasts,key+'total')
    if(a[i]===pred)count(coasts,key+'ok')
   }
   const landPred=water(a)?0:expected
   if(!ref&&(landPred||a[i])){
    count(coasts,'landTotal'+i)
    if(landPred===a[i])count(coasts,'landOK'+i)
   }
   if(a[i]||m){const k=(ref?'校准':'其他')+i
    count(shore,k+'total')
    if(a[i]===expected)count(shore,k+'ok')
    else {count(shore,k+(a[i-25]?'同水':water(a)?'异水':'陆地'));if(!water(a))count(alt,i+'-'+a[i]+'-'+expected)}
   }
  }
  for(const i of areas)if(a[i]){
   const m=mask(n=>!n||n[i])
   const same=mask(n=>n&&n[i])
   const k=(ref?'r':'')+i
   const s=stats[k]??=[0,0,0,0]
   s[0]++;s[1]+=a[i]===(m||64);s[2]+=a[i]===(same||64);s[3]+=a[i]===64
  }
  for(const group of lines)for(const i of group)if(a[i]){
   const s=links[(ref?'r':'')+i]??=[0,0,0,0,0,0]
   if(a[i]===64)s[5]++
   for(let d=0;d<6;d++)if(a[i]&(1<<d)){
    const n=ns[d],bit=1<<((d+3)%6)
    s[0]++
    if(!n){s[1]++;continue}
    const j=group.find(t=>n[t]&bit)
    if(j!==undefined){s[j===i?2:3]++;count(mix,(ref?'r':'')+i+'>'+j)}
    else {s[4]++;if(water(n))count(cross,i+'water');else if(n.slice(21,26).some(Boolean))count(cross,i+'river');else count(cross,i+'other')}
   }
  }
 }
}
const folder='地形分析'
fs.mkdirSync(folder,{recursive:true})
function save(n,header,rows){
 const q=v=>'"'+String(v).replaceAll('"','""')+'"'
 fs.writeFileSync(path.join(folder,n+'.csv'),'\uFEFF'+[header,...rows].map(row=>row.map(q).join(',')).join('\r\n')+'\r\n')
}

// Independent second fixture. Keep it out of the historical frequency tables.
const second='30x30地图全地形2.gam'
const flags={1:'锚地',2:'机场',4:'山峰',8:'污染',16:'不可用',32:'泥泞',64:'积雪'}
function checkSecond(){
 const {cells,map}=read(second)
 if(cells.size!==400||!map.includes('maxx="19" maxy="19"'))throw Error('Check second map dimensions')
 logs.push([second,cells.size,'校准2'])
 const rows2=[],shoreDiff=[],newPairs=new Map(),coverage={},counts={}
 const ns=k=>neighbors(...k.split(',').map(Number))
 const mask=(k,i)=>ns(k).reduce((m,p,d)=>cells.get(p)?.[i]?m|1<<d:m,0)
 const near=ks=>new Set([...ks].flatMap(ns).filter(k=>!ks.has(k)))
 const island=new Set(['12,4']),deep=near(island)
 const shallow=near(new Set([...deep,...island]))
 const forts=new Set(['5,12','6,4','7,4','8,4','7,7',...ns('7,7')])
 const markings={'1,1':2,'2,1':4,'3,1':8,'1,2':16,'2,2':32,'3,2':64,'3,5':1|2,'5,12':2|4|8,'11,11':4}
 const allDeep=new Set([...deep,'2,5','2,6','3,6'])
 for(const [k,a] of cells){
  const fort=forts.has(k)?((63^mask(k,30))||64):0
  if(a[30]!==fort||a[38]!== (markings[k]||0)||a[10]!== (shallow.has(k)?63:0)||a[11]!== (allDeep.has(k)?63:0))throw Error('Unexpected fixture '+k)
  if(a[45]<0||a[45]>254||a[31]&&a[32])throw Error('Invalid distance or road '+k)
  for(const i of [35,36]){
   const m=mask(k,i-25)
   const predicted=(!a[10]&&!a[11]&&m)?((63^m)||64):0
   if(predicted||a[i]){
    count(coverage,'total')
    if(a[i]===predicted)count(coverage,'ok')
    else shoreDiff.push([k,i,predicted,a[i],a[10]?'浅水':a[11]?'深水':'陆地'])
   }
  }
  const active=[]
  for(let i=1;i<=34;i++)if(a[i])active.push(i)
  if(a[38]&1)active.push(35)
  for(const i of active)for(const j of active)if(i<j&&!pairs[i+'-'+j]){
   const pair=labels[i]+' + '+labels[j]
   if(!newPairs.has(pair))newPairs.set(pair,[])
   newPairs.get(pair).push(k)
  }
  const types=active.filter(i=>i<35).map(i=>labels[i])
  const bits=Object.keys(flags).filter(b=>a[38]&b).map(b=>flags[b])
  if(a.some(Boolean))rows2.push([k,types.join(' + '),bits.join(' + '),types.length+bits.length,a.flatMap((v,i)=>v?[i+'='+v]:[]).join(' ')])
  if(a[45])count(counts,'distance')
 }
 save('第二轮逐格解码',['坐标','地形层','b38标志','要素数（不计岸线）','非零字段'],rows2)
 save('新增叠加证据',['旧图未见的地形对','第二图坐标'],[...newPairs].map(([p,ks])=>[p,ks.join(' / ')]))
 save('第二轮岸线差异',['坐标','下标','仅在陆地生成的预测','实值','地表'],shoreDiff)
 console.log({flags:Object.keys(markings).length,forts:forts.size,deep:deep.size,shallow:shallow.size,coverage,shoreDiff,newPairs:newPairs.size,nonzero:rows2.length,distance:counts.distance||0})
}
checkSecond()

save('样本范围',['文件','格数','用途'],logs)
save('逐格差异',['坐标','b下标','数值','CSV标注或邻格','低六位方向（非一律表示连通）'],diff)
save('锚地复核',['文件','坐标','b38','条件','邻格有水道的方向'],exceptions)
const keys=labels.slice(1)
const rule=(i,j)=>i===31&&j===32?'用户确认互斥':pairs[i+'-'+j]?'有同格记录':'未见，待测'
const pairsList=[]
for(let i=1;i<=35;i++)for(let j=i+1;j<=35;j++){
 const k=i+'-'+j
 pairsList.push([labels[i],labels[j],pairs[k]||0,rule(i,j),example[k]||''])
}
save('同格叠加',['地形A','地形B','同格数','证据','首例'],pairsList)
save('格边统计',['地形','方向总数','出图','对侧同类','对侧同组异类','图内无匹配','值64的格数'],lines.flat().map(i=>[labels[i]||'边境',...links[i]]))
save('面状连接',['地形','出现格数','按同类或出图方向吻合','仅按同类吻合','值64的格数'],areas.filter(i=>i!==30).map(i=>[labels[i],...stats[i]]))
const other=['浅水邻接候选','深水邻接候选','筑垒度','掩码 1锚地 2机场 4山峰 8污染 16不可用 32泥泞 64积雪 128未定','未定','未定','禁入区掩码8和16','未定','边境线','未定','附加距离 0–254','未定','未定']
save('字段索引',['下标','地形或用途','其他地图非零格数','其他地图常见值（前八项）'],freq.map((o,i)=>[i,i===0?'未定，开阔地无需置位':i<35?labels[i]:other[i-35],Object.values(o).reduce((a,b)=>a+b,0),Object.entries(o).sort((a,b)=>b[1]-a[1]).slice(0,8).map(([v,n])=>v+'×'+n).join('、')]))
save('实际组合',['同格组合（只计1到34及锚地）','格数'],Object.entries(observed).sort((a,b)=>b[1]-a[1]).map(([k,n])=>[k.split('+').map(i=>labels[i]).join(' + '),n]))
console.log({total,changed,air,test,coasts,anchor,combos:Object.keys(observed).length,fields:diff.length,maps:logs.filter(r=>r[2]==='统计').length})
