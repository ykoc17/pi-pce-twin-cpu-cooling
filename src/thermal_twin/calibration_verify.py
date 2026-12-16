"""Run independent checks after constructing the bounded response grid."""
import numpy as np
from thermal_twin import calibration as cal, calibration_report as report, calibration_runs as runs
from thermal_twin import cfd, verification as v


def contact_check(sid,other):
    path = cal.OUT/"alternative_contact.json"
    x = v.operating(sid)
    x.pop("Q_m3_h")
    rec = cfd.run(**x,variant="M6",physical={"fin":{"H_W_m3K":other}},partition="development")
    cfd.save(path,rec)
    if rec["status"]!="success":
        raise RuntimeError(f"Check alternative {rec['run_id']}")


def verify():
    h = cal.fit()
    d = cal.dataset()
    values = np.stack([cal.temperatures(d.index,k) for k in cal.NODES])
    report.profile(d,values,h)
    diag = v.load(cal.OUT/"confounding.json")
    other = round(h+diag["equivalent_H_change"])
    tasks = [(s,"coarse",h) for s in d.index]+[(s,"medium",h) for s in v.WINDOWS]
    runs.run(tasks)
    contact_check("ss_0012",other)
    report.report()


if __name__=="__main__":
    verify()
