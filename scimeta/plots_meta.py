"""Forest, funnel, PRISMA 2020 and path diagrams, drawn to the figure standard."""
from __future__ import annotations

import math
import textwrap

import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
from scipy import stats

from . import figstyle as S
from .meta import z_to_r

FILL = "#DCE9F5"  # pale blue box fill (text on it stays black)


def _stars(p):
    return "***" if p < .001 else "**" if p < .01 else "*" if p < .05 else ""


def _fmt(x, d=2):
    s = f"{x:.{d}f}"
    return s.replace("0.", ".", 1) if abs(x) < 1 else s


# ------------------------------------------------------------------ forest
def forest(res, labels, title=None):
    k = res.k
    yi, vi = res.yi, res.vi
    z = stats.norm.ppf(0.975)
    lo, hi = z_to_r(yi - z * np.sqrt(vi)), z_to_r(yi + z * np.sqrt(vi))
    ri = z_to_r(yi)
    rows = k + 3
    H = 30 + rows * 5.6
    fig = S.new_figure("double", height_mm=H)
    ax = fig.add_axes([0.32, 21 / H, 0.39, 1 - 21 / H - 5 / H])
    y = np.arange(k, 0, -1) + 2
    w = res.weights
    sizes = 14 + 110 * (w / w.max())
    for yy, l, h in zip(y, lo, hi):
        ax.plot([l, h], [yy, yy], color=S.LINE, linewidth=1.2, solid_capstyle="butt")
    ax.scatter(ri, y, s=sizes, marker="s", c=S.PALETTE[0], edgecolors=S.INK, linewidths=0.8, zorder=3)
    est, cl, cu = z_to_r(res.estimate), z_to_r(res.ci[0]), z_to_r(res.ci[1])
    pl, pu = z_to_r(res.pi[0]), z_to_r(res.pi[1])
    ax.add_patch(Polygon([[cl, 1], [est, 1.38], [cu, 1], [est, 0.62]], closed=True, facecolor=S.PALETTE[1],
                         edgecolor=S.INK, linewidth=0.9, zorder=3))
    ax.plot([pl, pu], [0.1, 0.1], color=S.LINE, linewidth=1.2)
    for xx in (pl, pu):
        ax.plot([xx, xx], [-0.12, 0.32], color=S.LINE, linewidth=1.2)
    ax.axvline(0, color=S.LINE, linestyle="--", linewidth=0.9)
    xmin = min(-0.1, np.min(lo), pl) - 0.05
    xmax = max(np.max(hi), pu) + 0.05
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(-0.6, k + 3.2)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Correlation (r)")
    tf = ax.get_yaxis_transform()
    ax.text(-0.82, k + 2.9, "Study", transform=tf, fontsize=9.5, fontweight="bold", va="center")
    ax.text(-0.18, k + 2.9, "N", transform=tf, fontsize=9.5, fontweight="bold", va="center", ha="right")
    ax.text(1.04, k + 2.9, "r [95% CI]", transform=tf, fontsize=9.5, fontweight="bold", va="center")
    ax.text(1.62, k + 2.9, "Weight", transform=tf, fontsize=9.5, fontweight="bold", va="center", ha="right")
    ns = [int(round(1 / v + 3)) for v in vi]
    for yy, lab, n, r, l, h, ww in zip(y, labels, ns, ri, lo, hi, w):
        ax.text(-0.82, yy, textwrap.shorten(lab, 34, placeholder="…"), transform=tf, fontsize=9, va="center")
        ax.text(-0.18, yy, f"{n}", transform=tf, fontsize=9, va="center", ha="right")
        ax.text(1.04, yy, f"{r:.2f} [{l:.2f}, {h:.2f}]", transform=tf, fontsize=9, va="center")
        ax.text(1.62, yy, f"{ww:.1f}%", transform=tf, fontsize=9, va="center", ha="right")
    ax.text(-0.82, 1, f"Random effects ({res.method})", transform=tf, fontsize=9, va="center", fontweight="bold")
    ax.text(1.04, 1, f"{est:.2f} [{cl:.2f}, {cu:.2f}]", transform=tf, fontsize=9, va="center", fontweight="bold")
    ax.text(1.62, 1, "100%", transform=tf, fontsize=9, va="center", ha="right", fontweight="bold")
    ax.text(-0.82, 0.1, "Prediction interval", transform=tf, fontsize=9, va="center")
    ax.text(1.04, 0.1, f"[{pl:.2f}, {pu:.2f}]", transform=tf, fontsize=9, va="center")
    het = (f"Heterogeneity: τ² = {res.tau2:.3f}; Q({res.Q_df}) = {res.Q:.2f}, p {'< .001' if res.Q_p < .001 else '= ' + _fmt(res.Q_p, 3)}; "
           f"I² = {res.I2:.1f}%")
    fig.text(0.01, 2.5 / H, het, fontsize=9)
    return fig


# ------------------------------------------------------------------ funnel
def funnel(res, filled=None):
    fig = S.new_figure("single", height_mm=72)
    ax = fig.add_subplot(111)
    sei = np.sqrt(res.vi)
    semax = sei.max() * 1.1
    se_line = np.linspace(0, semax, 50)
    for sgn in (-1, 1):
        ax.plot(res.estimate + sgn * 1.96 * se_line, se_line, color=S.LINE, linestyle="--", linewidth=1.0)
    ax.axvline(res.estimate, color=S.LINE, linewidth=1.2)
    ax.scatter(res.yi, sei, s=34, c=S.PALETTE[0], edgecolors=S.INK, linewidths=0.8, zorder=3, label="Studies")
    if filled is not None and len(filled["filled_y"]):
        ax.scatter(filled["filled_y"], np.sqrt(filled["filled_v"]), s=34, c="white", edgecolors=S.INK,
                   linewidths=1.0, zorder=3, label="Filled (trim-and-fill)")
        ax.legend(loc="lower right")
    ax.set_ylim(semax, 0)
    ax.set_xlabel("Fisher's z")
    ax.set_ylabel("Standard error")
    fig.tight_layout(pad=0.4)
    return fig


# ------------------------------------------------------------------ PRISMA
def prisma(c):
    """PRISMA 2020 flow diagram for new systematic reviews (databases only)."""
    fig = S.new_figure("double", height_mm=168 * S.WIDTHS_MM["double"] / 190)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 190)  # drawing units; the figure itself is 170 mm wide
    ax.set_ylim(0, 168)
    ax.set_axis_off()

    def box(x, y, w, h, text, fill="white", bold=False, fs=9):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", facecolor=fill,
                                    edgecolor=S.INK, linewidth=0.9))
        ax.text(x + 2.0, y + h - 2.0, text, ha="left", va="top", fontsize=fs,
                fontweight="bold" if bold else "normal", linespacing=1.3)

    def arrow(x1, y1, x2, y2):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=9, color=S.LINE,
                                     linewidth=1.1, shrinkA=0, shrinkB=0))

    # phase bars
    for y0, h, lab in ((118, 38, "Identification"), (22, 92, "Screening"), (2, 22, "Included")):
        ax.add_patch(Rectangle((2, y0), 9, h, facecolor=FILL, edgecolor=S.INK, linewidth=0.9))
        ax.text(6.5, y0 + h / 2, lab, rotation=90, ha="center", va="center", fontsize=9.5, fontweight="bold")
    ax.add_patch(Rectangle((14, 159), 174, 8, facecolor=FILL, edgecolor=S.INK, linewidth=0.9))
    ax.text(101, 163, "Identification of studies via databases", ha="center", va="center", fontsize=10,
            fontweight="bold")
    ids = "\n".join(f"   {db} (n = {n})" for db, n in c["identified"].items())
    box(14, 118, 80, 38, f"Records identified from databases\n(n = {c['identified_total']}):\n{ids}")
    rem = (f"Records removed before screening:\n   Duplicate records removed\n   (n = {c['duplicates']})\n"
           f"   Removed by date, language or\n   document-type filters (n = {c['filtered']})")
    box(106, 122, 82, 30, rem)
    arrow(94, 137, 106, 137)
    box(14, 96, 80, 14, f"Records screened\n(n = {c['screened']})")
    arrow(54, 118, 54, 110)
    box(106, 96, 82, 14, f"Records excluded at title and abstract\n(n = {c['excluded_screening']})")
    arrow(94, 103, 106, 103)
    box(14, 74, 80, 14, f"Reports sought for retrieval\n(n = {c['sought']})")
    arrow(54, 96, 54, 88)
    box(106, 74, 82, 14, f"Reports not retrieved\n(n = {c['not_retrieved']})")
    arrow(94, 81, 106, 81)
    box(14, 52, 80, 14, f"Reports assessed for eligibility\n(n = {c['assessed']})")
    arrow(54, 74, 54, 66)
    reasons = list(c["fulltext_reasons"].items())[:5]
    rtxt = "\n".join(f"   {textwrap.shorten(r, 38, placeholder='…')} (n = {n})" for r, n in reasons)
    h = 10 + 4.6 * max(1, len(reasons))
    box(106, 66 - h + 0, 82, h, f"Reports excluded (n = {c['excluded_fulltext']}):\n{rtxt}")
    arrow(94, 59, 106, 59)
    inc = f"Studies included in review\n(n = {c['included']})"
    if c.get("in_meta_analysis") is not None:
        inc += f"\nStudies included in the meta-analysis\nand MASEM (n = {c['in_meta_analysis']})"
    box(14, 2, 80, 22 if c.get("in_meta_analysis") is not None else 14, inc)
    arrow(54, 52, 54, 24 if c.get("in_meta_analysis") is not None else 16)
    return fig


# --------------------------------------------------------------- path model
def path_diagram(model, s2, names=None, k=None):
    names = names or {}
    V = model.variables
    preds = {v: [p for o, p, _ in model.paths if o == v] for v in V}
    depth = {}

    def d(v):
        if v not in depth:
            depth[v] = 0 if not preds[v] else 1 + max(d(p) for p in preds[v])
        return depth[v]
    for v in V:
        d(v)
    layers = {}
    for v in V:
        layers.setdefault(depth[v], []).append(v)
    nl = max(layers) + 1
    fig = S.new_figure("double", height_mm=124)
    ax = fig.add_axes([0, 0.2, 1, 0.8])
    W, H = 190, 99
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_axis_off()
    bw, bh = 32, 15
    pos = {}
    for L, vs in layers.items():
        x = 8 + bw / 2 + L * ((W - 16 - bw) / max(1, nl - 1))
        for i, v in enumerate(vs):
            y = H / 2 + ((len(vs) - 1) / 2 - i) * (H - 22) / max(1, len(vs) - 1 if len(vs) > 1 else 1)
            if len(vs) == 1:
                y = H / 2
            pos[v] = (x, y)
    est = {e["Parameter"]: e for e in s2.estimates}
    for v, (x, y) in pos.items():
        ax.add_patch(FancyBboxPatch((x - bw / 2, y - bh / 2), bw, bh, boxstyle="round,pad=0,rounding_size=1.5",
                                    facecolor=FILL, edgecolor=S.INK, linewidth=1.1, zorder=2))
        label = "\n".join(textwrap.wrap(names.get(v, v), 18)[:2])
        ax.text(x, y + (1.2 if v in s2.r2 else 0), label, ha="center", va="center", fontsize=9, fontweight="bold",
                zorder=3, linespacing=1.15)
        if v in s2.r2:
            ax.text(x, y - bh / 2 + 2.6, f"R² = {_fmt(s2.r2[v])}", ha="center", va="center", fontsize=9, zorder=3)
    for o, p, _ in model.paths:
        (x1, y1), (x2, y2) = pos[p], pos[o]
        e = est[f"{o} <- {p}"]
        sig = e["p"] < 0.05
        dx, dy = x2 - x1, y2 - y1
        # leave the box edge, not its centre
        t1 = min(abs((bw / 2) / dx) if dx else 9, abs((bh / 2) / dy) if dy else 9)
        t2 = min(abs((bw / 2) / dx) if dx else 9, abs((bh / 2) / dy) if dy else 9)
        a = (x1 + dx * t1, y1 + dy * t1)
        b = (x2 - dx * t2, y2 - dy * t2)
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, color=S.LINE,
                                     linewidth=1.4 if sig else 1.0, linestyle="-" if sig else (0, (4, 3)),
                                     shrinkA=0, shrinkB=1, zorder=1))
        mx, my = a[0] + 0.5 * (b[0] - a[0]), a[1] + 0.5 * (b[1] - a[1])
        if abs(dy) < 1:  # level arrow: put the label above the line, not on it
            my += 3.6
        ax.text(mx, my, f"{_fmt(e['Estimate'])}{_stars(e['p'])}", ha="center", va="center", fontsize=9,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"), zorder=4, gid="label")
    exo_c = [(a, b) for a, b in model.covs if a in model.exogenous and b in model.exogenous]
    for a, b in exo_c:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        e = est.get(f"{a} <-> {b}") or est.get(f"{b} <-> {a}")
        ax.add_patch(FancyArrowPatch((x1 - bw / 2, y1), (x2 - bw / 2, y2), arrowstyle="<|-|>", mutation_scale=9,
                                     color=S.LINE, linewidth=1.0, connectionstyle="arc3,rad=0.5", zorder=1))
        ax.text(min(x1, x2) - bw / 2 - 5, (y1 + y2) / 2, _fmt(e["Estimate"]), ha="right", va="center", fontsize=9)
    fit = (f"χ²({s2.df}) = {s2.chi2:.2f}, p {'< .001' if s2.p < .001 else '= ' + _fmt(s2.p, 3)}; "
           f"RMSEA = {s2.rmsea:.3f} [90% CI {s2.rmsea_ci[0]:.3f}, {s2.rmsea_ci[1]:.3f}]; CFI = {s2.cfi:.3f}; "
           f"TLI = {s2.tli:.3f}; SRMR = {s2.srmr:.3f}")
    note = "Standardised path coefficients. * p < .05, ** p < .01, *** p < .001; dashed arrows are not significant."
    if k:
        note += f" k = {k} studies, N = {s2.n:,}."
    fit1, fit2 = fit.split("; CFI")
    lines = [fit1 + ";", "CFI" + fit2] + textwrap.wrap(note, 92)
    fig.text(0.02, 0.02, "\n".join(lines), fontsize=9, va="bottom", linespacing=1.35)
    return fig


# ------------------------------------------------------------- gap matrix
def gap_matrix(M, names=None):
    """Studies per construct and country; empty cells mark untested contexts."""
    from matplotlib.colors import LinearSegmentedColormap
    names = names or {}
    rows, cols = list(M.index), [names.get(c, c) for c in M.columns]
    H = 32 + 8 * len(rows)
    fig = S.new_figure("double", height_mm=H)
    ax = fig.add_axes([42 / 170, 12 / H, 124 / 170, (8 * len(rows)) / H])
    cmap = LinearSegmentedColormap.from_list("gm", ["#FFFFFF", "#C6DBEF", "#6BAED6"])
    vmax = max(1, M.values.max())
    ax.imshow(M.values, cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
    for i in range(len(rows)):
        for j in range(len(cols)):
            v = int(M.values[i, j])
            ax.text(j, i, "–" if v == 0 else str(v), ha="center", va="center", fontsize=9.5,
                    fontweight="bold" if v else "normal")
    ax.set_xticks(range(len(cols)), ["\n".join(textwrap.wrap(c, 14)) for c in cols], fontsize=9)
    ax.set_yticks(range(len(rows)), rows, fontsize=9)
    ax.tick_params(length=0)
    ax.xaxis.tick_top()
    for s in ax.spines.values():
        s.set_visible(True)
        s.set_linewidth(0.8)
    ax.set_xticks(np.arange(-.5, len(cols)), minor=True)
    ax.set_yticks(np.arange(-.5, len(rows)), minor=True)
    ax.grid(which="minor", color=S.INK, linewidth=0.6)
    ax.tick_params(which="minor", length=0)
    fig.text(0.02, 3 / H, "Cells give the number of studies; a dash marks a construct not yet studied in that country.",
             fontsize=9)
    return fig


# ------------------------------------------------- methodological framework
def framework(c):
    """Five-stage methodological framework with the counts from this review."""
    fig = S.new_figure("double", height_mm=112)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 170)
    ax.set_ylim(0, 112)
    ax.set_axis_off()
    stages = [
        ("Stage 1: Planning", c["planning"]),
        ("Stage 2: Searching", c["searching"]),
        ("Stage 3: Screening", c["screening"]),
        ("Stage 4: Extraction and appraisal", c["extraction"]),
        ("Stage 5: Analysis, synthesis and reporting", c["analysis"]),
    ]
    h, gap, y = 17.6, 4.2, 112 - 3
    for i, (head, body) in enumerate(stages):
        y0 = y - h
        ax.add_patch(FancyBboxPatch((3, y0), 46, h, boxstyle="round,pad=0,rounding_size=1.2", facecolor=FILL,
                                    edgecolor=S.INK, linewidth=1.0))
        ax.text(26, y0 + h / 2, "\n".join(textwrap.wrap(head, 20)), ha="center", va="center", fontsize=9.5,
                fontweight="bold", linespacing=1.2)
        ax.add_patch(FancyBboxPatch((55, y0), 112, h, boxstyle="round,pad=0,rounding_size=1.2", facecolor="white",
                                    edgecolor=S.INK, linewidth=1.0))
        wrapped = []
        for line in body:
            wrapped += textwrap.wrap(line, 66)
        ax.text(58, y0 + h - 2.2, "\n".join(wrapped[:4]), ha="left", va="top", fontsize=9, linespacing=1.3)
        ax.add_patch(FancyArrowPatch((49, y0 + h / 2), (55, y0 + h / 2), arrowstyle="-|>", mutation_scale=8,
                                     color=S.LINE, linewidth=1.0, shrinkA=0, shrinkB=0))
        if i < len(stages) - 1:
            ax.add_patch(FancyArrowPatch((26, y0), (26, y0 - gap), arrowstyle="-|>", mutation_scale=8,
                                         color=S.LINE, linewidth=1.0, shrinkA=0, shrinkB=0))
        y = y0 - gap
    return fig
