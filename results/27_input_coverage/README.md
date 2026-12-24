# Experimental and synthetic input coverage

Run `PYTHONPATH=src .venv-linux/bin/python scripts/input_coverage.py` from the repository root. The script compares the original input designs with the released sample IDs and coordinates. Only input coordinates and partition identifiers are used. Training refers to the first 50 simulations.

The 15 windows in Cases 1, 2, 3 and 5 define the convex hull. Case 4 is shown separately. Each coordinate is scaled to the frozen reference interval [0,1], so the 3D hull volume is the fraction of the full reference box. Membership includes the boundary (tolerance 1e-10 in scaled coordinates). The facet inequality and Delaunay tests agree for every point. The training flags also reproduce the archived classification.

In membership.csv the letters P, T and S refer to total CPU power, inlet temperature and fan setpoint. Each projected polygon is the convex hull of the corresponding coordinate pairs. Projection can hide a mismatch in the omitted coordinate. In counts.csv, projected_only counts points inside all three projected polygons but outside the 3D hull. These include tr002, tr008, tr014, te016, te038 and Case 4 window 14. Coincident projections are shown without jitter.

The 17.38% volume fraction describes geometry. The sample counts describe particular finite designs. Neither establishes the physical accuracy of M1 throughout the hull. The independent synthetic test assesses approximation of M1.

Run `PYTHONPATH=src .venv-linux/bin/python scripts/coverage_3d.py` for the 3D view. The camera angle minimizes marker overlap without changing coordinates. The green triangular faces join the development hull vertices. Marker fill for synthetic points encodes membership in 3D regardless of apparent overlap in this static view.
