# Paper figures

Every figure of `paper/icml/main.tex` is drawn by one script here. All numbers are read from `runs/results/` or
computed from public data; nothing is typed in by hand except reagent display names.

```
.venv/bin/python -I scripts/figures/make_all.py        # all five
.venv/bin/python -I scripts/figures/fig3_overview.py   # one
```

Each script writes `fig_*.pdf` (vector, TrueType text: editable in Illustrator / Inkscape / Affinity), `fig_*.svg`
(text kept as text; needs Source Sans 3 installed to look identical) and a 300-dpi `fig_*.png` preview, into both
`paper/figs/` and `paper/icml/figs/`. Figures are designed at their print size (6.75 in wide = `\textwidth`).

| Figure | Script | Inputs |
|---|---|---|
| 1 `fig_mechanism` | `fig1_mechanism.py` | `data/raw/hte_suzuki/experiment_index.csv` (Perera et al. 2018) |
| 2 `fig_diagnosis` | `fig2_diagnosis.py` | `runs/results/similarity/a1a2.json`, `a3/a3.json`, `plugin/results.json`, `test_L3/results.json` |
| 3 `fig_arc_overview` | `fig3_overview.py` | the Suzuki table, an ARC-GP fit run on the spot (`chemharness/arcgp.py`, v3 preset, about 1 s), `arcgp/heterogeneity.json`, `plugin/results.json` |
| 4 `fig_main_results` | `fig4_main_results.py` | `runs/results/plugin/results.json`, `api_results.json` |
| 5 `fig_analysis` | `fig5_analysis.py` | `runs/results/plugin/gate_phase.json`, `test_L3/results.json`, the Suzuki table, `arcgp/heterogeneity.json` |

`gate_phase.py` writes `runs/results/plugin/gate_phase.json` (aggregates only) from the per-question files in
`runs/plugin/`, which are git-ignored; rerun it only where those files exist.

Shared pieces
- `figlib.py`: typography, the colour system, boxes / arrows, icon and molecule embedding, rounded bars.
- `t1data.py`: the Suzuki screen (main effects, Tanimoto, nearest-case statistics, the ARC-GP fit of the example target).

Design system
- Type: Source Sans 3 (SIL OFL 1.1, `paper/figsrc/fonts/`); maths in STIX.
- Colour: blue = ligand / leaving group, orange = base / boron reagent, aqua = solvent, plum = ARC, lighter plum =
  ARC-C, greys = LLM baselines, hollow = no data. The hues were checked with the dataviz palette validator on a white
  surface (colour-vision-deficiency and normal-vision separation, all pairs).
- Chemistry: structures are drawn by RDKit (`MolDraw2DSVG`) and embedded as vector paths.
- Icons: Fluent Emoji Flat (MIT, `paper/figsrc/icons/`), fetched from the Iconify API.

Extra dependency: `svgelements` (pure Python; `pip install svgelements`), used to turn SVG paths into matplotlib paths.
