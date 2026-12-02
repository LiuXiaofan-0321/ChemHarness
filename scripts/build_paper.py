"""Build the paper from paper/draft.md.

Outputs
  paper/draft.pdf   readable PDF (pure Python: markdown -> HTML -> xhtml2pdf, DejaVu Serif), figures embedded
  paper/main.tex    LaTeX source (article class; swap the preamble for the ICML 2027 style file when it is
                    available, e.g. on Overleaf), figures referenced from paper/figs/
No TeX installation is needed for the PDF. Usage: .venv/bin/python scripts/build_paper.py
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import markdown
from xhtml2pdf import pisa

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
FIGS = PAPER / "figs"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

# figure -> (inserted after the line that starts with this heading, caption)
FIGURES = [
    ("fig_gen_axis.png", ROOT / "runs/results/gen/fig_gen_axis.png", "### 3.1",
     "Figure 1. Accuracy of distinct LLMs on a fixed 32% subset of RxnOptBench (left; GPT models omitted from the "
     "date axis because their release dates are unverified), share of choices that are option 1 (middle), and "
     "accuracy on all-varying questions versus design-centre recovery (right)."),
    ("fig_architecture.png", PAPER / "fig_architecture.png", "### 4.2",
     "Figure 2. ChemHarness. The language model supplies identity, routing and fallback; values enter only as "
     "measurements, which are the only content the memory admits."),
    ("fig_dsd_three_backbones.png", ROOT / "runs/results/fig_dsd_three_backbones.png", "### 5.1",
     "Figure 3. RxnOptBench precedent subsets: design-structured decoding (DSD) versus the benchmark's "
     "precedents-in-prompt setting on three backbones."),
]


def load_md() -> str:
    md = (PAPER / "draft.md").read_text()
    lines = md.split("\n")
    out = []
    pending = {h: (name, cap) for name, _, h, cap in FIGURES}
    i = 0
    while i < len(lines):
        out.append(lines[i])
        for h, (name, cap) in list(pending.items()):
            if lines[i].startswith(h):
                out.append("")
                out.append(f"@@FIG {name}|{cap}@@")
                out.append("")
                pending.pop(h)
        i += 1
    # python-markdown needs a blank line before a list and 4-space indentation for nested items
    fixed = []
    for ln in out:
        is_item = bool(re.match(r"^\s*(- |\d+\. )", ln))
        if is_item and fixed and fixed[-1].strip() and not re.match(r"^\s*(- |\d+\. )", fixed[-1]):
            fixed.append("")
        m = re.match(r"^( {2,3})(- |\d+\. )", ln)
        if m:
            ln = "    " + ln[len(m.group(1)):]
        fixed.append(ln)
    return "\n".join(fixed)


# ----------------------------------------------------------------------------- PDF via HTML
CSS = f"""
@font-face {{ font-family: Serif; src: url('{FONT}'); }}
@font-face {{ font-family: Serif; src: url('{FONT_B}'); font-weight: bold; }}
@font-face {{ font-family: Mono; src: url('{MONO}'); }}
@page {{ size: letter; margin: 2cm 2.1cm; }}
body {{ font-family: Serif; font-size: 9.6pt; line-height: 1.35; }}
h1 {{ font-size: 15pt; text-align: center; margin-bottom: 4pt; }}
h2 {{ font-size: 12pt; margin-top: 12pt; margin-bottom: 4pt; }}
h3 {{ font-size: 10.5pt; margin-top: 9pt; margin-bottom: 3pt; }}
p {{ margin: 3pt 0; text-align: justify; }}
code {{ font-family: Mono; font-size: 8pt; }}
table {{ border-collapse: collapse; margin: 5pt 0; width: 100%; }}
th, td {{ border: 0.5pt solid #888; padding: 2pt 3pt; font-size: 8pt; vertical-align: top; }}
th {{ background-color: #eeeeee; }}
li {{ margin: 1pt 0; }}
.fig {{ text-align: center; margin: 6pt 0; }}
.cap {{ font-size: 8.3pt; color: #333333; text-align: left; }}
"""


def build_pdf(md: str) -> Path:
    FIGS.mkdir(exist_ok=True)
    srcs = {name: src for name, src, _, _ in FIGURES}

    def fig_html(m):
        name, cap = m.group(1), m.group(2)
        src = srcs[name]
        return (f'<div class="fig"><img src="{src}" width="480"/></div>'
                f'<p class="cap">{cap}</p>')

    body = markdown.markdown(md, extensions=["tables", "sane_lists"])
    body = re.sub(r"<p>@@FIG (.+?)\|(.+?)@@</p>", fig_html, body)
    html = f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
    out = PAPER / "draft.pdf"
    with open(out, "wb") as fh:
        res = pisa.CreatePDF(html, dest=fh, encoding="utf-8")
    if res.err:
        raise RuntimeError(f"xhtml2pdf reported {res.err} errors")
    return out


# ----------------------------------------------------------------------------- LaTeX
UNI = {
    "−": "$-$", "×": "$\\times$", "≥": "$\\geq$", "≤": "$\\leq$", "→": "$\\rightarrow$", "←": "$\\leftarrow$",
    "Δ": "$\\Delta$", "κ": "$\\kappa$", "ρ": "$\\rho$", "τ": "$\\tau$", "γ": "$\\gamma$", "±": "$\\pm$",
    "≈": "$\\approx$", "·": "$\\cdot$", "°": "$^\\circ$", "…": "\\ldots{}", "—": "---", "–": "--",
    "’": "'", "‘": "`", "“": "``", "”": "''", "¹³": "$^{13}$", "¹": "$^{1}$", "²": "$^{2}$", "³": "$^{3}$",
    "∑": "$\\sum$", "√": "$\\surd$", "ε": "$\\varepsilon$", "β": "$\\beta$", "μ": "$\\mu$", "≠": "$\\neq$",
    "∪": "$\\cup$", "⊆": "$\\subseteq$", "∈": "$\\in$", "ξ": "$\\xi$", "ι": "$\\iota$",
}


def tex_escape(s: str) -> str:
    out = []
    for ch in s:
        if ch in "&%$#_{}":
            out.append("\\" + ch)
        elif ch == "~":
            out.append("\\textasciitilde{}")
        elif ch == "^":
            out.append("\\textasciicircum{}")
        elif ch == "\\":
            out.append("\\textbackslash{}")
        else:
            out.append(ch)
    s = "".join(out)
    for k in sorted(UNI, key=len, reverse=True):
        s = s.replace(k, UNI[k])
    return s


def inline(s: str) -> str:
    parts = re.split(r"(`[^`]+`)", s)
    res = []
    for p in parts:
        if p.startswith("`") and p.endswith("`"):
            res.append("\\texttt{" + tex_escape(p[1:-1]) + "}")
            continue
        p = tex_escape(p)
        p = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", p)
        p = re.sub(r"(?<![\\\w])\*(?!\s)(.+?)(?<!\s)\*", r"\\emph{\1}", p)
        res.append(p)
    return "".join(res)


def build_tex(md: str) -> Path:
    lines = md.split("\n")
    out = [r"""\documentclass[10pt,twocolumn]{article}
% For submission: replace the next block by \usepackage{icml2027} and the ICML title/author macros.
\usepackage[margin=0.75in]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern,microtype,booktabs,graphicx,amsmath,amssymb,enumitem,hyperref}
\setlist{nosep,leftmargin=*}
\begin{document}"""]
    i, in_list = 0, None

    def close_list():
        nonlocal in_list
        if in_list:
            out.append("\\end{%s}" % in_list)
            in_list = None

    while i < len(lines):
        ln = lines[i]
        if ln.startswith("@@FIG "):
            close_list()
            name, cap = ln[6:-2].split("|", 1)
            out.append("\\begin{figure*}[t]\\centering\\includegraphics[width=0.9\\textwidth]{figs/%s}"
                       "\\caption{%s}\\end{figure*}" % (name, inline(cap.split(". ", 1)[1] if ". " in cap else cap)))
        elif ln.startswith("# "):
            out.append("\\title{%s}\\author{Anonymous}\\date{}\\maketitle" % inline(ln[2:]))
        elif ln.startswith("## "):
            close_list()
            t = re.sub(r"^\d+(\.\d+)*\.?\s*", "", ln[3:])
            out.append("\\section*{%s}" % inline(t) if ln[3:].startswith(("Abstract", "Appendix")) else "\\section{%s}" % inline(t))
        elif ln.startswith("### "):
            close_list()
            out.append("\\subsection{%s}" % inline(re.sub(r"^\d+(\.\d+)*\.?\s*", "", ln[4:])))
        elif ln.startswith("|"):
            close_list()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            ncol = max(len(r) for r in rows)
            spec = "p{0.22\\textwidth}" + "l" * (ncol - 1) if ncol > 3 else "l" * ncol
            out.append("\\begin{table*}[t]\\centering\\small\\begin{tabular}{%s}\\toprule" % spec)
            for k, r in enumerate(rows):
                r = r + [""] * (ncol - len(r))
                out.append(" & ".join(inline(c) for c in r) + " \\\\" + (" \\midrule" if k == 0 else ""))
            out.append("\\bottomrule\\end{tabular}\\end{table*}")
            continue
        elif re.match(r"^\s*- ", ln):
            if in_list != "itemize":
                close_list()
                out.append("\\begin{itemize}")
                in_list = "itemize"
            out.append("\\item " + inline(re.sub(r"^\s*- ", "", ln)))
        elif re.match(r"^\s*\d+\. ", ln):
            if in_list != "enumerate":
                close_list()
                out.append("\\begin{enumerate}")
                in_list = "enumerate"
            out.append("\\item " + inline(re.sub(r"^\s*\d+\. ", "", ln)))
        elif ln.strip() == "":
            close_list()
            out.append("")
        else:
            close_list()
            out.append(inline(ln))
        i += 1
    close_list()
    out.append("\\end{document}")
    for name, src, _, _ in FIGURES:
        shutil.copy(src, FIGS / name)
    path = PAPER / "main.tex"
    path.write_text("\n".join(out) + "\n")
    return path


if __name__ == "__main__":
    md = load_md()
    print("pdf:", build_pdf(md))
    print("tex:", build_tex(md))
