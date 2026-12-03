"""Diagnostic only: main-only vs full model (interaction terms), spec class vs v2 class. Memory-light (3 workers, cap 512)."""
import sys, json
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
CAP = dict(cap=512, prune=1e-2)
out = {}
for tb in ["SUZUKI", "BH", "AMIDE"]:
    for nm, o in [("spec main", dict(cfg=dict(CAP))), ("spec full", dict(terms="full", cfg=dict(CAP))),
                  ("v2class main", dict(hset="subsets+sim", prior="size", cfg=dict(CAP))),
                  ("v2class full", dict(hset="subsets+sim", prior="size", terms="full", cfg=dict(CAP)))]:
        s = L.summ(L.run(tb, o, workers=3))
        out.setdefault(nm, {})[tb] = s
        print(f"{L.SHORT[tb]} {nm:16s} steps {s['mean']:5.2f} walk {s['walk']:5.2f} first {s['first']:.2f} top5 {s['top5']:.2f} {[int(x) for x in s['per']]}", flush=True)
        json.dump(out, open("full_diag.json", "w"), indent=1)
