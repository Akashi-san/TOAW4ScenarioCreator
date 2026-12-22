"""TOAW oriented edges. A linear feature may end on a wet side or on the map frame."""
import math
from collections import defaultdict
import numpy as np
from scipy.spatial import cKDTree
import shapely as sh

HYDRO=(21,22,23,24,25)
ROAD=(31,32)
RAIL=(33,34)
GROUPS=(HYDRO,ROAD,RAIL)
DIRECTIONS=('北','东北','东南','南','西南','西北')
VECTORS=np.array([(math.sin(k*math.pi/3), math.cos(k*math.pi/3)) for k in range(6)])


def mask(row,group):
    bits=0
    for k in group:bits|=int(row[k])
    return bits


def trace_sides(points, spacing, nb, lines):
    """Retain raw crossings before clipping. Include a collar of virtual neighbours.

    points are (east,north) centres. lines yields (group, name, geometry) in those units.
    A vote includes how nearly perpendicular the observed segment is to that side.
    """
    virtual={}
    for i,near in enumerate(nb):
        for d,j in enumerate(near):
            if j<0:
                xy=tuple(np.round(points[i]+spacing*VECTORS[d],7))
                virtual.setdefault(xy,{})[i]=d
    tree=cKDTree(np.vstack([points,list(virtual)]))
    collar=list(virtual.values())
    votes=defaultdict(dict)
    def pieces(g):
        if g.geom_type=='LineString':
            yield g
        elif hasattr(g,'geoms'):
            for part in g.geoms:
                yield from pieces(part)
    for group,name,geom in lines:
        for line in pieces(geom):
            if line.length<spacing*.01:continue
            p=sh.get_coordinates(sh.segmentize(line,spacing/35))
            dist,ix=tree.query(p)
            for k in np.flatnonzero(ix[1:]!=ix[:-1]):
                if max(dist[k],dist[k+1])>spacing*.61:continue
                vec=p[min(k+6,len(p)-1)]-p[max(0,k-5)]
                for i,j in ((ix[k],ix[k+1]),(ix[k+1],ix[k])):
                    if i>=len(nb):continue
                    if j<len(nb):
                        if j not in nb[i]:continue
                        d=nb[i].index(j)
                    else:
                        d=collar[j-len(nb)].get(i)
                        if d is None:continue
                    score=abs(vec@VECTORS[d])/max(1.e-9,np.linalg.norm(vec))
                    side=votes[group,int(i),d]
                    side[name]=max(score,side.get(name,0))
    return votes


def choose_side(internal, options):
    """Rank observed exits only. Prefer through alignment for equally supported exits."""
    def rank(d):
        straight=max((-VECTORS[d]@VECTORS[k] for k in range(6) if internal>>k&1),default=0)
        return (options[d]+.25*straight,-d)
    return max(options,key=rank)


def write_terminals(a,nb,votes,inherited):
    """inherited maps (cell,group) to directions continuing in a larger, validated map.
    A water cell never receives an artificial reverse river. Do not extend a line
    merely because it runs past a reservoir or follows the rim.
    """
    terminal={}
    for i,near in enumerate(nb):
        for group in GROUPS:
            existing=mask(a[i],group)
            if not existing:continue
            outside=inherited.get((i,group),set())
            internal=sum(1<<d for d,j in enumerate(near) if j>=0 and existing>>d&1)
            slot=next(k for k in group if a[i][k])
            a[i][slot]=internal
            if not internal:continue
            options={}
            for d,j in enumerate(near):
                water=j>=0 and (a[j][10] or a[j][11])
                evidence=votes.get((group,i,d),{})
                if j<0 and (d in outside or evidence):
                    options[d]=int(d in outside)+max(evidence.values(),default=0)
                elif water and group==HYDRO and evidence and internal.bit_count()<3:
                    options[d]=max(evidence.values())+1
            if not options:continue
            d=choose_side(internal,options)
            evidence=votes.get((group,i,d),{})
            a[i][slot]|=1<<d
            terminal[i,group]=(d,'出图' if near[d]<0 else '接水',
                               '、'.join(sorted(evidence)) or '母图跨边')
    return terminal


def validate(a,nb,terminals):
    found=set()
    for i,v in enumerate(a):
        assert len(v)==48 and not(v[10] and v[11])
        for group in GROUPS:
            assert sum(bool(v[k]) for k in group)<=1
            bits=mask(v,group)
            assert bits<64 and not (bits and (v[10] or v[11]))
            for d,j in enumerate(nb[i]):
                if not bits>>d&1:continue
                if j<0 or a[j][10] or a[j][11]:
                    assert j<0 or group==HYDRO
                    assert (i,group) not in found and terminals[i,group][0]==d
                    assert bits.bit_count()>=2
                    found.add((i,group))
                else:
                    assert mask(a[j],group)>>(int(d+3)%6)&1,(i,j,group)
        assert not (v[19]&v[20])
        for d,j in enumerate(nb[i]):
            if (v[19]|v[20])>>d&1:
                assert j>=0 and not ((a[j][19]|a[j][20])>>((d+3)%6)&1)
                assert not (mask(v,HYDRO+ROAD+RAIL)>>d&1)
    assert found==set(terminals)

def simplify_frame(a,nb,terminals):
    """Move a rim junction inward without losing its chosen crossing.
    Reroute only within one hex of the junction. No dangling internal half-edges.
    """
    import networkx as nx
    rim={i for i,near in enumerate(nb) if -1 in near}
    for group in GROUPS:
        g=nx.Graph()
        slots={}
        for i,row in enumerate(a):
            bits=mask(row,group)
            if bits:slots[i]=next(k for k in group if row[k])
            for d,j in enumerate(nb[i]):
                if j>i and bits>>d&1:g.add_edge(i,j)
        def room(i):
            return (2 if i in rim else 3 if group==HYDRO else 5)-int((i,group) in terminals)
        for i in sorted(rim):
            while g.has_node(i) and g.degree(i)>room(i):
                options=[]
                for j in sorted(g[i]):
                    if j in rim and g.degree(j)==1 and (j,group) not in terminals:
                        options.append((-5,j,[]))
                    for k in sorted(set(g[i])-{j}):
                        if g.degree(k)>=room(k) or k in rim:continue
                        if j in nb[k] and not g.has_edge(k,j):
                            options.append((0,j,[k,j]))
                        for z in sorted(set(nb[j])&set(nb[k])):
                            if z==i or z in rim or z<0 or z in g or a[z][10] or a[z][11]:continue
                            options.append((1,j,[k,z,j]))
                # Only drop a redundant road if its two ends remain connected.
                if not options:
                    for j in sorted(g[i]):
                        if group==ROAD:
                            g.remove_edge(i,j)
                            if nx.has_path(g,i,j):options.append((2,j,[]))
                            g.add_edge(i,j)
                if not options:break
                _,j,path=min(options)
                g.remove_edge(i,j)
                if path:
                    nx.add_path(g,path)
                    for z in path:slots.setdefault(z,slots[i])
        for i,slot in slots.items():
            entry=terminals.get((i,group))
            a[i][slot]=(1<<entry[0] if entry else 0)|sum(1<<nb[i].index(j) for j in g[i])
        if group==HYDRO:assert nx.is_forest(g)


def escarpments(a,nb,points,spacing,sample,limits=(150,240)):
    """Select the high side only. sample accepts projected east/north points in km.
    For each common side, test five parallel descending transects. Require both
    a consistent level difference and a steep segment near the hex boundary.
    """
    candidates=[]
    for i,near in enumerate(nb):
        for d,j in enumerate(near):
            if j<=i or not any(a[t][k] for t in (i,j) for k in (5,6,7)):continue
            if any(a[t][k] for t in (i,j) for k in (10,11,14,15)):continue
            if mask(a[i],HYDRO+ROAD+RAIL)>>d&1:continue
            candidates.append((i,d,j))
    if not candidates:return []
    ids,directions,other=np.array(candidates).T
    n=VECTORS[directions]
    mid=(points[ids]+points[other])/2
    width=min(spacing*.21,.55)
    lateral=np.linspace(-width,width,5)
    along=np.linspace(-.8,.8,17)
    xy=(mid[:,None,None,:]+n[:,None,None,:]*along[None,None,:,None]
        +n[:,None,None,::-1]*[1,-1]*lateral[None,:,None,None])
    h=sample(xy.reshape(-1,2)).reshape(len(n),5,17)
    delta=np.median(h[:,:,:4].mean(2)-h[:,:,-4:].mean(2),axis=1)
    declines=(h[:,:,:-4]-h[:,:,4:])*np.sign(delta[:,None,None])
    score=np.max(np.median(declines,axis=1),axis=1)
    result=[]
    for ix in np.argsort(-score,kind='stable'):
        drop,s=abs(delta[ix]),score[ix]
        if s<limits[0] or drop<170:continue
        i,d,j=candidates[ix]
        if delta[ix]<0:i,d,j=j,(d+3)%6,i
        # No radial enclosure of a summit.
        if (a[i][19]|a[i][20]).bit_count()>=2:continue
        k=20 if s>=limits[1] and drop>=305 else 19
        a[i][k]|=1<<d
        result.append((i,d,j,k,round(float(s),1),round(float(drop),1)))
    return result
