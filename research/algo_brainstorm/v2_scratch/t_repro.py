import sys, time, json
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
import numpy as np
d = L.ext_data("SUZUKI")
print(d["DX"].names)
print("idx sorted:", all((np.diff(ix) > 0).all() for ix in d["idx"]))
t0=time.time()
for nm, opt in [("spec_default", {}),
                ("pilotB", dict(method="cone", cone_names=["0","a:leaving_group","a:boron_species","id:electrophile","id:nucleophile","s","text","I"],
                                inter_private="pilot", obs="rel", acq="greedy", ties="index", seeds=1, nu2_std=100.0,
                                cfg=dict(n_beta=1, beta_halfwidth=0.0, eps0=0.0, eps1=0.0)))]:
    for tb in ["SUZUKI", "BH"]:
        rows = L.run(tb, opt)
        s = L.summ(rows)
        print(nm, tb, round(s["mean"],2), "walk", round(s["walk"],2), "first", round(s["first"],2), s["per"], f"{time.time()-t0:.0f}s", flush=True)
