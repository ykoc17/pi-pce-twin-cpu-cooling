# Stage II geometry and mesh review

**Ready for manual review.** Three grids passed 15 regional checks. This establishes geometric consistency. Heat transfer, pressure loss, wall resolution under flow and solution convergence remain untested.

## Reproduce from the repository root

Use the [Linux environment](README.md) with the editable package installed. External requirements are the Gmsh CLI with OpenCASCADE (tested with 4.12.1) and OpenCFD OpenFOAM v2512, build `_bd2b6720-20260127`, double precision, 32-bit labels. FreeCAD was unavailable in the Linux shell. The native document was inspected through its XML and archived BREP shapes. The macro was reviewed without running it. The checked environment also exposes chtMultiRegionFoam, which this workflow never invokes.

```bash
source .venv-linux/bin/activate
source /usr/lib/openfoam/openfoam2512/etc/bashrc
command -v gmsh blockMesh splitMeshRegions topoSet checkMesh
python -m thermal_twin.mesh
python -m pytest -q tests/test_mesh.py
```

[Configuration](../configs/cfd/mesh.json) gives coordinates and depth in mm, interval counts nx and ny, and integer in-plane refinement factors. [Generation](../src/thermal_twin/mesh.py) creates a fresh directory under runs/cfd/mesh, prints its path and retains dictionaries, meshes, timings and logs there. Each run refreshes [summary.json](../results/mesh/summary.json), regional logs and PDF/PNG figures. The summary embeds the configuration. Timings and log timestamps vary. CAD and OpenFOAM integration tests skip if their executables are absent. The production command requires both toolchains.

1. [Audit](../src/thermal_twin/mesh_checks.py) the two STEP files and all seven native shapes before generating any grids. Check millimetre STEP units, planar straight edges, subdivided boundary segments and areas against the partition. STEP faces are expected in the supplied export order. Re-exporting may require reviewing that ordering.
2. Run `blockMesh` with 36 shared-vertex blocks, uniform spacing within each block, scale 0.001 and one cell through depth. Split the five disjoint cell zones with `splitMeshRegions -cellZonesOnly -overwrite`. Use the named regional meshes for subsequent work.
3. Run `topoSet -region Air -constant` after splitting to select both fin envelopes by cell centre. This keeps them inside the fluid.
4. Run `checkMesh -constant -allRegions -allGeometry -allTopology` so reciprocal mapped patches can resolve their neighbours. Require one connected component and two active directions per region, all hex cells, expected counts and volumes, and a passing status for each. Read exported ASCII points, faces and boundaries for additional checks. Compare contact vertices to 12 decimal places in metres and verify opposite area vectors.

## Geometry and assumptions

[Geometry notes](../geometry/HEATWISE_geometry_notes.txt) describe the provenance. [FreeCAD](../geometry/HEATWISE_2D.FCStd), [main STEP](../geometry/HEATWISE_2D.step) and [fin STEP](../geometry/HEATWISE_fin_zones.step) agree. All source geometry remains unchanged. The five material faces tile 20,320 mm² at z = 0 without gaps or solid overlap. Air occupies 19,240 mm². The under-base overhangs remain open to air. The two fin masks each coincide with 2,160 mm² of air and contribute no additional volume.

![Longitudinal section and CPU 1 detail](../results/mesh/geometry.png)

| Item | Representation | Evidence and consequence |
|---|---|---|
| Server | One 508 × 40 mm section, flow along +x | CAD dimensions only. Winterfell and Leopard V3.1 references leave exact hardware identity unresolved. Nine servers and 18 CPUs are represented by one two-CPU passage. |
| CPU1, CPU2 | x = 217.5–262.5 and 357.5–402.5 mm, y = 0–4 mm, each 180 mm² | Upstream and downstream labels follow CAD. Confirm correspondence to logged sockets before assigning unequal power. |
| SinkBase1, SinkBase2 | x = 195–285 and 335–425 mm, y = 4–8 mm, each 360 mm² | Direct 45 mm CPU contact. No explicit interface layer. Contact resistance remains open. |
| FinZone1, FinZone2 | Same x as corresponding base, y = 8–32 mm | Inactive air zones. Later assess both flow resistance and thermal coupling to the base. Bare bases alone serve debugging only. |
| Depth | z = 0–165.1 mm | Reference board width from the geometry notes. Clear flow width remains unmeasured. Full-width extrusion homogenizes CPU and base geometry and omits transverse bypass. |
| Flow distribution | One of nine passages | Equal split and zero bypass remain assumptions. Confirm tunnel flow scope and leakage before prescribing velocity. |

### Area and volume checks

The sum of exported face areas at **each** opening equals 0.040 × 0.1651 = **0.006604 m²** on all grids. Regional checkMesh totals agree with CAD area times effective depth within relative tolerance 1e-9. **Each CPU occupies 0.045 × 0.004 × 0.1651 = 0.000029718 m³** in this model. Each base occupies 0.000059436 m³ and Air occupies 0.003176524 m³. These are modeled volumes. Actual package volumes remain unknown.

If Q(S) in m³/h represents all nine passages equally, the future mean inlet speed is Q(S)/(3600 × 9 × 0.006604) m/s. For prescribed nine-server CPU power P in W and equal server allocation, divide each socket's share of P/9 by its modeled volume to obtain W/m³. The socket split remains open. Changing depth at fixed power and flow changes both quantities.

## Boundary and region contract

| Region | Patch or zone | Meaning |
|---|---|---|
| All five | frontBack | Both z planes, empty, exactly two faces per cell |
| Air | inlet, outlet | patch at x = 0 and 508 mm respectively |
| Air | top, bottom | wall at y = 40 and exposed y = 0 mm |
| CPU1, CPU2 | bottom | wall at y = 0 under each CPU |
| Air | FinZone1, FinZone2 | cell zones only, no separate patches |
| Each adjacent A, B | A_to_B and B_to_A | reciprocal mappedWall using nearestPatchFace, with conformal face geometry |

No external thermal conditions or field coupling have been assigned. For each k = 1, 2 the table gives counts on **one side** of each matched interface.

| Pair | Area per pair (m²) | Coarse | Medium | Fine |
|---|---:|---:|---:|---:|
| Air ↔ CPUk sides | 0.0013208 | 16 | 32 | 64 |
| Air ↔ SinkBasek top, sides and underside overhangs | 0.0236093 | 196 | 392 | 784 |
| CPUk ↔ SinkBasek | 0.0074295 | 60 | 120 | 240 |

## Mesh evidence

| Grid and checkMesh report | Air | Each CPU | Each base | Total | Each fin subset | Generation (s) | checkMesh (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Coarse](../results/mesh/coarse.checkMesh.txt) | 21,352 | 480 | 960 | 24,232 | 2,880 | 0.85 | 0.59 |
| [Medium](../results/mesh/medium.checkMesh.txt) | 85,408 | 1,920 | 3,840 | 96,928 | 11,520 | 4.20 | 3.46 |
| [Fine](../results/mesh/fine.checkMesh.txt) | 341,632 | 7,680 | 15,360 | 387,712 | 46,080 | 19.28 | 10.84 |

Wall times cover one serial run. Generation sums blockMesh, splitting and zone creation. All regions had zero maximum non-orthogonality. Maximum 2D aspect ratios were 3 in Air and 1.5 in solids. The empty dimension is excluded from that measure.

| Grid | Min dx × dy (mm) | Min cell volume (m³) | Max skewness | Cells across each 4 mm thickness |
|---|---|---:|---:|---:|
| Coarse | 0.75 × 0.50 | 6.19125e-8 | 4.45e-13 or less | 8 |
| Medium | 0.375 × 0.25 | 1.5478125e-8 | 1.04e-12 or less | 16 |
| Fine | 0.1875 × 0.125 | 3.86953125e-9 | 1.78e-12 or less | 32 |

Coarse air cell centres lie 0.25 mm from the lower wall and base underside, 0.375 mm from CPU sides, 0.50 mm above the base and 0.333 mm below the top wall. Divide distances by two and four on medium and fine grids. The coarse fin height spans 24 cells. There is no wall grading. Evaluating y+ requires a flow solution and a wall treatment choice.

![Same upstream contact on all grids](../results/mesh/refinement.png)

checkMesh writes twoInternalFacesCells sets at corners and multiZoneCells for the air cells also assigned to fin zones. The latter counts equal twice the per-fin counts. Each material mesh remains connected and all regional checks pass. Thermal flux continuity and grid independence still need solution-based tests.

## Review boundary

The [setpoint contract](setpoint.md) and [control decision](workload.md) stand. Future CFD maps P, inlet temperature and Q(S) to maximum CPU temperature and secondary pressure drop for given physical parameters. Only S is controlled. No experimental records, including reserved case 4, enter meshing. No solver or synthetic runs were started. See [D18 and D19](decisions.md) for review items and the later sequential sampling plan.
