"""Figure: a chemistry example of 'similar in description, not in effect' on the Suzuki table (T1).

(a) Where the ligand and the base act in the Suzuki-Miyaura cycle, and which substrate feature each step sees.
(b) For one target (6-chloroquinoline + indazole boronic acid), three neighbours with almost the same fingerprint
    similarity (0.79-0.82): the correlation of each neighbour's ligand and base main effects with the target's.

Data: data/raw/hte_suzuki/experiment_index.csv (Perera et al. 2018, EDBO copy). Main effect = mean relative yield
per level over the other two factors, centred. Writes paper/fig_mechanism.{png,pdf}.
Usage: .venv/bin/python -I scripts/make_mechanism_figure.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from rdkit import Chem, DataStructs, RDLogger  # noqa: E402
from rdkit.Chem import rdFingerprintGenerator  # noqa: E402

RDLogger.DisableLog("rdApp.*")
ROOT = Path(__file__).resolve().parents[1]
df = pd.read_csv(ROOT / "data/raw/hte_suzuki/experiment_index.csv")
GEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)


def lg(s):
    if "S(" in s or "OS" in s:
        return "OTf"
    for x in ("Cl", "Br", "I"):
        if x in s:
            return x
    return "?"


def bs(s):
    if "[B-]" in s:
        return "BF$_3$K"
    if "B4OC" in s or "OC(C)(C)" in s:
        return "Bpin"
    return "B(OH)$_2$"


def fp(s):
    return GEN.GetFingerprint(Chem.MolFromSmiles(s))


tasks = {}
for (e, n), g in df.groupby(["Electrophile_SMILES", "Nucleophile_SMILES"]):
    tasks[(lg(e), bs(n))] = (e, n, g)


def main_effect(g, f):
    rel = g["yield"] / g["yield"].max()
    m = rel.groupby(g[f]).mean()
    return m - m.mean()


def sim(a, b):
    (ea, na, _), (eb, nb, _) = tasks[a], tasks[b]
    return (DataStructs.TanimotoSimilarity(fp(ea), fp(eb)) + DataStructs.TanimotoSimilarity(fp(na), fp(nb))) / 2


def corr(a, b, f):
    x, y = main_effect(tasks[a][2], f), main_effect(tasks[b][2], f)
    return float(np.corrcoef(x.values, y.reindex(x.index).values)[0, 1])


TARGET = ("Cl", "B(OH)$_2$")
NEIGH = [(("Cl", "Bpin"), "same leaving group"), (("Br", "B(OH)$_2$"), "same boron reagent"),
         (("Cl", "BF$_3$K"), "highest fingerprint\nsimilarity")]
rows = [(f"{k[0]} / {k[1]}\n{why}", sim(TARGET, k), corr(TARGET, k, "Ligand_SMILES"), corr(TARGET, k, "Base_SMILES"))
        for k, why in NEIGH]
for r in rows:
    print(r[0].replace("\n", " "), "sim %.2f ligand r %.2f base r %.2f" % r[1:])

C_LIG, C_BASE, INK, MUTED, BOX = "#2a78d6", "#eb6834", "#2b2b29", "#8a8a85", "#f3f2ee"
plt.rcParams.update({"font.size": 7.2, "font.family": "DejaVu Sans", "axes.edgecolor": MUTED,
                     "xtick.color": INK, "ytick.color": INK, "axes.labelcolor": INK})
fig = plt.figure(figsize=(6.9, 2.15))
axA = fig.add_axes([0.0, 0.0, 0.52, 1.0])
axB = fig.add_axes([0.665, 0.17, 0.32, 0.72])

# ---------------------------------------------------------------- (a) mechanism schematic
axA.set_xlim(0, 10)
axA.set_ylim(0, 6.2)
axA.axis("off")


def box(x, y, w, h, text, fc=BOX, ec=MUTED, bold=False, color=INK):
    axA.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.18", fc=fc, ec=ec, lw=0.7))
    axA.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=6.8, color=color,
             fontweight="bold" if bold else "normal")


def arrow(p, q, color=MUTED, style="-|>", lw=0.8, ls="-"):
    axA.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=7, color=color, lw=lw, linestyle=ls,
                                  shrinkA=1, shrinkB=1))


axA.text(0.05, 6.0, "(a)", fontsize=8, fontweight="bold", color=INK, va="top")
# catalytic steps
box(0.5, 2.6, 2.7, 1.0, "oxidative addition\nPd(0)L + Ar–X")
box(3.65, 2.6, 2.7, 1.0, "transmetalation\nAr–Pd–X + Ar′–B")
box(6.8, 2.6, 2.7, 1.0, "reductive\nelimination → Ar–Ar′")
arrow((3.2, 3.1), (3.65, 3.1))
arrow((6.35, 3.1), (6.8, 3.1))
# conditions acting on steps
box(0.95, 4.6, 1.8, 0.75, "ligand", fc="#e3eefb", ec=C_LIG, bold=True, color=C_LIG)
box(4.1, 4.6, 1.8, 0.75, "base", fc="#fde9e0", ec=C_BASE, bold=True, color=C_BASE)
arrow((1.85, 4.6), (1.85, 3.62), color=C_LIG, lw=1.1)
arrow((5.0, 4.6), (5.0, 3.62), color=C_BASE, lw=1.1)
# substrate features each step sees
box(0.5, 0.55, 2.7, 1.05, "leaving group X\nCl · Br · I · OTf", fc="white", ec=C_LIG)
box(3.65, 0.55, 2.7, 1.05, "boron reagent\nB(OH)$_2$ · Bpin · BF$_3$K", fc="white", ec=C_BASE)
arrow((1.85, 1.6), (1.85, 2.58), color=C_LIG, lw=1.1)
arrow((5.0, 1.6), (5.0, 2.58), color=C_BASE, lw=1.1)
axA.text(6.85, 1.05, "a fingerprint mixes both\nfeatures with the shared\nquinoline and indazole cores",
         fontsize=6.3, color=MUTED, va="center", ha="left", style="italic")

# ---------------------------------------------------------------- (b) data
y = np.arange(len(rows))[::-1]
h = 0.36
axB.barh(y + h / 2, [r[2] for r in rows], h, color=C_LIG, edgecolor="white", lw=0.6, label="ligand effect")
axB.barh(y - h / 2, [r[3] for r in rows], h, color=C_BASE, edgecolor="white", lw=0.6, label="base effect")
axB.axvline(0, color=MUTED, lw=0.6)
axB.set_yticks(y)
axB.set_yticklabels([f"{r[0]}\n(Tanimoto {r[1]:.2f})" for r in rows], fontsize=6.0)
axB.set_xlim(-0.95, 1.1)
axB.set_xlabel("correlation with the target's effect", fontsize=6.6)
for s in ("top", "right"):
    axB.spines[s].set_visible(False)
axB.grid(axis="x", color="#e6e6e3", lw=0.5)
axB.set_axisbelow(True)
for yi, r in zip(y, rows):
    for v, dy in ((r[2], h / 2), (r[3], -h / 2)):
        axB.text(v + (0.03 if v >= 0 else -0.03), yi + dy, f"{v:+.2f}", va="center",
                 ha="left" if v >= 0 else "right", fontsize=5.8, color=INK)
axB.legend(loc="lower center", bbox_to_anchor=(0.45, 0.99), ncol=2, frameon=False, fontsize=6.2, handlelength=1.2)
fig.text(0.535, 0.95, "(b)", fontsize=8, fontweight="bold", color=INK, va="top")
axB.set_title("target: 6-chloroquinoline + indazole-B(OH)$_2$", fontsize=6.4, color=MUTED, pad=14)
fig.savefig(ROOT / "paper/fig_mechanism.png", dpi=250, bbox_inches="tight")
fig.savefig(ROOT / "paper/fig_mechanism.pdf", bbox_inches="tight")
print("wrote paper/fig_mechanism.{png,pdf}")
