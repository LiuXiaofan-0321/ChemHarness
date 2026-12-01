"""Re-check of the cross-paper chemistry ledger with the full chemharness.features.chem_features
(identity + LLM class labels + RDKit descriptors + numeric + absent), if the label cache exists.
Consensus prior and DeepSeek-Flash; near and far; same protocol as c_variants.py.
"""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, xfit as X
from chemharness import features as F
from c_variants import evaluate, f_pos

def main():
    df = C.build_frame(); tags = C.tags_of(df)
    items = {it.id: it for it in C.load_items()}
    cache = {}
    for it in items.values():
        for j in range(it.n):
            cache[(it.id, j)] = F.chem_features(it, j)
    ncls = sum(any(k.startswith("cls|") for k in f) for f in cache.values())
    print(f"options with class-label features: {ncls}/{len(cache)}; labels loaded {len(F.load_labels())}")
    def f_full(r):
        return dict(cache[(r["id"], r["j"])])
    def f_full_pos(r):
        f = f_full(r); f.update(f_pos(r)); return f
    def f_cls_only(r):
        return {k: v for k, v in cache[(r["id"], r["j"])].items() if k.split("|")[0] in ("cls", "rd", "absent", "num")}
    priors = {"consensus": np.vstack([df[f"p_{t}"].to_numpy() for t in tags]).T.mean(1),
              "deepseek-flash__s0": df["p_deepseek-flash__s0"].to_numpy(), "glm-4.5-air__s0": df["p_glm-4.5-air__s0"].to_numpy()}
    y = df["y"].to_numpy(); qid = df["id"].to_numpy(); yc = df["yc"].to_numpy()
    out = {}
    lines = ["| mode | prior | features | rho(e) | rho(y, no-LLM) | dacc@0.5 | dacc@1 | dutil@1 | dacc@gate |", "|---|---|---|---|---|---|---|---|---|"]
    for mode in ("near", "far"):
        folds = X.paper_folds(df) if mode == "near" else X.class_folds(df)
        for fname, fn in (("chem_full", f_full), ("cls+rd+num+absent (no identity)", f_cls_only), ("chem_full+pos", f_full_pos)):
            predy, _ = X.crossfit(df, y, fn, folds)
            rho_y = X.rho(yc, predy)
            for pname, p in priors.items():
                base_q = X.question_metrics(df, X.decide(df, p))
                e = X.center_by(y - p, qid)
                pred, _ = X.crossfit(df, y - p, fn, folds)
                ev = evaluate(df, p, pred, folds, base_q); ev["rho"] = X.rho(e, pred); ev["rho_y_noLLM"] = rho_y
                out[f"{mode}|{pname}|{fname}"] = ev
                lines.append(f"| {mode} | {pname} | {fname} | {ev['rho']:+.3f} | {rho_y:+.3f} | {X.fmt(*ev['dacc@0.5'])} | {X.fmt(*ev['dacc@1.0'])} | {X.fmt(*ev['dutil@1.0'])} | {X.fmt(*ev['dacc@gate'])} |")
                print(lines[-1], flush=True)
    (C.OUT / "c_chemfull.json").write_text(json.dumps(out, indent=1, default=float))
    (C.OUT / "c_chemfull.md").write_text("\n".join(lines) + "\n")

if __name__ == "__main__":
    main()
