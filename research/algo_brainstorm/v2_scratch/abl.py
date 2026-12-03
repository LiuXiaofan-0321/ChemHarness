"""Two-directional ablation: spec main-only (S) <-> pilot B (P), plus heuristic reproduction and prior x updater."""
import sys, json, time
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
import numpy as np

CONE = {"SUZUKI": ["0", "a:leaving_group", "a:boron_species", "id:electrophile", "id:nucleophile", "s", "text", "I"],
        "BH": ["0", "a:halogen", "a:arene", "a:ring", "s", "text", "I"]}
S = dict()
P_obs = dict(obs="rel", nu2_std=100.0)
P_beta = dict(n_beta=1, beta_halfwidth=0.0)
P_floor = dict(eps0=0.0, eps1=0.0)

def P(tb, **kw):
    o = dict(method="cone", cone_names=CONE[tb], inter_private="pilot", obs="rel", acq="greedy", ties="index", seeds=1,
             nu2_std=100.0, impute="mean", cfg=dict(P_beta, **P_floor))
    o.update(kw)
    return o

def variants(tb):
    v = {}
    v["S"] = {}
    v["S+greedy"] = dict(acq="greedy")
    v["S+relobs(fixed beta, nu2 100a^2)"] = dict(obs="rel", nu2_std=100.0, cfg=dict(P_beta))
    v["S+rel(beta grid)"] = dict(obs="rel")
    v["S+fixbeta(raw)"] = dict(cfg=dict(P_beta))
    v["S+nofloor"] = dict(cfg=dict(P_floor))
    v["S+eta0"] = dict(cfg=dict(eta=0.0))
    v["S+map_hyp"] = dict(map_hyp=True)
    v["S+ties_index_1seed"] = dict(ties="index", seeds=1)
    v["S+cone_dict(MAP)"] = dict(method="cone", cone_names=CONE[tb])
    v["S+cone_dict, pilot inter var"] = dict(method="cone", cone_names=CONE[tb], inter_private="pilot")
    v["S+hset add2 (BMA)"] = dict(hset="add2")
    v["S+hset subsets+sim (BMA, size prior)"] = dict(hset="subsets+sim", prior="size")
    v["S+hset subsets (BMA, size prior)"] = dict(hset="subsets", prior="size")
    v["S+hset nosim"] = dict(hset="nosim")
    v["P"] = P(tb)
    v["P+raw obs, beta grid, nu2 1e4"] = P(tb, obs="raw", nu2_std=None, cfg=dict(P_floor))
    v["P+NOP"] = P(tb, acq="nop")
    v["P+EI"] = P(tb, acq="ei")
    v["P+floors"] = P(tb, cfg=dict(P_beta))
    v["P+spec inter var"] = P(tb, inter_private="spec")
    v["P+random ties 5 seeds"] = P(tb, ties="random", seeds=None)
    v["P+additive impute"] = P(tb, impute=None)
    v["P+spec source model (BMA spec hset)"] = P(tb, method="spec")
    v["P+spec source, hset add2"] = P(tb, method="spec", hset="add2")
    v["P+spec source, subsets+sim size prior"] = P(tb, method="spec", hset="subsets+sim", prior="size")
    v["P+spec source, subsets size prior"] = P(tb, method="spec", hset="subsets", prior="size")
    v["P+spec source, nosim"] = P(tb, method="spec", hset="nosim")
    v["P cone -text"] = P(tb, cone_names=[n for n in CONE[tb] if n != "text"])
    v["P cone -text -id"] = P(tb, cone_names=[n for n in CONE[tb] if n != "text" and not n.startswith("id:")])
    v["P cone -text -id -s (=0+attrs+I)"] = P(tb, cone_names=[n for n in CONE[tb] if n not in ("text", "s") and not n.startswith("id:")])
    v["P cone {0,s,I}"] = P(tb, cone_names=["0", "s", "I"])
    v["P cone {0,text,I}"] = P(tb, cone_names=["0", "text", "I"])
    v["P cone {0,I}"] = P(tb, cone_names=["0", "I"])
    # heuristic reproduction and prior x updater
    v["H: chem prior + ridge (rel)"] = dict(updater="ridge", mean_override="heuristic", obs="rel")
    v["H prior + ARC GP (S target model, NOP)"] = dict(mean_override="heuristic")
    v["H prior + ARC GP greedy"] = dict(mean_override="heuristic", acq="greedy")
    v["S prior + ridge"] = dict(updater="ridge", obs="rel")
    v["P prior + ridge"] = P(tb, updater="ridge", ties="random", seeds=None)
    return v

if __name__ == "__main__":
    tabs = sys.argv[1:] or ["SUZUKI", "BH"]
    out = {}
    t0 = time.time()
    for tb in tabs:
        for nm, o in variants(tb).items():
            rows = L.run(tb, o)
            s = L.summ(rows)
            out.setdefault(nm, {})[tb] = s
            print(f"{L.SHORT[tb]} {nm:42s} steps {s['mean']:5.2f} walk {s['walk']:5.2f} first {s['first']:.2f} top5 {s['top5']:.2f} {[int(x) if x==int(x) else round(x,1) for x in s['per']]}", flush=True)
    json.dump(out, open("abl.json", "w"), indent=1)
    print(f"{time.time()-t0:.0f}s")
