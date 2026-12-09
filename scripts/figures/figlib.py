"""Shared figure library for the paper figures (paper/figs/fig_*.{pdf,svg,png}).

One visual system for every figure:
  * typography  Source Sans 3 (SIL OFL, bundled in paper/figsrc/fonts); maths in STIX (matches the Times body text)
  * colour      semantic slots, validated with the dataviz palette validator on a white surface
                (blue / orange / aqua / plum pass all-pairs CVD and normal-vision floors):
                  blue   ligand        <->  leaving group
                  orange base          <->  boron reagent
                  aqua   solvent
                  plum   ARC (ours); a lighter plum step = ARC-C (Evidence Card)
                  greys  LLM baselines (de-emphasis); "no data" is drawn hollow
                (plum #a02f7e vs the +Data grey #7c7e88: CVD dE 9.2; a lighter plum or a darker grey fails)
  * chemistry   molecules are drawn by RDKit (MolDraw2DSVG) and embedded as vector paths
  * icons       Fluent Emoji Flat (MIT), downloaded from the Iconify API into paper/figsrc/icons
  * output      vector PDF (TrueType text, editable), SVG (text kept as text) and a 300-dpi PNG preview

Canvas convention: one full-figure axes whose data units are inches, so every coordinate below is a print inch.
"""
from __future__ import annotations

import functools
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager as fm  # noqa: E402
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, PathPatch, Polygon  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402
from matplotlib.transforms import Affine2D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = ROOT / "paper" / "figsrc" / "fonts"
ICON_DIR = ROOT / "paper" / "figsrc" / "icons"
OUT_DIRS = [ROOT / "paper" / "figs", ROOT / "paper" / "icml" / "figs"]
FAMILY = "Source Sans 3"

# ------------------------------------------------------------------------------------------------ palette
INK, SUB, MUTED = "#1b1c20", "#55575f", "#8b8d96"
GRID, AXIS, PAPER = "#e7e7ec", "#b9bac2", "#ffffff"

LIG, LIG_M, LIG_T, LIG_D = "#2a78d6", "#9ec5f4", "#e6f0fc", "#1c5cab"          # ligand <-> leaving group
BASE, BASE_M, BASE_T, BASE_D = "#eb6834", "#f6b59c", "#fdebe2", "#c2481b"       # base <-> boron reagent
SOLV, SOLV_M, SOLV_T, SOLV_D = "#1baf7a", "#92dcc0", "#e1f6ee", "#0f7a54"       # solvent
ARC, ARC_M, ARC_L, ARC_T = "#a02f7e", "#d993c2", "#eccadf", "#f9eef5"   # ours (dark, card step, light, tint)
ARC_D = "#75205c"
G1, G2, G3, G_T = "#d5d6dc", "#a9abb4", "#7c7e88", "#f3f3f6"  # greys for chrome (light -> dark) and tint; G3 = +Data marks
GD = "#b3b5bf"                                               # lightest grey allowed for a data mark (2:1 on white)
BAD, BAD_T = "#d03b3b", "#fbe9e8"                             # failure (status colour: always with icon + label)
GOOD = "#0c8f3f"
GOLD, GOLD_T = "#d99a00", "#fdf3d6"                           # trainable / gate accent

# sequential ramp for yields (one hue, light -> dark) and diverging grey <-> plum (LLM-led <-> engine-led)
SEQ_PLUM = ["#ffffff", "#f6e4ef", "#e9bedb", "#d68fc0", "#b9559b", "#8f2a72", "#5f1a4b"]
SEQ_INK = ["#ffffff", "#eceef3", "#cfd3de", "#a4abbd", "#75809a", "#4c5873", "#2b3449"]


def cmap(colors, name="c"):
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list(name, colors)


# ------------------------------------------------------------------------------------------------ setup
def setup():
    for f in sorted(FONT_DIR.glob("*.ttf")):
        fm.fontManager.addfont(str(f))
    plt.rcParams.update({
        "font.family": FAMILY, "font.size": 7.0, "text.color": INK,
        "mathtext.fontset": "stix", "mathtext.default": "it",
        "axes.edgecolor": AXIS, "axes.labelcolor": SUB, "axes.linewidth": 0.6, "axes.labelsize": 7.0,
        "axes.spines.top": False, "axes.spines.right": False, "axes.facecolor": "none",
        "xtick.color": AXIS, "ytick.color": AXIS, "xtick.labelcolor": SUB, "ytick.labelcolor": SUB,
        "xtick.labelsize": 6.5, "ytick.labelsize": 6.5, "xtick.major.size": 2.2, "ytick.major.size": 2.2,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.pad": 2.0, "ytick.major.pad": 2.0,
        "grid.color": GRID, "grid.linewidth": 0.5, "legend.frameon": False, "legend.fontsize": 6.5,
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none", "figure.dpi": 150, "savefig.dpi": 300,
        "figure.facecolor": PAPER, "savefig.facecolor": PAPER, "hatch.linewidth": 0.5, "lines.solid_capstyle": "round",
    })


def canvas(w: float, h: float):
    """Figure of w x h inches with a full-bleed axes in inch units."""
    setup()
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    ax.set_aspect("equal")
    fig._wh = (w, h)
    return fig, ax


def inset(fig, x, y, w, h, **kw):
    """Data axes placed in inches on a canvas() figure."""
    W, H = fig._wh
    return fig.add_axes([x / W, y / H, w / W, h / H], **kw)


def save(fig, stem: str, png_dpi: int = 300):
    for d in OUT_DIRS:
        d.mkdir(parents=True, exist_ok=True)
        fig.savefig(d / f"{stem}.pdf")
        fig.savefig(d / f"{stem}.svg")
        fig.savefig(d / f"{stem}.png", dpi=png_dpi)
    plt.close(fig)
    print(f"wrote {stem}.{{pdf,svg,png}}")


# ------------------------------------------------------------------------------------------------ text
def fprop(weight="regular", style="normal"):
    return fm.FontProperties(family=FAMILY, weight=weight, style=style)


def text_w(s: str, size: float, weight="regular", style="normal") -> float:
    """Rendered width of a text run in inches (mathtext aware)."""
    if not s:
        return 0.0
    fp = fprop(weight, style)
    fp.set_size(size)
    ismath = s.count("$") >= 2 and s.count("$") % 2 == 0
    r = _renderer()
    # sentinels make leading / trailing spaces count (a bare bounding box would drop them)
    full = r.get_text_width_height_descent("|" + s + "|", fp, ismath)[0]
    bars = r.get_text_width_height_descent("||", fp, False)[0]
    return float(full - bars) / _MEASURE_DPI


_MEASURE_DPI = 3600.0                      # text metrics come back in whole pixels: measure at a high resolution


@functools.lru_cache(maxsize=1)
def _renderer():
    from matplotlib.backends.backend_agg import RendererAgg
    return RendererAgg(8, 8, _MEASURE_DPI)



def T(ax, x, y, s, size=7.0, color=INK, weight="regular", ha="left", va="center", style="normal", z=10,
      rot=0, ls=1.12, **kw):
    return ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, fontstyle=style,
                   zorder=z, rotation=rot, linespacing=ls, **kw)


def rich(ax, x, y, parts, size=7.0, ha="left", va="center", z=10):
    """One line made of runs [(text, {color, weight, style})...] laid out left to right."""
    widths = [text_w(s, size, k.get("weight", "regular"), k.get("style", "normal")) for s, k in parts]
    tot = sum(widths)
    x0 = x if ha == "left" else (x - tot / 2 if ha == "center" else x - tot)
    for (s, k), w in zip(parts, widths):
        T(ax, x0, y, s, size, k.get("color", INK), k.get("weight", "regular"), "left", va, k.get("style", "normal"), z)
        x0 += w
    return tot


# ------------------------------------------------------------------------------------------------ shapes
def rbox(ax, x, y, w, h, fc=PAPER, ec=AXIS, lw=0.6, r=0.06, ls="-", z=2, alpha=None, shadow=False, **kw):
    if shadow:
        ax.add_patch(FancyBboxPatch((x + 0.012, y - 0.016), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                    fc="#1b1c20", ec="none", alpha=0.10, zorder=z - 0.1))
    p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, linestyle=ls,
                       zorder=z, alpha=alpha, **kw)
    ax.add_patch(p)
    return p


def pill(ax, x, y, s, size=6.5, fc=G_T, ec="none", color=INK, weight="semibold", ha="center", padx=0.055, h=None,
         lw=0.5, z=6, style="normal"):
    """Text chip; (x, y) is its centre (ha='center') or its left / right edge. Returns (x_left, width)."""
    w = text_w(s, size, weight, style) + 2 * padx
    h = h if h is not None else size / 72 * 1.75
    x0 = x - w / 2 if ha == "center" else (x if ha == "left" else x - w)
    rbox(ax, x0, y - h / 2, w, h, fc=fc, ec=ec, lw=lw, r=h / 2, z=z)
    T(ax, x0 + w / 2, y - 0.004, s, size, color, weight, "center", "center", style, z + 1)
    return x0, w


def badge(ax, x, y, s, r=0.075, fc=INK, color="white", size=6.5, z=8, weight="bold"):
    ax.add_patch(Circle((x, y), r, fc=fc, ec="none", zorder=z))
    T(ax, x, y - 0.004, str(s), size, color, weight, "center", "center", z=z + 1)


def arrow(ax, p0, p1, color=SUB, lw=0.9, head=5.0, rad=0.0, ls="-", z=5, style="-|>", shrink=(0, 0), **kw):
    a = FancyArrowPatch(p0, p1, arrowstyle=style, mutation_scale=head, color=color, lw=lw, linestyle=ls,
                        connectionstyle=f"arc3,rad={rad}", shrinkA=shrink[0], shrinkB=shrink[1], zorder=z,
                        joinstyle="miter", capstyle="butt", **kw)
    ax.add_patch(a)
    return a


def elbow(ax, pts, color=SUB, lw=0.9, head=5.0, r=0.05, z=5, ls="-", arrow_end=True):
    """Orthogonal connector through pts with rounded corners and an arrow head at the end."""
    pts = [np.asarray(p, float) for p in pts]
    verts, codes = [pts[0]], [MPath.MOVETO]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        d1, d2 = (b - a), (c - b)
        l1, l2 = np.linalg.norm(d1), np.linalg.norm(d2)
        rr = min(r, l1 / 2, l2 / 2)
        p1, p2 = b - d1 / l1 * rr, b + d2 / l2 * rr
        verts += [p1, b, p2]
        codes += [MPath.LINETO, MPath.CURVE3, MPath.CURVE3]
    end = pts[-1]
    d = end - pts[-2]
    d = d / np.linalg.norm(d)
    hl = head / 72 * 0.9 if arrow_end else 0.0
    verts.append(end - d * hl * 0.8)
    codes.append(MPath.LINETO)
    ax.add_patch(PathPatch(MPath(verts, codes), fc="none", ec=color, lw=lw, linestyle=ls, zorder=z,
                           capstyle="butt", joinstyle="round"))
    if arrow_end:
        n = np.array([-d[1], d[0]])
        hw = hl * 0.42
        ax.add_patch(Polygon([end, end - d * hl + n * hw, end - d * hl - n * hw], closed=True, fc=color, ec="none",
                             zorder=z))


def chevron(ax, x0, x1, y, h=0.16, color=G2, z=4, alpha=1.0):
    """Chunky block arrow from x0 to x1 (horizontal), as used between stages."""
    hh, sh = h / 2, h * 0.24
    hd = min(h * 0.62, (x1 - x0) * 0.6)
    ax.add_patch(Polygon([(x0, y - sh), (x1 - hd, y - sh), (x1 - hd, y - hh), (x1, y), (x1 - hd, y + hh),
                          (x1 - hd, y + sh), (x0, y + sh)], closed=True, fc=color, ec="none", zorder=z, alpha=alpha,
                         joinstyle="round"))


def vchevron(ax, x, y0, y1, w=0.16, color=G2, z=4):
    """Vertical block arrow from y0 to y1."""
    s = 1 if y1 > y0 else -1
    hw, sw = w / 2, w * 0.24
    hd = min(w * 0.62, abs(y1 - y0) * 0.6)
    ax.add_patch(Polygon([(x - sw, y0), (x - sw, y1 - s * hd), (x - hw, y1 - s * hd), (x, y1), (x + hw, y1 - s * hd),
                          (x + sw, y1 - s * hd), (x + sw, y0)], closed=True, fc=color, ec="none", zorder=z))


def arc_arrow(ax, c, r, th0, th1, color=SUB, lw=1.2, head=0.085, z=5, ls="-"):
    """Circular arc from angle th0 to th1 (degrees; direction = sign of th1 - th0) with an arrow head at th1."""
    cw = th1 < th0
    hl = head
    dth = np.degrees(hl * 0.85 / r) * (-1 if cw else 1)
    ths = np.radians(np.linspace(th0, th1 - dth, 80))
    xy = np.c_[c[0] + r * np.cos(ths), c[1] + r * np.sin(ths)]
    ax.add_patch(PathPatch(MPath(xy), fc="none", ec=color, lw=lw, zorder=z, capstyle="butt", linestyle=ls))
    te = np.radians(th1)
    tip = np.array([c[0] + r * np.cos(te), c[1] + r * np.sin(te)])
    tb = np.radians(th1 - dth)
    base = np.array([c[0] + r * np.cos(tb), c[1] + r * np.sin(tb)])
    d = tip - base
    d = d / np.linalg.norm(d)
    n = np.array([-d[1], d[0]])
    ax.add_patch(Polygon([tip, base + n * hl * 0.46, base - n * hl * 0.46], closed=True, fc=color, ec="none", zorder=z))
    return tip


# ------------------------------------------------------------------------------------------------ svg -> paths
def _svg_to_patches(svg_source):
    """Parse an SVG (file path or text) into [(MPath, fill_rgba|None, stroke_rgba|None, stroke_w, cls)]."""
    import io

    from svgelements import SVG, Arc, Close, CubicBezier, Line, Move, QuadraticBezier, Shape
    from svgelements import Path as SPath

    is_text = isinstance(svg_source, str) and svg_source.lstrip().startswith("<")
    text = svg_source if is_text else Path(svg_source).read_text()
    vbm = re.search(r'viewBox=["\']\s*([-\d.]+)[ ,]+([-\d.]+)[ ,]+([-\d.]+)[ ,]+([-\d.]+)', text)
    if vbm:                                                # Iconify ships width="1em": give the parser real units
        text = re.sub(r'(width|height)=(["\'])1em\2',
                      lambda m: f'{m.group(1)}="{vbm.group(3) if m.group(1) == "width" else vbm.group(4)}"', text)
    src = io.StringIO(text)
    svg = SVG.parse(src, reify=True)
    out = []

    def rgba(col):
        if col is None or col.value is None:
            return None
        return (col.red / 255, col.green / 255, col.blue / 255, col.opacity)

    for el in svg.elements():
        if not isinstance(el, Shape):
            continue
        p = SPath(el)
        p.reify()
        verts, codes = [], []
        for seg in p:
            if isinstance(seg, Move):
                verts.append((seg.end.x, seg.end.y)); codes.append(MPath.MOVETO)
            elif isinstance(seg, Close):
                verts.append((0, 0)); codes.append(MPath.CLOSEPOLY)
            elif isinstance(seg, Line):
                verts.append((seg.end.x, seg.end.y)); codes.append(MPath.LINETO)
            elif isinstance(seg, QuadraticBezier):
                verts += [(seg.control.x, seg.control.y), (seg.end.x, seg.end.y)]; codes += [MPath.CURVE3] * 2
            elif isinstance(seg, CubicBezier):
                verts += [(seg.control1.x, seg.control1.y), (seg.control2.x, seg.control2.y), (seg.end.x, seg.end.y)]
                codes += [MPath.CURVE4] * 3
            elif isinstance(seg, Arc):
                for cb in seg.as_cubic_curves():
                    verts += [(cb.control1.x, cb.control1.y), (cb.control2.x, cb.control2.y), (cb.end.x, cb.end.y)]
                    codes += [MPath.CURVE4] * 3
        if len(verts) < 2:
            continue
        sw = float(el.stroke_width) if el.stroke_width is not None else 0.0
        out.append((MPath(np.array(verts, float), codes), rgba(el.fill), rgba(el.stroke), sw,
                    str(el.values.get("class", "") or "")))
    vb = svg.viewbox
    box = (vb.x, vb.y, vb.width, vb.height) if vb is not None else (0, 0, float(svg.width), float(svg.height))
    return out, box


@functools.lru_cache(maxsize=None)
def _icon(name: str):
    return _svg_to_patches(ICON_DIR / f"{name}.svg")


def icon(ax, name: str, cx: float, cy: float, size: float = 0.2, z: float = 8, alpha: float = 1.0, mono: str | None = None):
    """Draw a Fluent Emoji Flat icon centred at (cx, cy), `size` inches wide. mono: draw every shape in one colour."""
    patches, (vx, vy, vw, vh) = _icon(name)
    s = size / vw
    tr = Affine2D().translate(-(vx + vw / 2), -(vy + vh / 2)).scale(s, -s).translate(cx, cy) + ax.transData
    for path, fill, stroke, sw, _ in patches:
        if fill is None and stroke is None:
            continue
        fc = (mono if mono else fill) if fill is not None else "none"
        ax.add_patch(PathPatch(path, fc=fc, ec="none" if stroke is None else (mono or stroke),
                               lw=sw * s * 72 if stroke is not None else 0, transform=tr, zorder=z, alpha=alpha))


# ------------------------------------------------------------------------------------------------ chemistry
def _mol_svg(mol, scale_px: float = 30.0, base_font: float = 1.0, pad: float = 0.03):
    from rdkit.Chem.Draw import rdMolDraw2D
    d = rdMolDraw2D.MolDraw2DSVG(-1, -1)
    o = d.drawOptions()
    o.useBWAtomPalette()
    o.scalingFactor = scale_px
    o.baseFontSize = base_font
    o.fixedFontSize = -1
    o.padding = pad
    o.bondLineWidth = 2.0
    o.multipleBondOffset = 0.17
    o.additionalAtomLabelPadding = 0.07
    o.clearBackground = False
    o.fontFile = str(FONT_DIR / "SourceSans3-Semibold.ttf")
    o.includeRadicals = False
    d.DrawMolecule(mol)
    d.FinishDrawing()
    pts = [d.GetDrawCoords(i) for i in range(mol.GetNumAtoms())]
    return d.GetDrawingText(), np.array([(p.x, p.y) for p in pts])


def prep_mol(smiles: str, labels: dict | None = None, rotate: float = 0.0, flip: bool = False, template=None,
             straighten: bool = True):
    """RDKit mol with 2D coordinates. labels: {atom_idx: text} shown on dummy atoms (e.g. 'OTf', 'B(OH)<sub>2</sub>').
    straighten: snap the depiction to the conventional 30-degree bond directions; rotate (degrees) / flip follow."""
    from rdkit import Chem
    from rdkit.Chem import AllChem, rdDepictor
    m = Chem.MolFromSmiles(smiles)
    rdDepictor.SetPreferCoordGen(False)
    if template is not None:
        AllChem.GenerateDepictionMatching2DStructure(m, template)
    else:
        rdDepictor.Compute2DCoords(m)
        if straighten:
            rdDepictor.StraightenDepiction(m)
    conf = m.GetConformer()
    if rotate or flip:
        th = np.radians(rotate)
        R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
        for i in range(m.GetNumAtoms()):
            p = conf.GetAtomPosition(i)
            v = np.array([p.x * (-1 if flip else 1), p.y])
            v = R @ v
            conf.SetAtomPosition(i, (float(v[0]), float(v[1]), 0.0))
    for i, lab in (labels or {}).items():
        m.GetAtomWithIdx(i).SetProp("_displayLabel", lab)
        m.GetAtomWithIdx(i).SetProp("_displayLabelW", lab)
    return m


def draw_mol(ax, mol, cx: float, cy: float, bond: float = 0.115, lw: float = 0.6, color: str = INK, z: float = 6,
             atom_colors: dict | None = None, halos: dict | None = None, anchor: str = "center", halo_pad: float = 0.022,
             base_font: float = 1.0):
    """Draw an RDKit molecule as vector paths. bond = bond length in inches.
    atom_colors {idx: colour} recolours that atom's label; halos {idx: colour} puts a soft rounded highlight behind the
    atom's label (or a disc if the atom has no label). anchor: 'center' or an atom index to pin at (cx, cy).
    Returns {'xy': atom coords (inches), 'bbox': (x0, y0, x1, y1)}."""
    scale_px = 30.0
    svg, apx = _mol_svg(mol, scale_px, base_font)
    patches, _ = _svg_to_patches(svg)
    k = bond / (1.5 * scale_px)                       # inches per px
    allv = np.vstack([p.vertices[p.codes != MPath.CLOSEPOLY] for p, *_ in patches])
    lo, hi = allv.min(0), allv.max(0)
    origin = (lo + hi) / 2 if anchor == "center" else apx[int(anchor)]

    def tx(v):
        v = np.atleast_2d(v)
        return np.c_[cx + (v[:, 0] - origin[0]) * k, cy - (v[:, 1] - origin[1]) * k]

    tr = Affine2D().translate(-origin[0], -origin[1]).scale(k, -k).translate(cx, cy) + ax.transData
    atom_colors, halos = atom_colors or {}, halos or {}
    label_boxes: dict = {}
    for path, fill, stroke, sw, cls in patches:
        m = re.fullmatch(r"atom-(\d+)", cls.strip())
        col = color
        if m:                                            # atom label glyph
            idx = int(m.group(1))
            col = atom_colors.get(idx, color)
            v = tx(path.vertices[path.codes != MPath.CLOSEPOLY])
            b = label_boxes.get(idx)
            lo_, hi_ = v.min(0), v.max(0)
            label_boxes[idx] = (lo_, hi_) if b is None else (np.minimum(b[0], lo_), np.maximum(b[1], hi_))
        if fill is not None and stroke is None:
            ax.add_patch(PathPatch(path, fc=col, ec="none", transform=tr, zorder=z + 0.2))
        elif fill is not None:                           # filled wedge with outline
            ax.add_patch(PathPatch(path, fc=col, ec=col, lw=lw * 0.5, transform=tr, zorder=z + 0.1))
        else:
            ax.add_patch(PathPatch(path, fc="none", ec=col, lw=lw, transform=tr, zorder=z, capstyle="round",
                                   joinstyle="round"))
    xy = tx(apx)
    for idx, hc in halos.items():
        if idx in label_boxes:
            (x0, y0), (x1, y1) = label_boxes[idx]
            h = (y1 - y0) + 2 * halo_pad
            rbox(ax, x0 - halo_pad, y0 - halo_pad, (x1 - x0) + 2 * halo_pad, h, fc=hc, ec="none", r=min(h / 2, 0.05),
                 z=z - 1)
        else:
            ax.add_patch(Circle(tuple(xy[idx]), bond * 0.42, fc=hc, ec="none", zorder=z - 1))
    b0, b1 = tx(lo)[0], tx(hi)[0]
    return {"xy": xy, "bbox": (min(b0[0], b1[0]), min(b0[1], b1[1]), max(b0[0], b1[0]), max(b0[1], b1[1])),
            "labels": label_boxes}


def mol_size(mol, bond: float = 0.115, base_font: float = 1.0):
    """(width, height) in inches of a molecule drawing at the given bond length."""
    svg, _ = _mol_svg(mol, 30.0, base_font)
    patches, _ = _svg_to_patches(svg)
    allv = np.vstack([p.vertices[p.codes != MPath.CLOSEPOLY] for p, *_ in patches])
    k = bond / 45.0
    return tuple((allv.max(0) - allv.min(0)) * k)


# ------------------------------------------------------------------------------------------------ data axes
def style_axis(ax, grid: str | None = "y", zero: bool = False):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)
        ax.spines[s].set_linewidth(0.6)
    ax.tick_params(axis="both", colors=AXIS, labelcolor=SUB, length=2.2, width=0.6)
    if grid:
        ax.grid(axis=grid, color=GRID, lw=0.5, zorder=0)
        ax.set_axisbelow(True)
    if zero:
        ax.axhline(0, color=AXIS, lw=0.6, zorder=1)


def _ax_inch(ax):
    bb = ax.get_position()
    W, H = ax.figure.get_size_inches()
    return bb.width * W, bb.height * H


def rbar(ax, x, v, width, color, base: float = 0.0, r: float = 0.022, z: float = 3, horizontal: bool = False,
         hatch=None, ec="none", lw=0.0, alpha=None):
    """Bar with a rounded data end and a square baseline. Call after the axis limits are final. r in inches."""
    wi, hi = _ax_inch(ax)
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    ux, uy = abs(x1 - x0) / wi, abs(y1 - y0) / hi           # data units per inch
    if horizontal:
        length, thick, ul, ut = v - base, width, ux, uy
    else:
        length, thick, ul, ut = v - base, width, uy, ux
    s = 1 if length >= 0 else -1
    L = abs(length)
    rl, rt = min(r * ul, L), min(r * ut, thick / 2)
    kk = 0.5523
    # path in (t = across, l = along) coordinates, baseline at l = 0
    pts = [(-thick / 2, 0), (-thick / 2, L - rl), (-thick / 2, L - rl + rl * kk), (-thick / 2 + rt - rt * kk, L),
           (-thick / 2 + rt, L), (thick / 2 - rt, L), (thick / 2 - rt + rt * kk, L), (thick / 2, L - rl + rl * kk),
           (thick / 2, L - rl), (thick / 2, 0), (-thick / 2, 0)]
    codes = [MPath.MOVETO, MPath.LINETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4, MPath.LINETO, MPath.CURVE4,
             MPath.CURVE4, MPath.CURVE4, MPath.LINETO, MPath.CLOSEPOLY]
    if horizontal:
        verts = [(base + s * l, x + t) for t, l in pts]
    else:
        verts = [(x + t, base + s * l) for t, l in pts]
    p = PathPatch(MPath(verts, codes), fc=color, ec=ec, lw=lw, zorder=z, hatch=hatch, alpha=alpha)
    ax.add_patch(p)
    return p


def panel_title(ax, letter: str, title: str, size: float = 8.0, dy: float = 0.06, x: float = 0.0, sub: str | None = None):
    """Bold panel letter + title above a data axes (in axes coordinates)."""
    _, hi = _ax_inch(ax)
    y = 1 + dy / hi
    t = ax.text(x, y, f"({letter})", transform=ax.transAxes, fontsize=size, fontweight="bold", color=INK, ha="left",
                va="bottom")
    wi, _ = _ax_inch(ax)
    off = (text_w(f"({letter}) ", size, "bold")) / wi
    ax.text(x + off, y, title, transform=ax.transAxes, fontsize=size, fontweight="semibold", color=INK, ha="left",
            va="bottom")
    if sub:
        ax.text(x, y - (size + 1.5) / 72 / hi, sub, transform=ax.transAxes, fontsize=6.3, color=MUTED, ha="left",
                va="bottom")
    return t


def legend_row(ax, x, y, items, size=6.5, gap=0.16, sw=0.11, sh=0.075, z=10):
    """Horizontal legend on an inch canvas. items: [(label, {'color':..., 'kind': 'box'|'line'|'dot'|'hatch'...})]."""
    for lab, k in items:
        kind = k.get("kind", "box")
        c = k.get("color", G2)
        if kind == "box":
            rbox(ax, x, y - sh / 2, sw, sh, fc=c, ec=k.get("ec", "none"), lw=0.5, r=0.015, z=z, hatch=k.get("hatch"))
        elif kind == "line":
            ax.plot([x, x + sw], [y, y], color=c, lw=k.get("lw", 1.0), ls=k.get("ls", "-"), zorder=z,
                    solid_capstyle="butt")
        elif kind == "dot":
            ax.add_patch(Circle((x + sw / 2, y), k.get("r", 0.03), fc=c, ec=k.get("ec", "white"), lw=0.5, zorder=z))
        T(ax, x + sw + 0.04, y - 0.003, lab, size, SUB, z=z)
        x += sw + 0.04 + text_w(lab, size) + gap
    return x
