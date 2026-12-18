# Local simulation storage

Run `python scripts/workspace.py runs` from the project root after batches. Open `runs/by_model/index.csv` for status, inputs, temperature and location, or browse `by_model/M1/{development,train,test}`. Links point to the original attempts. Editing through a link edits the actual case. The view is generated locally and covers pipeline run.json records only.

| Under cfd/ | Purpose |
| --- | --- |
| M0 | Initial baseline commissioning cases |
| mesh | Shared mesh generation and checks |
| verification | Numerical sensitivity and worker benchmarks |
| pipeline | Shared M0, M1 and variant cache. Each partition contains configuration hashes, then unique attempts with logs and case files. datasets contains batch manifests. |
| validation_v1 | Separate frozen experimental runs with predicted and measured airflow |

Keep the cache paths stable for resume and provenance. Local files are excluded from Git. A new clone can use the published datasets and models without these large cases. Separate parameter experiments live in studies/ and should be archived explicitly if needed.
