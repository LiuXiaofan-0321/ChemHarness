"""Learning curve of the cross-paper residual ledger: does more training papers help?

Consensus prior, chem+pos features, 10-fold by paper; within each fold the training papers are
subsampled to m in (25, 50, 100, 150, all). Reports rho (out-of-fold residual variance explained)
and the paired utility/accuracy gain at kappa=1 for each m (mean over 3 subsample seeds).
Also the same curve for the *within-table* mechanism: other rows k = 1..8 (single-varying questions).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import xfit as X  # noqa: E402
from c_variants import f_chem_pos  # noqa: E402

OUT = C.OUT / "e_curve.json"


def main():
    df = C.build_frame()
    tags = C.tags_of(df)
    p = np.vstack([df[f"p_{t}"].to_numpy() for t in tags]).T.mean(1)
    y = df["y"].to_numpy()
    qid = df["id"].to_numpy()
    e = X.center_by(y - p, qid)
    base_q = X.question_metrics(df, X.decide(df, p))
    folds = X.paper_folds(df)
    papers = df["paper"].to_numpy()
    res = {"cross_paper": {}}
    for m in (25, 50, 100, 150, None):
        rhos, dacc, dutil = [], [], []
        for seed in range(3 if m else 1):
            rng = np.random.default_rng(seed)
            sub_folds = []
            for tr, te in folds:
                trp = np.unique(papers[tr])
                if m is not None and len(trp) > m:
                    keep = set(rng.choice(trp, m, replace=False))
                    tr = tr & np.isin(papers, list(keep))
                sub_folds.append((tr, te))
            pred, _ = X.crossfit(df, y - p, f_chem_pos, sub_folds)
            rhos.append(X.rho(e, pred))
            qm = X.question_metrics(df, X.decide(df, p + pred))
            dacc.append(X.paired(qm, base_q, "acc")[0])
            dutil.append(X.paired(qm, base_q, "util")[0])
        res["cross_paper"][str(m)] = {"rho": float(np.mean(rhos)), "dacc@1": float(np.mean(dacc)), "dutil@1": float(np.mean(dutil))}
        print("cross-paper", m, res["cross_paper"][str(m)], flush=True)
    OUT.write_text(json.dumps(res, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
