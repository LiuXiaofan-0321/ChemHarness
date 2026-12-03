"""Target-model dissection with a fixed good source model (subsets, size prior, BMA)."""
import sys, json, time
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
SRC = dict(hset="subsets", prior="size")
Pt = dict(obs="rel", nu2_std=100.0, acq="greedy", cfg=dict(n_beta=1, beta_halfwidth=0.0, eps0=0.0, eps1=0.0))
def V():
    v = {}
    v["S-target"] = dict(SRC)
    v["S-target +greedy"] = dict(SRC, acq="greedy")
    v["S-target +EI"] = dict(SRC, acq="ei")
    v["S-target +fixbeta raw"] = dict(SRC, cfg=dict(n_beta=1, beta_halfwidth=0.0))
    v["S-target +wide beta (21 pts, +-2.5, sd 1)"] = dict(SRC, cfg=dict(n_beta=21, beta_halfwidth=2.5, sigma_beta=1.0))
    v["S-target +rel obs beta grid"] = dict(SRC, obs="rel")
    v["S-target +rel obs fixed beta"] = dict(SRC, obs="rel", cfg=dict(n_beta=1, beta_halfwidth=0.0))
    v["S-target +rel fixed beta greedy"] = dict(SRC, obs="rel", acq="greedy", cfg=dict(n_beta=1, beta_halfwidth=0.0))
    v["S-target +nu2 100a^2"] = dict(SRC, nu2_std=100.0)
    v["P-target"] = dict(SRC, **Pt)
    v["P-target +NOP"] = dict(SRC, **dict(Pt, acq="nop"))
    v["P-target +EI"] = dict(SRC, **dict(Pt, acq="ei"))
    v["P-target +raw obs (fixed beta)"] = dict(SRC, **dict(Pt, obs="raw", nu2_std=None))
    v["P-target +beta grid (rel)"] = dict(SRC, **dict(Pt, cfg=dict(eps0=0.0, eps1=0.0)))
    v["P-target +floors"] = dict(SRC, **dict(Pt, cfg=dict(n_beta=1, beta_halfwidth=0.0)))
    v["P-target +nu2 1e4"] = dict(SRC, **dict(Pt, nu2_std=None))
    v["ridge updater"] = dict(SRC, updater="ridge", obs="rel")
    return v
if __name__ == "__main__":
    tabs = sys.argv[1:] or ["SUZUKI", "BH"]
    out = {}
    for tb in tabs:
        for nm, o in V().items():
            s = L.summ(L.run(tb, o)); out.setdefault(nm, {})[tb] = s
            print(f"{L.SHORT[tb]} {nm:42s} steps {s['mean']:5.2f} walk {s['walk']:5.2f} {[int(x) if x==int(x) else round(x,1) for x in s['per']]}", flush=True)
    json.dump(out, open("abl2.json", "w"), indent=1)
