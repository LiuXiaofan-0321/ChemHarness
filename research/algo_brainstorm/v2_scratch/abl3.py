import sys, json, collections
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
import tables as T
Pt = dict(obs="rel", nu2_std=100.0, acq="greedy", cfg=dict(n_beta=1, beta_halfwidth=0.0, eps0=0.0, eps1=0.0))
for tb in ["SUZUKI", "BH"]:
    chem = {f: ["a:" + a] for f, a in T.chem_route(tb).items()}
    for nm, o in [("S hset spec", {}), ("S hset subsets/size", dict(hset="subsets", prior="size")),
                  ("S fixed chem routes", dict(hset=chem)), ("P-target fixed chem routes", dict(hset=chem, **Pt)),
                  ("S fixed chem routes, ridge", dict(hset=chem, updater="ridge", obs="rel"))]:
        rows = L.run(tb, o)
        s = L.summ(rows)
        c = collections.defaultdict(collections.Counter)
        for r in rows:
            for k, v in r.get("stage1_top", {}).items():
                c[k][v] += 1
        print(f"{L.SHORT[tb]} {nm:30s} steps {s['mean']:.2f} walk {s['walk']:.2f}", {k: dict(v) for k, v in c.items()}, flush=True)
