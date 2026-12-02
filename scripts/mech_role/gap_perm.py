"""Supplementary (added after the pre-registration; not part of the frozen plan): permutation p-values for the marginal
agreement gap of every substrate attribute (mean r of pairs sharing the attribute minus pairs not sharing it), with
attribute labels permuted across campaigns (2000 permutations, same group sizes). The campaign bootstrap used in
kernel.py is conservative with 10-15 campaigns; this gives a second, exchangeability-based test.
Writes runs/results/mech_role/kernel/gap_perm.json.  Usage: .venv/bin/python -I scripts/mech_role/gap_perm.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tables as T  # noqa: E402
import kernel as K  # noqa: E402

NPERM = 2000


def main():
    rng = np.random.default_rng(7)
    out = {}
    for tb in T.TABLES:
        cs = T.load(tb)
        n = len(cs)
        P, Q = np.triu_indices(n, 1)
        for f in cs[0].factors:
            lv = T.levels(cs, f)
            Y = K.agreement_matrix(np.array([K.main_profile(c, f, lv) for c in cs]))
            y = Y[P, Q]
            ok = ~np.isnan(y)
            res = {}
            for a in T.ATTRS[tb]:
                lab = np.array([c.attrs[a] for c in cs])

                def gap(l):
                    m = (l[P] == l[Q])[ok]
                    return float(y[ok][m].mean() - y[ok][~m].mean())
                g = gap(lab)
                null = np.array([gap(rng.permutation(lab)) for _ in range(NPERM)])
                res[a] = {"gap": g, "perm_p": float((1 + np.sum(null >= g)) / (1 + NPERM))}
            out[f"{tb}:{f}"] = res
            print(tb, f, {k: (round(v["gap"], 3), round(v["perm_p"], 4)) for k, v in res.items()}, flush=True)
    (T.OUT / "kernel" / "gap_perm.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
