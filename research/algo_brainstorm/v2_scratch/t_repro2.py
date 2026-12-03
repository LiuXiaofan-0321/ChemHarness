import sys
sys.path.insert(0, "/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/scratchpad/v2")
import lab as L
PB = dict(method="cone", cone_names=["0","a:halogen","a:arene","a:ring","s","text","I"], inter_private="pilot", obs="rel", acq="greedy",
          ties="index", seeds=1, nu2_std=100.0, cfg=dict(n_beta=1, beta_halfwidth=0.0, eps0=0.0, eps1=0.0))
for imp in [None, "mean"]:
    rows = L.run("BH", dict(PB, impute=imp)); s = L.summ(rows); print(imp, round(s["mean"],2), s["per"])
