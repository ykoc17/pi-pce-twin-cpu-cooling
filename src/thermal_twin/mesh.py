"""Generate a fresh, one-cell-deep OpenCFD v2512 mesh without solver fields."""
import json
import os
from pathlib import Path
import subprocess
import time

CONFIG = Path("configs/cfd/mesh.json")
OUTPUT = Path("results/mesh")
RUNS = Path("runs/cfd/mesh")
REGIONS = ("Air", "CPU1", "SinkBase1", "CPU2", "SinkBase2")


def layout(cfg):
    x, y = cfg["x"], cfg["y"]
    if (cfg["units"] != "mm" or cfg["depth"] <= 0 or len(x)!=10 or len(y)!=5
            or len(cfg["nx"])!=9 or len(cfg["ny"])!=4
            or any(b <= a for axis in (x,y) for a,b in zip(axis,axis[1:]))
            or any(type(n) is not int or n<1 for n in cfg["nx"]+cfg["ny"]+list(cfg["levels"].values()))):
        raise ValueError("Invalid HEATWISE mesh configuration")
    boxes = {"Air":(x[0],y[0],x[-1],y[-1])}
    for k,i in enumerate((2,6),1):
        boxes[f"CPU{k}"] = (x[i],y[0],x[i+1],y[1])
        boxes[f"SinkBase{k}"] = (x[i-1],y[1],x[i+2],y[2])
        boxes[f"FinZone{k}"] = (x[i-1],y[2],x[i+2],y[3])
    return boxes


def region(i,j):
    for k,c in enumerate((2,6),1):
        if j==0 and i==c:
            return f"CPU{k}"
        if j==1 and abs(i-c)<=1:
            return f"SinkBase{k}"
    return "Air"


def foam(name, body):
    return ("FoamFile\n{\n version 2.0; format ascii; class dictionary; object "
            +name+";\n}\n"+body+"\n")


def block_dict(cfg, factor):
    layout(cfg)
    points = {}
    blocks = []
    patches = {}
    for j,ny in enumerate(cfg["ny"]):
        for i,nx in enumerate(cfg["nx"]):
            corners = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            ids = [points.setdefault((cfg["x"][a],cfg["y"][b],z),len(points))
                   for z in (0,cfg["depth"]) for a,b in corners]
            def face(*indices):
                return "("+" ".join(str(ids[n]) for n in indices)+")"
            blocks.append(f"hex {face(*range(8))} {region(i,j)} ({nx*factor} {ny*factor} 1) simpleGrading (1 1 1)")
            patches.setdefault("frontBack",[]).extend([face(0,3,2,1),face(4,5,6,7)])
            if i==0:
                patches.setdefault("inlet",[]).append(face(0,4,7,3))
            if i==8:
                patches.setdefault("outlet",[]).append(face(1,2,6,5))
            if j==0:
                patches.setdefault("bottom",[]).append(face(0,1,5,4))
            if j==3:
                patches.setdefault("top",[]).append(face(3,7,6,2))
    boundary = []
    for name,faces in patches.items():
        kind = {"frontBack":"empty","inlet":"patch","outlet":"patch"}.get(name,"wall")
        boundary.append(f"{name} {{ type {kind}; faces ({' '.join(faces)}); }}")
    vertices = [f"({a} {b} {c})" for a,b,c in points]
    return foam("blockMeshDict","scale 0.001;\n"+"".join(
        name+"\n(\n"+"\n".join(items)+"\n);\n" for name,items in
        [("vertices",vertices),("blocks",blocks),("boundary",boundary)]))


def render(case,cfg,factor):
    system = case/"system"
    system.mkdir(parents=True)
    (case/"constant").mkdir()
    (system/"controlDict").write_text(foam("controlDict","""application blockMesh;
startFrom startTime; startTime 0; stopAt endTime; endTime 0;
deltaT 1; writeControl timeStep; writeInterval 1;
writeFormat ascii; writePrecision 14; writeCompression off;"""))
    for name in ("fvSchemes","fvSolution"):
        (system/name).write_text(foam(name,"ddtSchemes {} gradSchemes {} divSchemes {} laplacianSchemes {}" if name=="fvSchemes" else ""))
    (system/"blockMeshDict").write_text(block_dict(cfg,factor))
    actions = []
    for k in (1,2):
        a,b,c,d = layout(cfg)[f"FinZone{k}"]
        actions.append(f"""{{ name fins{k}; type cellSet; action new; source boxToCell;
 box ({a/1000} {b/1000} 0) ({c/1000} {d/1000} {cfg['depth']/1000}); }}
{{ name FinZone{k}; type cellZoneSet; action new; source setToCellZone; set fins{k}; }}""")
    (system/"Air").mkdir()
    (system/"Air/topoSetDict").write_text(foam("topoSetDict","actions\n(\n"+"\n".join(actions)+"\n);"))
    (case/"constant/regionProperties").write_text(foam("regionProperties",
        "regions (fluid (Air) solid (CPU1 SinkBase1 CPU2 SinkBase2));"))


def generate(case,cfg,factor):
    render(case,cfg,factor)
    timings = {}
    def run(name,*cmd):
        log = case/(name+".log")
        start = time.perf_counter()
        with log.open("w") as stream:
            result = subprocess.run(cmd,cwd=case,env={**os.environ,"PWD":str(case.resolve())},stdout=stream,stderr=subprocess.STDOUT)
        timings[name] = round(time.perf_counter()-start,4)
        if result.returncode:
            raise RuntimeError(f"{cmd} failed: see {log}")
    run("blockMesh","blockMesh")
    run("split","splitMeshRegions","-cellZonesOnly","-overwrite")
    run("zones","topoSet","-region","Air","-constant")
    run("checkMesh","checkMesh","-constant","-allRegions","-allGeometry","-allTopology")
    return timings


def report(root, cfg, areas):
    import re
    from thermal_twin.mesh_checks import verify
    from thermal_twin.mesh_plots import figures

    summary = {"configuration": cfg, "cad_mm2": areas, "levels": {}}
    logs = {}
    for level, factor in cfg["levels"].items():
        case = root/level
        result = verify(case,cfg,factor,areas)
        times = json.loads((case/"times.json").read_text())
        result["seconds"] = times
        result["generation_s"] = round(sum(times[k] for k in ("blockMesh","split","zones")),4)
        summary["levels"][level] = result
        log = (case/"checkMesh.log").read_text()
        logs[level] = re.sub(r"^(Host|Case|PID) +: .*\n","",log,flags=re.M)
        print(level, result["total_cells"], result["generation_s"], "s generation")
    OUTPUT.mkdir(parents=True,exist_ok=True)
    figures(root,cfg,summary["levels"],OUTPUT)
    for level,log in logs.items():
        (OUTPUT/f"{level}.checkMesh.txt").write_text(log)
    (OUTPUT/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")


def main():
    import tempfile
    from thermal_twin.mesh_checks import inspect_cad

    cfg = json.loads(CONFIG.read_text())
    areas = inspect_cad(cfg)
    RUNS.mkdir(parents=True,exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=RUNS))
    print("Mesh cases",root,flush=True)
    for level,factor in cfg["levels"].items():
        case = root/level
        times = generate(case,cfg,factor)
        (case/"times.json").write_text(json.dumps(times))
    report(root,cfg,areas)


if __name__ == "__main__":
    main()
