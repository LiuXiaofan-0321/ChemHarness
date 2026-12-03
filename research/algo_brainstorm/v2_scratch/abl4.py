import sys
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
import tables as T
Pt = dict(obs="rel", nu2_std=100.0, acq="greedy", cfg=dict(n_beta=1, beta_halfwidth=0.0, eps0=0.0, eps1=0.0))
for tb in ["SUZUKI", "BH"]:
    chem = {f: ["a:" + a] for f, a in T.chem_route(tb).items()}
    for nm, o in [("chem fixed, sd-scale", dict(hset=chem, **Pt)),
                  ("chem fixed, sd-scale, no pi0", dict(hset=chem, no_pi0=True, **Pt)),
                  ("chem fixed, max-scale", dict(hset=chem, srcscale="max", **Pt)),
                  ("chem fixed, max-scale, no pi0", dict(hset=chem, srcscale="max", no_pi0=True, **Pt)),
                  ("subsets, sd-scale", dict(hset="subsets", prior="size", **Pt)),
                  ("subsets, max-scale", dict(hset="subsets", prior="size", srcscale="max", **Pt)),
                  ("subsets, sd, no pi0", dict(hset="subsets", prior="size", no_pi0=True, **Pt)),
                  ("spec, max-scale", dict(srcscale="max", **Pt)),
                  ("spec hset, P-target", dict(**Pt)),
                  ("heuristic (ridge)", dict(updater="ridge", mean_override="heuristic", obs="rel")),
                  ("heuristic prior, P-target GP", dict(mean_override="heuristic", **Pt))]:
        s = L.summ(L.run(tb, o))
        print(f"{L.SHORT[tb]} {nm:34s} steps {s['mean']:.2f} walk {s['walk']:.2f} first {s['first']:.2f} top5 {s['top5']:.2f} {[int(x) for x in s['per']]}", flush=True)
