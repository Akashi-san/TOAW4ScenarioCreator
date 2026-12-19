import sys,os,json,math
from pathlib import Path
from map_export import save_pair
from math import *
def tile(lon,lat,z):
 return ((lon+180)/360*2**z,(1-asinh(tan(radians(lat)))/pi)/2*2**z)
import pickle,networkx as nx,numpy as np,csv,re
from collections import Counter,defaultdict
from pypinyin import lazy_pinyin
from scipy.spatial import cKDTree
from xml.etree import ElementTree as ET
globals().update(pickle.load(open('build/v2geo','rb')))
tree=cKDTree(pts)
idx=range(len(keys))

def edge(i,j):return (min(i,j),max(i,j))
def core(i):return center[i]<=14
def rim(i):return keys[i][0] in (0,W-1) or keys[i][1] in (0,H-1)
net=defaultdict(set);stats=[]
def simplify(k,h,limit):
 weights=edges[k]+edges[h] if k!=h else edges[k]
 # User's two marked shortcuts near Fozizhuang (reciprocal sides).
 if k==22:
  for u,v in [((16,57),(16,58)),((18,57),(19,58))]:
   weights.pop(edge(u[0]*H+u[1],v[0]*H+v[1]),None)
 orig=nx.Graph(sorted(weights))
 def rank(e):
  i,j=e
  return (int(e in edges[h]),weights[e],int(inside[i]!=inside[j]),-int(rim(i) and rim(j)),-sum(orig.degree[z] for z in e),-i,-j)
 G=nx.Graph();G.add_nodes_from(orig)
 uf=nx.utils.UnionFind(orig)
 def route(i,j):return nx.shortest_path(G,i,j)
 for i,j in sorted(weights,key=rank,reverse=True):
  if uf[i]==uf[j]:
   if k==22:continue
   if not (core(i) and core(j)):
    p=route(i,j)
    if len(p)<limit:continue
    xy=pts[p];u,v=xy.T
    if .5*abs(u@np.roll(v,1)-v@np.roll(u,1))<55:continue
  else:uf.union(i,j)
  G.add_edge(i,j)
 # Drop short loops introduced by later shortcuts, leaving central roads intact.
 if k!=22:
  for i,j in sorted(list(G.edges),key=lambda z:rank(edge(*z))):
   if core(i) and core(j):continue
   G.remove_edge(i,j)
   if j not in nx.single_source_shortest_path_length(G,i,cutoff=limit-2):G.add_edge(i,j)
 # Trim detours that have become blind spurs. Keep genuine endpoints and crossings.
 def prune(i):
  if G.degree[i]!=1:return False
  path=[i];prev=-1
  while len(path)<10:
   u=path[-1];nxt=[v for v in G[u] if v!=prev]
   if len(nxt)!=1:break
   prev=u;path.append(nxt[0])
  end=path[-1]
  if keys[i]==(19,59) and k==22:return False
  if G.degree[end]<3 or (k!=22 and core(i)):return False
  if any(inside[v]!=inside[i] for v in path) or any(rim(v) for v in path[:-1]):return False
  parallel=all(any(z>=0 and z not in path and G.has_node(z) and G.degree[z] for z in nb[v]) for v in path[:-1])
  if (orig.degree[i]>1 and (len(path)<=3 or parallel)) or (k==22 and parallel and len(path)<=4 and not any(lakes[v] for v in nb[i] if v>=0)):
   G.remove_edges_from(zip(path,path[1:]));return True
  return False
 for _ in range(3):
  if not sum(prune(i) for i in list(G.nodes)):break
 for comp in list(nx.connected_components(G)):
  if len(comp)==2 and all(not rim(i) for i in comp) and len({inside[i] for i in comp})==1:G.remove_nodes_from(comp)
 # Move junctions one cell inward where a shared neighbor permits it.
 for i in sorted(G):
  if not rim(i) or G.degree[i]<3:continue
  for j in sorted(list(G[i]),key=lambda j:weights[edge(i,j)]):
   if G.degree[i]<=2:break
   candidates=[w for w in G[i] if j in nb[w] and not rim(w) and G.degree[w]<3]
   if candidates:
    w=candidates[0];G.remove_edge(i,j);G.add_edge(w,j)

  while G.degree[i]>2:
   j=min(G[i],key=lambda u:(not rim(u),G.degree[u]!=1,weights[edge(i,u)]))
   G.remove_edge(i,j)
 # Separate close approaches into two junctions instead of a radial hub.
 for i in sorted(G):
  if G.degree[i]<4 or not (k==22 or any(inside[i]!=inside[j] for j in G[i])):continue
  for j in sorted(list(G[i]),key=lambda u:weights[edge(i,u)]):
   if G.degree[i]<4:break
   choices=[z for z in G[i] if j in nb[z] and G.degree[z]==2 and not rim(z) and inside[z]==inside[i]]
   for z in choices:
    G.remove_edge(i,j)
    if k!=22 and j in nx.single_source_shortest_path_length(G,z,cutoff=limit-2):
     G.add_edge(i,j);continue
    G.add_edge(z,j)
    if edge(i,j) in edges[h]:edges[h][edge(z,j)]=1
    break
 # Remove a redundant hairpin at the Beiyun / Qinglongwan fork.
 if k==22:
  p,q,r=[x*H+y for x,y in [(63,64),(62,64),(63,65)]]
  if set(G[q])=={p,r}:
   G.remove_node(q);G.add_edge(p,r);edges[h][edge(p,r)]=1
 small=0
 if k==22:assert nx.is_forest(G)
 else:
  for i,j in list(G.edges):
   if core(i) and core(j):continue
   G.remove_edge(i,j)
   if j in nx.single_source_shortest_path_length(G,i,cutoff=limit-2):small+=1
   G.add_edge(i,j)
 assert not small
 for i,j in G.edges:
  e=edge(i,j);net[h if e in edges[h] else k].add(e)

 stats.append([k,len(weights),G.number_of_edges(),len(nx.cycle_basis(orig)),len(nx.cycle_basis(G)),sum(inside[i]!=inside[j] for i,j in G.edges),max(G.degree[i] for i in G if rim(i)),max(G.degree[i] for i in G if not core(i))])
simplify(22,23,0);simplify(31,32,13);simplify(33,33,16)
print('net',stats)
a=old.copy()
a[~inside,:]=0;a[~inside,41]=8
a[:,[22,23,31,32,33]]=0
def nodes(k):return set(i for e in net[k] for i in e)
hi=nodes(32);major=nodes(23)
for k in [22,23,31,32,33]:
 for p,q in net[k]:
  for i,j in [(p,q),(q,p)]:
   slot=k
   if k==31 and i in hi:slot=32
   if k==22 and i in major:slot=23
   a[i,slot]|=1<<nb[i].index(j)


# Hex sides are edges between integer corners. Alternate separately on each chain
# between county junctions. Preserve all segments of the old city outline.
corners=[(-1,-1),(1,-1),(2,0),(1,1),(-1,1),(-2,0)]
arcs=defaultdict(dict)
main=set()
for i in idx:
 x,y=keys[i]
 def point(r):
  u,v=corners[r%6];return (3*x+u,2*y-x%2+v)
 for q,j in enumerate(nb[i]):
  if j<=i:continue
  if inside[i]!=inside[j]:
   main.add((i,j))
   assert old[i,43]&(1<<q)
   a[j,43]|=1<<((q+3)%6);a[i,43]|=1<<q
  elif zone[i]!=zone[j]:
   arcs[edge(zone[i],zone[j])][edge(point(q),point(q+1))]=(i,j,q)
minor=set();runs=[]
for pair,d in sorted(arcs.items()):
 G=nx.Graph(sorted(d))
 assert max(dict(G.degree()).values())<=2
 while G.number_of_edges():
  start=min((v for v in G if G.degree[v]==1),default=None)
  if start is None:start=min(v for v in G if G.degree[v])
  v=start;chain=[]
  while G.degree[v]:
   w=min(G[v]);chain.append(d[edge(v,w)]);G.remove_edge(v,w);v=w
  runs.append([list(map(int,pair)),[(int(i),int(j)) for i,j,q in chain]])
  for i,j,q in chain[::2]:
   a[i,43]|=1<<q;a[j,43]|=1<<((q+3)%6);minor.add((i,j))
print('boundaries',len(main),len(minor),len(runs),sum(map(len,arcs.values())))

label={};original={};places=set()
special={'北京':'BEIJING','大栅栏':'Dashilan','什刹海':'Shichahai','长辛店':'Changxindian','长阳':'Changyang','长沟':'Changgou','长哨营':'Changshaoying','长山峪':'Changshanyu','南磨房':'Nanmofang','漷县':'Huoxian','八达岭机场':'Badaling Airport','首都机场':'Capital Airport','大兴机场':'Daxing Airport','密云机场':'Miyun Airport','金海湖':'Jinhai Lake','十里堡':'Shilipu','佛子庄':'Fozizhuang','三河':'Sanhe','燕郊':'Yanjiao','东灵山':'Donglingshan','雁翅':'Yanchi','学院路':'Xueyuanlu','白草畔':'Baicaopan','大海坨山':'Dahaituoshan','云蒙山':'Yunmengshan','喇叭沟门':'Labagoumen','潭柘寺':'Tanzhesi','涿州':'Zhuozhou','涿鹿':'Zhuolu','蓟州':'Jizhou','怀来':'Huailai','南独乐河':'Nandulehe','狼山':'Langshan','三坡':'Sanpo','房山':'Fangshan','八达岭':'Badaling'}
def roman(n):
 if n in special:return special[n]
 return ''.join(lazy_pinyin(n)).capitalize()
def register(i,n,style='#3',settle=False):
 raw=n
 if settle:places.add(i)
 if settle and raw not in ('东花市','新镇','花乡'):
  n=re.sub('(满族蒙古族乡|回族乡|满族乡|街道|乡|镇|区|市|县)$','',n)
 if raw.endswith('水库'):
  name=roman(raw[:-2])+' Reservoir'
  if len(name)>22:name=roman(raw[:-2])+' Res.'
 elif raw=='金海湖' and not settle:name='Jinhai Lake'
 elif raw=='金海湖镇':name='Jinhaihu'
 else:name=roman(n)
 if style=='#1':name='BEIJING'
 assert len(style+name)<=24 and name.isascii(),(i,n,name)
 label[i]=style+name;original[i]=raw
with open('../北京乡镇街道索引.csv',encoding='utf-8-sig') as f:audit=list(csv.reader(f))[1:]
townslots={int(r[3])*H+int(r[4]) for r in audit}
for i,tag in oldnames.items():
 n=tag[2:].split('·')[0]
 if n in ['东灵山','百花山','云蒙山']:continue
 register(i,n,tag[:2],i in townslots)
for i,n,t in ext:
 if i in label or '开发区' in n:continue
 register(i,n,'#0' if t=='city' else '#3',True)
 if t=='city':urban[i]=True
# Select geographically separated local summits. Prioritize principal named peaks.
peakrows=[];picked=[]
priority='东灵山 大海坨山 百花山 云蒙山 雾灵山 妙峰山 白草畔 黄草梁 猴顶 黑坨山 凤凰坨 东指壶 九山顶 西灵山 大北沟山'.split()
candidates=[]
for n,h,x,y in json.load(open('build/peaks.json')):
 if not n or not h:continue
 if n=='云蒙山国家森林公园':n='云蒙山';h=1414
 n=n.split('（')[0].split('/')[0].strip()
 if not re.fullmatch('[一-鿿]{2,6}',n):continue
 p=proj.transform(x,y)
 dist,i=tree.query(p);i=int(i)
 if dist>1.44 or i in label or lakes[i] or (h<1080 and n not in priority):continue
 candidates.append((n not in priority,-h,n,i))
for secondary,minus,n,i in sorted(candidates):
 if i in label or any(np.linalg.norm(pts[i]-pts[j])<(17 if secondary else 6) for j in picked):continue
 en=roman(n);tag='#3'+en+'('+str(-minus)+')'
 if len(tag)>24 or not tag.isascii() or any(en==r[1] for r in peakrows):continue
 a[i,38]|=4;label[i]=tag;original[i]=n;picked.append(i)
 peakrows.append([n,en,-minus,*keys[i]])
print('peaks',len(picked),[label[i] for i in picked]);print('towns',len(places),len(label))

a[lakes,10]=63
extland=~inside&~lakes
for i,n,t in ext:
 if t=='city':urban[i]=True
def layer(k,sel):a[extland&sel,k]=64
mount=(relief>=295)&~urban
hill=(relief>=105)&~mount&~urban
layer(6,mount);layer(5,hill)
layer(14,urban)
layer(27,forest&~mount&~urban&~wet)
layer(28,~forest&hill&~urban&~wet)
layer(8,wet&~urban&~mount&~hill)
layer(12,~urban&~forest&~mount&~hill&~wet&(farm|(altitude<120)))
for i,n,t in ext:
 if t=='city' and extland[i]:
  a[i,15]=64;a[i,14]=0
for i in places:
 assert not lakes[i]
 if not (a[i,14] or a[i,15]):a[i,14]=64
 a[i,6]=0
simple=(a[:,14]!=0)&(a[:,15]==0)
fringe=[]
for i in idx:
 if a[i,15] and any(j>=0 and simple[j] for j in nb[i]):
  fringe.append(i);a[i,14]=64
for i in idx:
 for k in [5,6,8,12,14,15,27,28]:
  if a[i,k]:a[i,k]=sum(1<<q for q,j in enumerate(nb[i]) if j>=0 and a[j,k]) or 64
 if not lakes[i]:
  m=sum(1<<q for q,j in enumerate(nb[i]) if j>=0 and lakes[j])
  a[i,35]=((63^m) or 64) if m else 0
print('fringe',len(fringe),a[35*H+53,[14,15]])

from xml.sax.saxutils import quoteattr
output=Path('..')
gam=output/'Beijing 2.5km v2.gam'
template=(output/'Beijing 2.5km.gam').read_text(encoding='utf-8-sig')
head,tail=template.split('<MAP ',1);tail=tail.split('</MAP>',1)[1]
head=head.replace('name="Beijing 2.5km"','name="Beijing 2.5km v2"').replace('Map template.', 'Map template v2. Beyond Beijing: Exclusion Zone 1.')
lines=[f'<MAP version="100" offsetx="0" offsety="0" minx="0" miny="0" maxx="{W-1}" maxy="{H-1}">']
for (i,j),v in zip(keys,a):lines.append(f'\t\t<CELL loc="{i},{j}" b="/'+ '/'.join(map(str,v))+'"/>')
for z,(k,n) in enumerate(sorted(label.items()),1):
 i,j=keys[k];lines.append(f'\t\t<PLACE ID="{z}" loc="{i},{j}" name={quoteattr(n)}/>')
text=head+'\n'.join(lines)+'\n\t</MAP>'+tail

root=ET.fromstring(text)
assert root.find('ENVIRONMENT').get('scale')=='0'
assert len(root.findall('MAP/CELL'))==W*H
assert not np.any((a[:,31]>0)&(a[:,32]>0))
assert not np.any(a[:,38]&16) and np.array_equal((a[:,41]&8)>0,~inside)
assert all(a[i,14] or a[i,15] for i in places)
assert not any(a[i,6] for i in places)
assert all(a[35*H+53,[14,15]])
assert all(n.isascii() and len(n)<=24 and '·' not in n for n in label.values())
assert {'#1BEIJING','#3Xueyuanlu','#3Yanchi','#3Donglingshan(2303)'}<=set(label.values())
boundary=main|minor
for i in idx:
 for k,kk in [(22,23),(31,32),(33,33),(43,43)]:
  for q,j in enumerate(nb[i]):
   if (a[i,k]|a[i,kk])&(1<<q):assert j>=0 and (a[j,k]|a[j,kk])&(1<<((q+3)%6))
 for q,j in enumerate(nb[i]):
  if j>=0:assert bool(a[i,43]&(1<<q))==(edge(i,j) in boundary)
assert all((old[i,43]&a[i,43])==old[i,43] for i in idx)
river=net[22]|net[23]
for x,y,u,v,expect in [(16,57,16,58,False),(18,57,19,58,False),(18,57,19,57,True),(19,57,19,58,True),(16,57,17,58,True),(17,58,16,58,True)]:
 assert (edge(x*H+y,u*H+v) in river)==expect
from source_archive import beijing_sources
save_pair(gam, text, sources=beijing_sources())
for (k,h),stat in zip([(22,23),(31,32),(33,33)],stats):
 final=nx.Graph([(i,j) for i in idx for q,j in enumerate(nb[i]) if i<j and (a[i,k]|a[i,h])&(1<<q)])
 assert final.number_of_edges()==stat[2] and max(final.degree[i] for i in final if rim(i))<=2
 if k==22:assert nx.is_forest(final) and max(dict(final.degree()).values())<=3
print('Verified',len(label),max(map(len,label.values())),len(townslots),len(places-townslots),len(inside)-sum(inside))
with open(output/'北京地名索引 v2.csv','w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['格X','格Y','区县','原名','游戏标注','完整长度','范围','类型'])
 for i,n in sorted(label.items()):
  w.writerow([*keys[i],dists[str(zone[i])],original[i],n,len(n),'北京市' if inside[i] else '受限区1','山峰' if a[i,38]&4 else '机场' if a[i,38]&2 else '地名' if i in places else '地标'])
# Build the viewer from the exact serialized map.
rr=ET.parse(gam).getroot()
for e,k,v in zip(rr.findall('MAP/CELL'),keys,a,strict=True):assert e.get('loc')=='%d,%d'%k and list(map(int,e.get('b')[1:].split('/')))==list(v)
audit2=[['',dists[str(zone[i])],original[i],*keys[i],n[2:]] for i,n in label.items()]
pickle.dump((pts,keys,a,np.arange(len(keys)),net,label,audit2,altitude,main,minor,inside),open('build/view2','wb'))

