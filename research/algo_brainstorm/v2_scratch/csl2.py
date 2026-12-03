import sys, json
import numpy as np
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import csl
import lab as L
csl.RS = (-np.inf, 1.645)
if __name__ == "__main__":
    import multiprocessing as mp
    tabs = ["SUZUKI", "BH", "AMIDE", "DEOXYF"]
    with mp.get_context("fork").Pool(4) as p:
        res = dict(zip(tabs, p.map(csl.run, tabs)))
    json.dump(res, open("csl2.json", "w"))
    rng = np.random.default_rng(0)
    for tb, r in res.items():
        for hs in ("spec", "subsets+sim"):
            for rr in csl.RS:
                dd = np.array(r[f"{hs}|full|{rr}"]) - np.array(r[f"{hs}|main|{rr}"])
                m = dd[rng.integers(0, len(dd), (4000, len(dd)))].mean(1)
                print(f"{L.SHORT[tb]} {hs:12s} r={rr}: full-main mean {dd.mean():+.2f} [{np.percentile(m,2.5):+.2f},{np.percentile(m,97.5):+.2f}] sum {dd.sum():+.1f}")
