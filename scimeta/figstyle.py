"""Figure quality standard for PACH SciMeta.

Every figure is drawn at its final print width, with black text of at least
9 pt, strong colours, no transparency on text or lines, and is exported at
600 dpi (PNG and TIFF) plus vector PDF and SVG. ``check_figure`` enforces the
rules before export and ``save_figure`` refuses to write a figure that fails.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import colors as mcolors  # noqa: E402
from matplotlib.font_manager import FontProperties, findfont  # noqa: E402

MM = 1 / 25.4  # inches per millimetre
WIDTHS_MM = {"single": 85, "onehalf": 130, "double": 170, "a3": 400}

# Okabe-Ito colour-blind-safe palette, strongest colours first.
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7",
           "#E69F00", "#56B4E9", "#F0E442", "#000000"]
INK = "#000000"            # all text
LINE = "#000000"           # axes, frames, data lines
EDGE_DARK = "#3A3A3A"      # network edges, outlines (contrast 11.6:1 on white)
GRID = "#BFBFBF"           # grid lines only (behind data)

MIN_FONT_PT = 9.0
MIN_CONTRAST = 7.0
MIN_FILL_ALPHA = 0.85


def _font_family() -> list[str]:
    fams = []
    for name in ("Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"):
        path = findfont(FontProperties(family=name), fallback_to_default=False) \
            if _has_font(name) else None
        if path:
            fams.append(name)
    return fams or ["DejaVu Sans"]


def _has_font(name: str) -> bool:
    from matplotlib import font_manager
    return any(f.name == name for f in font_manager.fontManager.ttflist)


def apply_style() -> None:
    """Set matplotlib defaults to the figure quality standard."""
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": _font_family(),
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "legend.fontsize": 9.5,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": LINE,
        "axes.linewidth": 1.0,
        "xtick.color": INK,
        "ytick.color": INK,
        "xtick.major.width": 1.0,
        "ytick.major.width": 1.0,
        "lines.linewidth": 1.75,
        "lines.markersize": 6,
        "lines.markeredgecolor": INK,
        "patch.edgecolor": INK,
        "patch.linewidth": 0.8,
        "axes.grid": False,
        "grid.color": GRID,
        "grid.linewidth": 0.5,
        "axes.axisbelow": True,
        "axes.prop_cycle": matplotlib.cycler(color=PALETTE),
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "legend.frameon": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })


def new_figure(width: str = "single", height_mm: float | None = None):
    """Create a figure at final print size (width key or mm)."""
    apply_style()
    w = WIDTHS_MM.get(width, width) if isinstance(width, str) else width
    h = height_mm if height_mm else w * 0.68
    return plt.figure(figsize=(w * MM, h * MM))


# ---------------------------------------------------------------- checks
def _lum(c) -> float:
    r, g, b = mcolors.to_rgb(c)

    def ch(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(c1, c2="white") -> float:
    a, b = sorted((_lum(c1), _lum(c2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


@dataclass
class CheckReport:
    passed: bool = True
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def fail(self, msg):
        self.passed = False
        self.problems.append(msg)


def _alpha(artist) -> float:
    a = artist.get_alpha()
    return 1.0 if a is None else a


def check_figure(fig, min_font=MIN_FONT_PT) -> CheckReport:
    """Check font size, contrast, transparency and label overlap."""
    rep = CheckReport()
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    hidden = set()
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            lo, hi = sorted(axis.get_view_interval())
            span = (hi - lo) or 1
            for tick in axis.get_major_ticks() + axis.get_minor_ticks():
                loc = tick.get_loc()
                if loc is None or not (lo - 1e-9 * span <= loc <= hi + 1e-9 * span):
                    hidden.update({id(tick.label1), id(tick.label2)})
    texts = [t for t in fig.findobj(matplotlib.text.Text)
             if t.get_visible() and t.get_text().strip() and id(t) not in hidden]
    for t in texts:
        if t.get_fontsize() < min_font - 1e-6:
            rep.fail(f"Text '{t.get_text()[:30]}' is {t.get_fontsize():.1f} pt "
                     f"(minimum {min_font} pt)")
        if contrast(t.get_color()) < MIN_CONTRAST:
            rep.fail(f"Text '{t.get_text()[:30]}' colour {t.get_color()} has "
                     f"contrast {contrast(t.get_color()):.1f}:1 (minimum 7:1)")
        if _alpha(t) < 1.0:
            rep.fail(f"Text '{t.get_text()[:30]}' is transparent")
    for ln in fig.findobj(matplotlib.lines.Line2D):
        if not ln.get_visible() or len(ln.get_xdata()) == 0:
            continue
        col = ln.get_color()
        if mcolors.to_hex(col) == mcolors.to_hex(GRID):
            continue
        if ln.get_linestyle() in ("None", "none", ""):
            continue
        if contrast(col) < MIN_CONTRAST:
            rep.fail(f"Line colour {col} has contrast {contrast(col):.1f}:1")
        if _alpha(ln) < 1.0:
            rep.fail("A data line is transparent")
    for p in fig.findobj(matplotlib.patches.Patch):
        if p is fig.patch or not p.get_visible():
            continue
        fc = p.get_facecolor()
        if fc[3] > 0 and fc[3] < MIN_FILL_ALPHA - 1e-6:
            rep.fail(f"A fill has opacity {fc[3]:.2f} (minimum {MIN_FILL_ALPHA})")
    for coll in fig.findobj(matplotlib.collections.Collection):
        fcs = coll.get_facecolors()
        if len(fcs) and (fcs[:, 3] > 0).any() and fcs[:, 3][fcs[:, 3] > 0].min() < MIN_FILL_ALPHA - 1e-6:
            rep.fail("Markers or nodes are drawn with too much transparency")
    # label overlap among data labels (texts flagged with gid 'label')
    labels = [t for t in texts if t.get_gid() == "label"]
    boxes = [t.get_window_extent(renderer).expanded(1.02, 1.05) for t in labels]
    overlaps = 0
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if boxes[i].overlaps(boxes[j]):
                overlaps += 1
    if overlaps:
        rep.fail(f"{overlaps} pair(s) of labels overlap")
    # any two pieces of text that collide (shrunk by 1 px so touching is allowed)
    from matplotlib.transforms import Bbox
    allb = []
    for t in texts:
        b = t.get_window_extent(renderer)
        if b.width > 2 and b.height > 2:
            allb.append((t, Bbox.from_extents(b.x0 + 1, b.y0 + 1, b.x1 - 1, b.y1 - 1)))
    clash = []
    for i in range(len(allb)):
        for j in range(i + 1, len(allb)):
            if allb[i][1].overlaps(allb[j][1]):
                clash.append(f"'{allb[i][0].get_text()[:20]}' and '{allb[j][0].get_text()[:20]}'")
    if clash:
        rep.fail(f"{len(clash)} pair(s) of text overlap, e.g. " + "; ".join(clash[:3]))
    # anything cut off at the figure edge
    fb = fig.bbox
    for t in texts:
        bb = t.get_window_extent(renderer)
        if bb.x0 < fb.x0 - 1 or bb.x1 > fb.x1 + 1 or bb.y0 < fb.y0 - 1 or bb.y1 > fb.y1 + 1:
            rep.fail(f"Text '{t.get_text()[:30]}' runs outside the figure")
    return rep


def save_figure(fig, out_dir: str, name: str, check: bool = True,
                formats=("png", "tiff", "pdf", "svg"), dpi: int = 600) -> dict:
    """Check and export a figure. Returns paths and the check report."""
    os.makedirs(out_dir, exist_ok=True)
    rep = check_figure(fig) if check else CheckReport()
    if not rep.passed:
        plt.close(fig)
        raise FigureQualityError(name, rep.problems)
    paths = {}
    for fmt in formats:
        p = os.path.join(out_dir, f"{name}.{fmt}")
        kw = {"dpi": dpi} if fmt in ("png", "tiff") else {}
        if fmt == "tiff":
            kw["pil_kwargs"] = {"compression": "tiff_lzw"}
        fig.savefig(p, format=fmt, **kw)
        paths[fmt] = p
    # greyscale preview, to confirm the figure still reads in black and white
    try:
        from PIL import Image
        g = Image.open(paths["png"]).convert("L")
        gp = os.path.join(out_dir, "greyscale", f"{name}_grey.png")
        os.makedirs(os.path.dirname(gp), exist_ok=True)
        g.save(gp)
        paths["grey"] = gp
    except Exception:  # pragma: no cover
        pass
    plt.close(fig)
    return {"paths": paths, "report": rep}


class FigureQualityError(Exception):
    def __init__(self, name, problems):
        super().__init__(f"Figure '{name}' failed the quality check:\n  - " +
                         "\n  - ".join(problems))
        self.problems = problems


def repel_labels(texts, ax, iterations: int = 300, step: float = 0.6):
    """Nudge text labels apart until none overlap (simple, deterministic)."""
    fig = ax.figure
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    for _ in range(iterations):
        moved = False
        boxes = [t.get_window_extent(r).expanded(1.06, 1.12) for t in texts]
        for i in range(len(texts)):
            for j in range(i + 1, len(texts)):
                if boxes[i].overlaps(boxes[j]):
                    bi, bj = boxes[i], boxes[j]
                    dy = (bi.y0 + bi.y1) / 2 - (bj.y0 + bj.y1) / 2
                    dx = (bi.x0 + bi.x1) / 2 - (bj.x0 + bj.x1) / 2
                    sy = step * (bi.height if abs(dy) < 1e-9 else abs(dy) / (abs(dy) + 1e-9) * bi.height)
                    sx = step * 0.5 * bi.width * (1 if dx >= 0 else -1)
                    sign = 1 if dy >= 0 else -1
                    for t, s in ((texts[i], sign), (texts[j], -sign)):
                        x, y = t.get_position()
                        px, py = ax.transData.transform((x, y))
                        px += s * sx * 0.25
                        py += s * sy * 0.5
                        t.set_position(inv.transform((px, py)))
                    moved = True
                    boxes[i] = texts[i].get_window_extent(r).expanded(1.06, 1.12)
                    boxes[j] = texts[j].get_window_extent(r).expanded(1.06, 1.12)
        if not moved:
            return True
    return False
