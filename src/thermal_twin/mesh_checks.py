"""Audit planar CAD and exported OpenFOAM ASCII meshes independently."""
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

import numpy as np


def require(ok, message):
    if not ok:
        raise ValueError(message)


def segments(a,b,x,y):
    # Split edges at every block cut to compare differently segmented CAD wires.
    require((a[0]==b[0]) != (a[1]==b[1]), "Non-axial or zero CAD edge")
    points = [(i,j) for i in x for j in y
              if min(a[0],b[0])<=i<=max(a[0],b[0]) and min(a[1],b[1])<=j<=max(a[1],b[1])]
    require(a in points and b in points, "CAD vertex outside block partition")
    return set(zip(points,points[1:]))


def inspect_cad(cfg,geometry=Path("geometry")):
    from thermal_twin.mesh import layout, region, REGIONS

    boxes = layout(cfg)
    x,y = cfg["x"],cfg["y"]
    wires = {name:set() for name in boxes}
    areas = dict.fromkeys(boxes,0.)
    for j in range(len(y)-1):
        for i in range(len(x)-1):
            vertices = [(x[i],y[j]),(x[i+1],y[j]),(x[i+1],y[j+1]),(x[i],y[j+1])]
            for name,(a,b,c,d) in boxes.items():
                if name!=region(i,j) and not (name.startswith("FinZone") and a<=x[i]<c and b<=y[j]<d):
                    continue
                areas[name] += (x[i+1]-x[i])*(y[j+1]-y[j])
                for u,v in zip(vertices,vertices[1:]+vertices[:1]):
                    wires[name] ^= segments(u,v,x,y)
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [(geometry/"HEATWISE_2D.step",REGIONS),
                (geometry/"HEATWISE_fin_zones.step",("FinZone1","FinZone2"))]
        for path,_ in jobs:
            require("SI_UNIT(.MILLI.,.METRE.)" in path.read_text(),"Missing STEP mm")
        with ZipFile(geometry/"HEATWISE_2D.FCStd") as z:
            for obj in ET.fromstring(z.read("Document.xml")).findall(".//ObjectData/Object"):
                part = obj.find(".//Part")
                if part is not None:
                    name = obj.attrib["name"]
                    require(name in boxes,"Unexpected CAD object")
                    path = Path(tmp)/f"{name}.brep"
                    path.write_bytes(z.read(part.attrib["file"]))
                    jobs.append((path,[name]))
        require(sorted(names[0] for _,names in jobs[2:])==sorted(boxes),"FreeCAD part mismatch")
        for path,names in jobs:
            script = Path(tmp)/"inspect.geo"
            script.write_text('SetFactory("OpenCASCADE");\na() = ShapeFromFile("'+path.resolve().as_posix()+'");\n'+"""
For i In {0:#a()-1}
 s=a(i);
 m=Mass Surface{s};
 Printf("AREA %g %.14g",i,m);
 e()=Boundary{Surface{s};};
 For j In {0:#e()-1}
  p()=Boundary{Curve{Abs(e(j))};};
  u()=Point{Abs(p(0))}; v()=Point{Abs(p(1))};
  len=Mass Curve{Abs(e(j))};
  Printf("EDGE %g %.12g %.12g %.12g %.12g %.12g %.12g %.12g",i,u(0),u(1),u(2),v(0),v(1),v(2),len);
 EndFor
EndFor
""")
            log = subprocess.check_output(["gmsh","-parse_and_exit",script],text=True,stderr=subprocess.STDOUT)
            require("Error" not in log and log.count("AREA ")==len(names),f"CAD read failure {path}")
            for i,name in enumerate(names):
                area = float(re.search(fr"^AREA {i} (.+)",log,re.M)[1])
                require(abs(area-areas[name])<1e-6,f"CAD area mismatch {name}")
                edges=set()
                for line in re.findall(fr"^EDGE {i} (.+)",log,re.M):
                    a,b,z,c,d,w,length = map(float,line.split())
                    require(z==w==0 and abs(abs(c-a)+abs(d-b)-length)<1e-7,"Invalid CAD edge")
                    parts = segments((a,b),(c,d),x,y)
                    require(not edges.intersection(parts),"Duplicate CAD edge")
                    edges.update(parts)
                require(edges==wires[name],f"{path} outline mismatch {name}")
    return areas


def array(path, width, dtype):
    body = path.read_text().split("\n(\n",1)[1].split("\n)\n")[0]
    return np.fromstring(body.replace("("," ").replace(")"," "), dtype=dtype,
                         sep=" ").reshape(-1,width)


def verify(case, cfg, factor, areas):
    from thermal_twin.mesh import REGIONS, region, layout

    log = (case/"checkMesh.log").read_text()
    sections = {s.split()[0]:s for s in log.split("Mesh stats ")[1:]}
    require(set(sections)==set(REGIONS), "Missing checkMesh region")
    depth = cfg["depth"]/1000
    stats, sides, interfaces, zones, openings = {}, {}, {}, {}, {}
    pairs = [(a+str(k) if a!="Air" else a,b+str(k))
             for k in (1,2) for a,b in (("Air","CPU"),("Air","SinkBase"),("CPU","SinkBase"))]
    for name, section in sections.items():
        for flag in ("Mesh OK.", "Number of regions: 1 (OK)", "2 solution (non-empty) directions (1 1 0)"):
            require(flag in section, f"{name}: missing {flag}")

        def number(key):
            return float(re.search(re.escape(key)+r"\s*([-+.\deE]+)", section)[1].rstrip("."))

        cells = sum(nx*ny*factor**2 for i,nx in enumerate(cfg["nx"])
                    for j,ny in enumerate(cfg["ny"]) if region(i,j)==name)
        require(number("cells:")==number("hexahedra:")==cells, "Unexpected cell count")
        volume = number("Total volume =")
        require(np.isclose(volume,areas[name]*1e-6*depth,rtol=1e-9,atol=0), f"{name} volume")
        mesh = case/"constant"/name/"polyMesh"
        pts = array(mesh/"points",3,float)
        faces = array(mesh/"faces",5,np.int32)
        require(np.all(faces[:,0]==4) and np.array_equal(np.unique(pts[:,2]),[0,depth]), "Invalid extrusion")
        dx,dy = [float(np.diff(np.unique(axis.round(12))).min().round(12)) for axis in pts.T[:2]]
        stats[name] = dict(cells=cells,volume_m3=volume,min_dx_m=dx,min_dy_m=dy,
                           min_cell_m3=number("Min volume ="),max_aspect=number("Max aspect ratio ="),
                           max_nonorth_deg=number("non-orthogonality Max:"),max_skew=number("Max skewness ="))
        expected = {"frontBack":"empty"}
        if name=="Air":
            expected.update(inlet="patch",outlet="patch",top="wall",bottom="wall")
        if name.startswith("CPU"):
            expected["bottom"]="wall"
        for a,b in pairs:
            if name in (a,b):
                expected[name+"_to_"+(b if a==name else a)]="mappedWall"
        boundary = (mesh/"boundary").read_text()
        for patch, body in re.findall(r"(\w+)\s*\{([^{}]+)\}",boundary):
            if patch=="FoamFile":
                continue
            fields = dict(re.findall(r"(\w+)\s+(\w+);",body))
            require(expected.pop(patch,None)==fields["type"], f"Unexpected patch {name}/{patch}")
            start,n = int(fields["startFace"]),int(fields["nFaces"])
            ids = faces[start:start+n,1:]
            if patch=="frontBack":
                require(n==2*cells and np.all(np.ptp(pts[ids,2],axis=1)==0),"Invalid empty faces")
                continue
            q = pts[ids]
            vectors = np.cross(q[:,1]-q[:,0],q[:,3]-q[:,0])
            area = float(np.linalg.norm(vectors,axis=1).sum())
            if patch in ("inlet","outlet"):
                x = cfg["x"][0 if patch=="inlet" else -1]/1000
                require(np.allclose(q[:,:,0],x) and np.isclose(area,depth*(cfg["y"][-1]-cfg["y"][0])/1000,
                        rtol=1e-10,atol=0),f"{patch} area or location")
                openings[patch]=area
            elif fields["type"]=="mappedWall":
                other = patch.split("_to_")[1]
                require(fields["sampleRegion"]==other and fields["samplePatch"]==other+"_to_"+name
                        and fields["sampleMode"]=="nearestPatchFace","Invalid reciprocal mapping")
                keys = [tuple(sorted(map(tuple,face))) for face in q.round(12)]
                require(len(set(keys))==n and n>0,"Duplicate or missing interface faces")
                sides[name,other] = dict(zip(keys,vectors))
        require(not expected, f"Missing patches {expected}")
    # Each quadrilateral must occur twice, with opposite area vectors.
    for a,b in pairs:
        left,right = sides[a,b], sides[b,a]
        require(left.keys()==right.keys() and np.allclose(list(left.values()),[-right[k] for k in left],
                rtol=1e-9,atol=1e-15), "Interface mismatch")
        interfaces[a+"_to_"+b]=dict(faces=len(left),area_m2=float(np.linalg.norm(list(left.values()),axis=1).sum()))
    for k in (1,2):
        zone = f"FinZone{k}"
        line = re.search(fr"^\s*{zone}\s+(.+)",sections["Air"],re.M)[1]
        n,_,v,*bounds = map(float,line.replace("("," ").replace(")"," ").split())
        a,b,c,d = layout(cfg)[zone]
        i = 1 if k==1 else 5
        require(n==sum(cfg["nx"][i:i+3])*cfg["ny"][2]*factor**2
                and np.isclose(v,areas[zone]*depth*1e-6,rtol=1e-9,atol=0)
                and np.allclose(bounds,np.array([a,b,0,c,d,cfg["depth"]])/1000),"Invalid fin zone")
        zones[zone]=dict(cells=int(n),volume_m3=v)
    return dict(regions=stats,interfaces=interfaces,openings_m2=openings,air_zones=zones,
                total_cells=sum(r["cells"] for r in stats.values()))
