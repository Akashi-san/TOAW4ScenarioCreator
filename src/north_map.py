"""Five-kilometre northern Germany grid. Geometry in WGS84, distances in metres."""
from pathlib import Path
from collections import defaultdict
from xml.etree import ElementTree as ET
import csv,json
import numpy as np
import networkx as nx
from pyproj import Transformer
from scipy.spatial import cKDTree
import shapely as sh
from . import coast, edge_terrain as edge
from .north import ROOT,table

INPUT=ROOT/'inputs'
W,H=80,60
DX=5000*3**.5/2
to=Transformer.from_crs(4326,32632,always_xy=True).transform
back=Transformer.from_crs(32632,4326,always_xy=True).transform
def features(layer):
    data=json.loads((INPUT/(layer+'.geojson')).read_text('utf8'))
    for f in data['features']:
        geom=sh.from_geojson(json.dumps(f['geometry']))
        yield f['properties'],sh.transform(geom,to,interleaved=False)

def line(pts):
    return sh.LineString([to(*p) for p in pts])

# Polygon follows the Länder boundary south from the Baltic, including the Elbe bend.
# Mecklenburg coastal outline only classifies land, not shipping lanes.
front=[(10.91,53.96),(10.96,53.91),(10.89,53.92),(10.76,53.85),(10.77,53.75),
       (10.96,53.65),(10.93,53.55),(10.84,53.57),(10.68,53.46),(10.60,53.37),
       (10.72,53.35),(10.84,53.28),(11.10,53.14),(11.18,53.17),(11.27,53.12),
       (11.37,53.06),(11.58,53.04),(11.30,52.88),(11.0,52.91),(10.75,52.84),(10.85,52.4)]
canal=[(9.09,53.88),(9.19,53.94),(9.28,54.01),(9.32,54.09),(9.45,54.13),(9.53,54.19),
       (9.61,54.30),(9.72,54.31),(9.83,54.32),(9.97,54.35),(10.15,54.37)]
delta=[(8.57,53.95),(8.87,53.88),(9.13,53.88),(9.34,53.73),(9.52,53.66),(9.63,53.57),
       (9.78,53.55),(9.93,53.54)]
class Region:
    def __init__(self):
        self.nb=coast.neighbors(W,H)
        self.ids=set(range(W*H))
        self.points=np.array([(393000+x*DX,6148000-5000*y+2500*(x%2)) for x in range(W) for y in range(H)])
        self.ll=np.array(back(*self.points.T)).T
        self.tree=cKDTree(self.points)
        self.a=[bytearray(48) for _ in self.nb]
        self.labels={}
        self.loc={}
        self.ports=set()
        self.air=set()
        self.term={}
        self.meta=[]
        self.geography()
        self.borders()
        self.network()
        self.landscape()
    def xy(self,i):return divmod(int(i),H)
    def nearest(self,lon,lat,valid):
        p=to(lon,lat)
        return min(valid,key=lambda i:((self.points[i,0]-p[0])**2+(self.points[i,1]-p[1])**2,i))
    def geography(self):
        def inside(g):
            return set(map(int,np.flatnonzero(sh.contains_xy(g,*self.points.T))))
        self.land=inside(sh.union_all([g for _,g in features('land')]))
        self.land-=inside(sh.union_all([g for _,g in features('lakes')]))
        # Preserve one navigable channel, with a separate river above Hamburg.
        self.land-=set(self.tree.query(sh.get_coordinates(sh.segmentize(line(delta),300)))[1].tolist())
        with (INPUT/'places.csv').open(encoding='utf8') as source:
            places=list(csv.DictReader(source))
        for r in places:
            if r['Kind']=='island':
                self.land.add(self.nearest(float(r['Lon']),float(r['Lat']),self.ids))
        self.water=self.ids-self.land
        offshore={i for i in self.water if -1 in self.nb[i] and self.ll[i,1]>53.6}
        ocean=set(coast.flood(self.nb,self.water,offshore))
        shoreline={i for i in self.land if set(self.nb[i])&ocean}
        # Put Hamburg's port at the head of the channel. Keep town and port distinct.
        for r in sorted(places,key=lambda r:r['Kind']!='port'):
            lon,lat=float(r['Lon']),float(r['Lat'])
            kind=r['Kind']
            pool={'port':shoreline,'sea':ocean,'water':self.ids}.get(kind,self.land)
            i=self.nearest(lon,lat,pool-self.labels.keys())
            name=r['Name']
            self.loc[name]=i
            self.labels[i]=('#2' if kind in ('water','sea') else '#1' if name.isupper() else '#0')+name
            row=self.a[i]
            row[44]=int(r['VP'])
            if kind in ('metro','city'):row[15]=64
            elif kind not in ('water','sea','island','air'):row[14]=64
            if kind=='port':self.ports.add(i);row[38]|=1
            if kind=='air':self.air.add(i);row[38]|=2
            dist=np.linalg.norm(self.points[i]-to(lon,lat))/1000
            self.meta.append([name,kind,*self.xy(i),round(dist,1),row[44]])
        def shoal(i):
            x,y=self.ll[i]
            return (x<9.1 and (x>8.15 or y<53.95)) or (10.9<x<11.35 and 54.27<y<54.42)
        banks={i for i in ocean if shoal(i) and any(j in shoreline for j in self.nb[i])}
        restricted={i for i in shoreline-self.ports if shoal(i)}
        self.deep=coast.approaches(self.nb,ocean,offshore,self.ports,restricted,banks)
        self.shallow=self.water-self.deep
        coast.shorelines(self.nb,self.a,self.shallow,self.deep)
        self.access=coast.inspect(self.nb,self.shallow,self.deep,self.ports,offshore)
        east=sh.Polygon([to(*p) for p in front+[(14,52.4),(14,54.6),(12,54.55),(11.2,54.14),(10.91,54.05)]])
        self.red=inside(east)
        for i in self.ids:
            row=self.a[i]
            row[39]=int(i not in self.red)
            row[40],row[42]=48,12
            if i in self.land:
                row[43]=sum(1<<d for d,j in enumerate(self.nb[i]) if j in self.land and ((i in self.red)!=(j in self.red)))
    def borders(self):
        # b43 is the permanent border mask. b39 controls whether the two
        # adjacent cells also constitute a hostile front.
        boundary=sh.line_merge(sh.union_all([g for _,g in features('denmark-border')]))
        coords=list(boundary.coords)
        if coords[0][0]>coords[-1][0]:
            coords.reverse()
        north=sh.Polygon(coords+[(800000,coords[-1][1]),(800000,6200000),(300000,6200000),(300000,coords[0][1])])
        self.denmark=set(map(int,np.flatnonzero(sh.contains_xy(north,*self.points.T)))) & self.land
        self.border_edges=[]
        for i in sorted(self.land):
            for d,j in enumerate(self.nb[i]):
                if j not in self.land or j<=i:
                    continue
                if (i in self.red)!=(j in self.red):
                    for k in (i,j):
                        self.a[k][37]=max(80,self.a[k][37])
                    kind='FRG-DDR'
                elif (i in self.denmark)!=(j in self.denmark) and boundary.distance(sh.Point(self.points[i]))<=5000:
                    if i in self.red or j in self.red:
                        raise ValueError('Unexpected Danish ownership')
                    self.a[i][43]|=1<<d
                    self.a[j][43]|=1<<((d+3)%6)
                    kind='FRG-DK'
                else:
                    continue
                self.border_edges.append([kind,*self.xy(i),*self.xy(j),d,self.a[i][37],self.a[j][37]])
        if self.loc['Tonder'] not in self.denmark or self.loc['Flensburg'] in self.denmark:
            raise ValueError('Check the Danish land boundary')

    def network(self):
        lines=[(edge.HYDRO,'Kiel',line(canal)),(edge.HYDRO,'Trave',line([(10.34,53.83),(10.69,53.87),(10.90,53.96)])),
               (edge.HYDRO,'Eider',line([(9.69,54.32),(9.4,54.31),(9.19,54.35),(8.86,54.28)]))]
        for p,g in features('rivers_lake_centerlines'):
            lines.append((edge.HYDRO,p['name'],g))
        for p,g in features('roads'):
            if p['type']=='Ferry Route':continue
            # Do not infer the post-1989 A20 from the modern freeway layer.
            lon,lat=back(*g.centroid.coords[0])
            if p['type']=='Major Highway' and 53.78<lat<54.3 and lon>10.69:continue
            lines.append((edge.ROAD,'A' if p['type']=='Major Highway' else 'B',g))
        lines.extend((edge.RAIL,'rail',g) for _,g in features('railroads'))
        for seq in ['HAMBURG Ahrensburg Bad_Oldesloe LUBECK Travemunde','HAMBURG Norderstedt Neumunster Rendsburg Schleswig Flensburg Aabenraa Haderslev',
                    'HAMBURG Bergedorf Geesthacht Lauenburg Boizenburg Hagenow Ludwigslust','Schleswig Husum Niebull Tonder',
                    'LUBECK Schonberg Grevesmuhlen Wismar Rostock','LUBECK Ratzeburg Molln Buchen Lauenburg','KIEL Rendsburg Heide',
                    'HAMBURG Elmshorn Itzehoe Heide Husum','Neumunster KIEL','LUBECK Bad_Segeberg Neumunster Itzehoe',
                    'Wismar SCHWERIN Ludwigslust Wittenberge','Hagenow Zarrentin Buchen','Schonberg Gadebusch SCHWERIN Parchim']:
            lines.append((edge.ROAD,'B',sh.LineString([self.points[self.loc[q.replace('_',' ')]] for q in seq.split()])))
        votes=edge.trace_sides(self.points,5000,self.nb,lines)
        for group in edge.GROUPS:
            graph=nx.Graph()
            for (gr,i,d),v in votes.items():
                j=self.nb[i][d]
                if gr!=group or i not in self.land or j not in self.land or i>=j:continue
                graph.add_edge(i,j,weight=max(v.values())+('Kiel' in v)*2)
            if group==edge.HYDRO:graph=nx.maximum_spanning_tree(graph)
            else:
                # Remove redundant short triangles, preserving the longer routes.
                for i,j in sorted(list(graph.edges),key=lambda e:graph.edges[e]['weight']):
                    if set(graph[i])&set(graph[j]) and not self.a[i][15] and not self.a[j][15]:
                        graph.remove_edge(i,j)
            for i in sorted(graph):
                names={n for d in range(6) for n in votes.get((group,i,d),{})}
                k=33 if group==edge.RAIL else (32 if 'A' in names else 31) if group==edge.ROAD else (25 if 'Kiel' in names else 23 if 'Elbe' in names or 'Weser' in names else 22)
                self.a[i][k]=sum(1<<self.nb[i].index(j) for j in graph[i])
        self.term=edge.write_terminals(self.a,self.nb,votes,{})
        edge.simplify_frame(self.a,self.nb,self.term)
        edge.validate(self.a,self.nb,self.term)
    def landscape(self):
        for i in sorted(self.land):
            x,y=self.ll[i]
            r=self.a[i]
            if r[14] or r[15] or r[38]:continue
            # Terrain at regional scale, stylised woodlands and low wet ground.
            band=np.sin(14*x+5*y)+np.cos(28*y-6*x)+.35*np.cos(55*x+21*y)
            if x<9.26 and 53.61<y<54.9 and band<-.55:r[8]=64
            elif band>(.55 if y<53.59 or x>10.5 else 1.45):r[27]=64
            elif x>10.3 and 54.02<y<54.38 and band<-.75:r[5]=64
            elif band<.22:r[12]=64
        for i in self.land:
            r=self.a[i]
            if r[15] and any(self.a[j][14] and not self.a[j][15] for j in self.nb[i] if j>=0):r[14]=64
        for i in self.land:
            for k in [5,8,12,14,15,27]:
                if self.a[i][k]:self.a[i][k]=sum(1<<d for d,j in enumerate(self.nb[i]) if j<0 or self.a[j][k]) or 64
    def export(self,doc,out):
        table(out/'Borders.csv','Border X Y OtherX OtherY Direction Fort OtherFort',self.border_edges)
        m=doc.find('MAP')
        m.clear()
        m.attrib.update(version='100',minx='0',miny='0',maxx=str(W-1),maxy=str(H-1),offsetx='0',offsety='0')
        for i,r in enumerate(self.a):
            ET.SubElement(m,'CELL',loc='%d,%d'%self.xy(i),b='/'+'/'.join(map(str,r)))
        for n,(i,label) in enumerate(self.labels.items(),1):
            ET.SubElement(m,'PLACE',ID=str(n),loc='%d,%d'%self.xy(i),name=label)
        table(out/'Places.csv','Name Type X Y ShiftKm VP',self.meta)
        table(out/'Ports.csv','Port X Y SeaPath',[[self.labels[i][2:],*self.xy(i),' '.join('%d,%d'%self.xy(j) for j in path)] for i,path in self.access.routes.items()])
        table(out/'Grid.csv','X Y Longitude Latitude Side Landing Roads Rail Waterway',
              [[*self.xy(i),*np.round(self.ll[i],5),r[39]+1,'normal' if i in self.access.normal else 'amphibious' if i in self.access.amphibious_only else '',r[31]|r[32],r[33],r[22]|r[23]|r[25]] for i,r in enumerate(self.a)])
        table(out/'Terminals.csv','X Y Layer Direction Endpoint Source',[[*self.xy(i),g[0],d,t,n] for (i,g),(d,t,n) in self.term.items()])
