"""Build the paper from paper/draft.md.

Outputs
  paper/draft.pdf   readable PDF (pure Python: markdown -> HTML -> xhtml2pdf, DejaVu Serif), figures embedded
  paper/main.tex    LaTeX source (article class), figures referenced from paper/figs/
  paper/icml/       ICML 2027 submission source and PDF (official icml2027.sty / .bst; compile with tectonic)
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
    ("fig_gen_axis.png", ROOT / "runs/results/gen/fig_gen_axis.png", "### 4.1",
     "Figure 2. (a) Accuracy of distinct LLMs on a fixed subset of RxnOptBench by release date (GPT models omitted "
     "because their release dates are unverified); (b) share of choices that are option 1; (c) accuracy on "
     "the subset's 149 all-varying questions versus design-centre recovery on unique-centre questions, with the "
     "model-free design-centre rule (dashed); colours give the vendor, squares thinking mode."),
    ("fig_kernel_partial.png", ROOT / "runs/results/mech_role/fig_kernel_partial.png", "## 3. Does",
     "Figure 1. Transfer kernel. For each factor (role feature in parentheses), partial correlation of between-campaign "
     "profile agreement with sharing the role feature (circles), Tanimoto similarity (squares) and text similarity "
     "(triangles), each controlling for the other two; 95% campaign-bootstrap CIs. * pre-registered tables."),
    ("fig_architecture.png", PAPER / "fig_architecture.png", "### 5.2",
     "Figure 3. ChemHarness. The language model supplies identity, routing and fallback; values enter only as "
     "measurements, which are the only content the memory admits."),
    ("fig_dsd_three_backbones.png", ROOT / "runs/results/fig_dsd_three_backbones.png", "### 6.1",
     "Figure 4. RxnOptBench precedent subsets: design-structured decoding (DSD) versus the benchmark's "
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

    md = re.sub(r"^Table: (.+)$", r"*\1*", md, flags=re.M)
    md = re.sub(r"\[@([^\]]+)\]", lambda m: "[" + ", ".join(k.strip().lstrip("@") for k in m.group(1).split(";")) + "]", md)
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
UNI = {"§": "\\S{}", 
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


_YEARS: dict[str, int] = {}


def _year(key: str) -> int:
    if not _YEARS:
        bib = (PAPER / "refs.bib").read_text()
        for m in re.finditer(r"@\w+\{([^,\s]+),(.*?)\n\}", bib, re.S):
            y = re.search(r"\byear\s*=\s*\{?(\d{4})", m.group(2))
            _YEARS[m.group(1)] = int(y.group(1)) if y else 9999
    return _YEARS.get(key, 9999)


def inline(s: str) -> str:
    parts = re.split(r"(`[^`]+`|\[@[^\]]+\]|\$[^$\n]+\$)", s)
    res = []
    for p in parts:
        if len(p) > 2 and p.startswith("$") and p.endswith("$"):   # inline math passes through unchanged
            res.append(p)
            continue
        if p.startswith("[@") and p.endswith("]"):
            keys = [k.strip().lstrip("@") for k in p[1:-1].split(";")]
            keys = sorted(keys, key=_year)          # stable: same-year keys keep their order
            res.append("~\\citep{" + ",".join(keys) + "}")
            continue
        if p.startswith("`") and p.endswith("`"):
            res.append("\\texttt{" + tex_escape(p[1:-1]) + "}")
            continue
        p = tex_escape(p)
        p = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", p)
        p = re.sub(r"(?<![\\\w])\*(?!\s)(.+?)(?<!\s)\*", r"\\emph{\1}", p)
        res.append(p)
    return "".join(res)


def build_tex(md: str, write: bool = True):
    lines = md.split("\n")
    out = [r"""\documentclass[10pt,twocolumn]{article}
% For submission: replace the next block by \usepackage{icml2027} and the ICML title/author macros.
\usepackage[margin=0.75in]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern,microtype,booktabs,graphicx,amsmath,amssymb,enumitem,hyperref}
\setlist{nosep,leftmargin=*}
\begin{document}"""]
    i = 0
    stack: list[tuple[str, int]] = []          # (environment, indentation) of open lists

    def close_list(to_indent: int = -1):
        while stack and stack[-1][1] > to_indent:
            out.append("\\end{%s}" % stack.pop()[0])

    def list_item(env: str, indent: int, text: str):
        close_list(indent)
        if stack and stack[-1][1] == indent and stack[-1][0] != env:
            out.append("\\end{%s}" % stack.pop()[0])
        if not stack or stack[-1][1] < indent:
            out.append("\\begin{%s}" % env)
            stack.append((env, indent))
        out.append("\\item " + inline(text))

    in_app = False                                   # appendix tables stay in place, one column
    caption = None                                   # from a "Table: ..." line, placed above the table
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("## Appendix"):
            in_app = True
        if ln.startswith("Table: "):
            caption = ln[7:].strip()
            i += 1
            continue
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
            out.append("\\section*{%s}" % inline(t) if ln[3:].startswith(("Abstract", "Appendix", "AI Use Statement", "Impact Statement")) else "\\section{%s}" % inline(t))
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
            rows = [r + [""] * (ncol - len(r)) for r in rows]
            lens = [min(60, max(4, max(len(r[c]) for r in rows))) for c in range(ncol)]
            if ncol >= 7:                                # wide tables: room for unbreakable labels and headers
                lens = [int(lens[0] * 1.4)] + [l + 2 for l in lens[1:]]
            tot = sum(lens)
            narrow = in_app or (tot <= 72 and ncol <= 4)  # fits one ICML column
            env, unit = ("table", "\\columnwidth") if narrow else ("table*", "\\textwidth")
            widths = [max(0.08 if narrow else (0.06 if ncol >= 7 else 0.035), (0.99 - 0.052 * ncol if narrow else 0.99 - 0.025 * ncol) * l / tot) for l in lens]
            spec = "".join("p{%.3f%s}" % (w, unit) for w in widths)
            sep = "\\setlength{\\tabcolsep}{4pt}" if ncol >= 7 else ""
            out.append("\\begin{%s}[%s]\\centering\\footnotesize\\renewcommand{\\arraystretch}{1.1}%s"
                       "%s\\begin{tabular}{%s}\\toprule"
                       % (env, "H" if in_app else "t", sep, ("\\caption{%s}" % inline(caption)) if caption else "", spec))
            caption = None
            for k, r in enumerate(rows):
                cells = [("\\raggedright " + inline(c)) for c in r]
                out.append(" & ".join(cells) + " \\tabularnewline" + (" \\midrule" if k == 0 else ""))
            out.append("\\bottomrule\\end{tabular}\\end{%s}" % env)
            continue
        elif re.match(r"^\s*- ", ln):
            indent = len(ln) - len(ln.lstrip(" "))
            list_item("itemize", indent, re.sub(r"^\s*- ", "", ln))
        elif re.match(r"^\s*\d+\. ", ln):
            indent = len(ln) - len(ln.lstrip(" "))
            list_item("enumerate", indent, re.sub(r"^\s*\d+\. ", "", ln))
        elif ln.startswith("> "):
            close_list()
            out.append("\\begin{quote}" + inline(ln[2:]) + "\\end{quote}")
        elif ln.strip() == "":
            close_list()
            out.append("")
        else:
            close_list()
            out.append(inline(ln))
        i += 1
    close_list()
    out.append("\\end{document}")
    text = "\n".join(out) + "\n"
    if not write:
        return text
    for name, src, _, _ in FIGURES:
        shutil.copy(src, FIGS / name)
    path = PAPER / "main.tex"
    path.write_text(text)
    return path


# ----------------------------------------------------------------------------- ICML version
ICML_DIR = PAPER / "icml"
ICML_SRC = Path.home() / ".local" / "icml-template" / "icml2027_dl" / "extracted"   # official, 2026-10-30 version
ICML_PREAMBLE = r"""\documentclass{article}
\usepackage{microtype}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{float}
\usepackage{hyperref}
\newcommand{\theHalgorithm}{\arabic{algorithm}}
\usepackage{icml2027}
\usepackage{amsmath,amssymb,mathtools}
\usepackage{enumitem}
\setlist{nosep,leftmargin=*}
\usepackage[T1]{fontenc}  %% Type-1 Times (Nimbus) from icml2027.sty under XeTeX and pdfLaTeX alike, as ICML requires
\icmltitlerunning{%(running)s}
\begin{document}
\twocolumn[
  \icmltitle{%(title)s}
  \begin{icmlauthorlist}
    \icmlauthor{Anonymous Authors}{anon}
  \end{icmlauthorlist}
  \icmlaffiliation{anon}{Anonymous Institution}
  \icmlcorrespondingauthor{Anonymous Authors}{anon@example.com}
  \icmlkeywords{LLM agents, memory, chemistry, reaction conditions, self-improvement}
  \vskip 0.3in
]
\printAffiliationsAndNotice{}
"""


def build_icml(md: str) -> Path:
    ICML_DIR.mkdir(exist_ok=True)
    (ICML_DIR / "figs").mkdir(exist_ok=True)
    for f in ICML_SRC.glob("*.sty"):
        shutil.copy(f, ICML_DIR / f.name)
    for f in ICML_SRC.glob("*.bst"):
        shutil.copy(f, ICML_DIR / f.name)
    for name, src, _, _ in FIGURES:
        shutil.copy(src, ICML_DIR / "figs" / name)
    tex = build_tex(md, write=False)
    title = re.search(r"\\title\{(.+?)\}\\author", tex).group(1)
    body = tex.split("\\maketitle", 1)[1].rsplit("\\end{document}", 1)[0]
    # abstract: the section* Abstract up to the first numbered section, flattened into one block
    m = re.search(r"\\section\*\{Abstract\}(.*?)(?=\\section\{)", body, re.S)
    if m:
        abs_txt = m.group(1)
        abs_txt = re.sub(r"\\begin\{(itemize|enumerate)\}|\\end\{(itemize|enumerate)\}", "", abs_txt)
        abs_txt = abs_txt.replace("\\item ", "")
        abs_txt = re.sub(r"\n\s*\n+", "\n", abs_txt).strip()
        body = body.replace(m.group(0), "\\begin{abstract}\n" + abs_txt + "\n\\end{abstract}\n")
    # drop the draft-status line under the title
    body = re.sub(r"^(\\emph\{|\*)Draft v.*$", "", body, flags=re.M)
    running = "Mechanistic Roles or Similarity?"
    shutil.copy(PAPER / "refs.bib", ICML_DIR / "refs.bib")
    appendix = ""
    if "\\section*{Appendix}" in body:          # ICML: appendix goes after the references
        body, appendix = body.split("\\section*{Appendix}", 1)
        appendix = "\n\\clearpage\n\\appendix\n\\raggedbottom\n" + appendix
    out = (ICML_PREAMBLE % {"title": title, "running": running} + body
           + "\n\\bibliography{refs}\n\\bibliographystyle{icml2027}\n" + appendix + "\n\\end{document}\n")
    path = ICML_DIR / "main.tex"
    path.write_text(out)
    return path


if __name__ == "__main__":
    md = load_md()
    print("pdf:", build_pdf(md))
    print("tex:", build_tex(md))
    print("icml:", build_icml(md))
