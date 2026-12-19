"""Publication figures, all drawn to the figure quality standard (figstyle)."""
from __future__ import annotations

import math
import textwrap

import matplotlib.patheffects as pe
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from . import figstyle as S

HALO = [pe.withStroke(linewidth=3, foreground="white")]


def _hbar(df, label_col, value_col, xlabel, width="single", colour=S.PALETTE[0], max_chars=38):
    d = df.iloc[::-1]
    n = len(d)
    fig = S.new_figure(width, height_mm=max(60, 9 + n * 6.2))
    ax = fig.add_subplot(111)
    labels = [textwrap.shorten(str(x), max_chars, placeholder="…") for x in d[label_col]]
    ax.barh(range(n), d[value_col], color=colour, edgecolor=S.INK, linewidth=0.6, height=0.72)
    ax.set_yticks(range(n), labels)
    ax.set_xlabel(xlabel)
    vmax = max(d[value_col]) if n else 1
    for i, v in enumerate(d[value_col]):
        ax.text(v + vmax * 0.012, i, f"{v:g}", va="center", ha="left", fontsize=9, gid="value")
    ax.set_xlim(0, vmax * 1.13)
    ax.spines["left"].set_linewidth(1.0)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True)
    fig.tight_layout(pad=0.4)
    return fig


def annual_production(ann, cagr):
    fig = S.new_figure("single", height_mm=62)
    ax = fig.add_subplot(111)
    ax.bar(ann["Year"], ann["Documents"], color=S.PALETTE[0], edgecolor=S.INK, linewidth=0.6, width=0.75)
    ax.set_xlabel("Year")
    ax.set_ylabel("Documents")
    years = list(ann["Year"])
    step = 1 if len(years) <= 10 else 2 if len(years) <= 20 else 5
    ax.set_xticks(years[::step])
    ax.yaxis.grid(True)
    ax.text(0.02, 0.96, f"Annual growth rate: {cagr:.1f}%", transform=ax.transAxes, va="top",
            fontsize=9.5, fontweight="bold")
    fig.tight_layout(pad=0.4)
    return fig


def annual_citations(ann):
    fig = S.new_figure("single", height_mm=62)
    ax = fig.add_subplot(111)
    ax.plot(ann["Year"], ann["Mean citations per year"], color=S.LINE, marker="o",
            markerfacecolor=S.PALETTE[1], markeredgecolor=S.INK, linewidth=1.75, markersize=6)
    ax.set_xlabel("Year of publication")
    ax.set_ylabel("Mean citations per year")
    years = list(ann["Year"])
    step = 1 if len(years) <= 10 else 2 if len(years) <= 20 else 5
    ax.set_xticks(years[::step])
    ax.yaxis.grid(True)
    ax.set_ylim(bottom=0)
    fig.tight_layout(pad=0.4)
    return fig


def top_authors(df):
    return _hbar(df.head(15), "Author", "Documents", "Documents")


def top_sources(df):
    return _hbar(df.head(12), "Source", "Documents", "Documents", width="onehalf", max_chars=55)


def most_cited(df):
    d = df.head(12).copy()
    return _hbar(d, "Document", "Global citations", "Global citations", colour=S.PALETTE[2])


def top_keywords(df):
    return _hbar(df.head(20), "Keyword", "Occurrences", "Occurrences", colour=S.PALETTE[3])


def countries(df):
    d = df.head(12).iloc[::-1]
    n = len(d)
    fig = S.new_figure("single", height_mm=max(60, 14 + n * 6.2))
    ax = fig.add_subplot(111)
    y = range(n)
    ax.barh(y, d["SCP"], color=S.PALETTE[0], edgecolor=S.INK, linewidth=0.6, height=0.72,
            label="Single-country (SCP)")
    ax.barh(y, d["MCP"], left=d["SCP"], color=S.PALETTE[1], edgecolor=S.INK, linewidth=0.6,
            height=0.72, label="Multiple-country (MCP)")
    ax.set_yticks(list(y), list(d["Country"]))
    ax.set_xlabel("Documents")
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True)
    ax.legend(loc="lower right")
    fig.tight_layout(pad=0.4)
    return fig


def bradford(df):
    fig = S.new_figure("single", height_mm=66)
    ax = fig.add_subplot(111)
    core = df[df["Zone"].str.startswith("Zone 1")]
    ax.axvspan(0.6, len(core) + 0.5, color="#E6E6E6", zorder=0, lw=0)
    ax.plot(df["Rank"], df["Cumulative documents"], color=S.LINE, marker="o", markersize=5,
            markerfacecolor=S.PALETTE[0], markeredgecolor=S.INK, linewidth=1.5)
    ax.set_xscale("log")
    from matplotlib.ticker import FixedLocator, NullLocator, FuncFormatter
    ax.xaxis.set_major_locator(FixedLocator([t for t in (1, 2, 5, 10, 20, 50, 100, 200, 500) if t <= df["Rank"].max() * 1.1]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xlabel("Source rank (log scale)")
    ax.set_ylabel("Cumulative documents")
    ax.text(0.03, 0.95, f"Core sources (Zone 1): {len(core)}", transform=ax.transAxes, va="top",
            fontsize=9.5, fontweight="bold")
    fig.tight_layout(pad=0.4)
    return fig


def lotka(df, fit):
    from matplotlib.ticker import FixedLocator, NullLocator, FuncFormatter
    fig = S.new_figure("single", height_mm=64)
    ax = fig.add_subplot(111)
    x = df["Documents written"]
    ax.plot(x, df["Share of authors (%)"], color=S.LINE, marker="o", markerfacecolor=S.PALETTE[0],
            markeredgecolor=S.INK, linewidth=1.75, label="Observed")
    ax.plot(x, df["Lotka expected share (%)"], color=S.LINE, linestyle="--", linewidth=1.5,
            label="Lotka's law (exponent 2)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ticks = [t for t in (1, 2, 5, 10, 20, 50, 100, 200) if t <= x.max() * 1.05]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    ax.set_xlabel("Documents written (log scale)")
    ax.set_ylabel("Share of authors (%, log scale)")
    ax.legend(loc="lower left")
    if fit:
        ax.text(0.03, 0.27, f"Fitted exponent: {fit['exponent']:.2f}", transform=ax.transAxes,
                ha="left", fontsize=9.5)
    ax.yaxis.grid(True)
    fig.tight_layout(pad=0.4)
    return fig


# --------------------------------------------------------------- networks
def network(G, pos, names, title=None, n_labels=20, width="double", height_mm=150,
            max_edges=400, legend=True):
    """Network map: strong cluster colours, dark edges, the top nodes labelled."""
    fig = S.new_figure(width, height_mm=height_mm)
    ax = fig.add_axes([0.01, 0.13 if legend else 0.01, 0.98, 0.86 if legend else 0.98])
    ax.set_axis_off()
    nodes = list(G.nodes())
    if not nodes:
        ax.text(0.5, 0.5, "No links at this threshold", ha="center", transform=ax.transAxes)
        return fig, {}
    occ = np.array([G.nodes[n]["occ"] for n in nodes], float)
    big = max(occ.max(), 1)
    scale = 1.0 if width != "a3" else 2.2
    sizes = scale * (40 + 560 * np.sqrt(occ / big))
    # edges: strongest links only, so the map stays readable
    edges = sorted(G.edges(data=True), key=lambda e: -e[2]["weight"])[:max_edges]
    if edges:
        wmax = max(e[2]["weight"] for e in edges)
        segs = [[pos[a], pos[b]] for a, b, _ in edges]
        lws = [0.75 + 1.75 * (d["weight"] / wmax) for *_, d in edges]
        ax.add_collection(LineCollection(segs, colors=S.EDGE_DARK, linewidths=lws, zorder=1))
    cols = [_cluster_colour(G.nodes[n].get("cluster", 0)) for n in nodes]
    xy = np.array([pos[n] for n in nodes])
    ax.scatter(xy[:, 0], xy[:, 1], s=sizes, c=cols, edgecolors=S.INK, linewidths=0.8, zorder=2)
    # labels for the largest nodes, sized 9-14 pt by weight
    order = np.argsort(-occ)[:n_labels]
    pad = 0.08
    ax.set_xlim(xy[:, 0].min() - pad, xy[:, 0].max() + pad)
    ax.set_ylim(xy[:, 1].min() - pad, xy[:, 1].max() + 2 * pad)
    fig.canvas.draw()
    px_per_pt = fig.dpi / 72
    inv = ax.transData.inverted()
    texts = []
    for i in order:
        fs = 9 + 5 * math.sqrt(occ[i] / big)
        if width == "a3":
            fs *= 1.3
        # sit the label just above its node, not on top of it
        r_pt = math.sqrt(sizes[i]) / 2 + 1.5
        px, py = ax.transData.transform(xy[i])
        lx, ly = inv.transform((px, py + r_pt * px_per_pt))
        t = ax.text(lx, ly, str(G.nodes[nodes[i]]["label"]), fontsize=round(fs, 1),
                    ha="center", va="bottom", fontweight="bold" if occ[i] >= 0.5 * big else "normal",
                    zorder=3, path_effects=HALO, gid="label")
        texts.append(t)
    r = fig.canvas.get_renderer()
    ab = ax.get_window_extent(r)

    def clamp():
        for t in texts:
            bb = t.get_window_extent(r)
            if bb.x0 < ab.x0 or bb.x1 > ab.x1 or bb.y0 < ab.y0 or bb.y1 > ab.y1:
                x, y = ax.transData.transform(t.get_position())
                x += max(0, ab.x0 + 3 - bb.x0) - max(0, bb.x1 - ab.x1 + 3)
                y += max(0, ab.y0 + 3 - bb.y0) - max(0, bb.y1 - ab.y1 + 3)
                t.set_position(ax.transData.inverted().transform((x, y)))

    for it in (300, 120, 60):
        S.repel_labels(texts, ax, iterations=it)
        clamp()
    # drop the smallest labels until none overlap (same test as the quality check)
    dropped = 0
    box = lambda u: u.get_window_extent(r).expanded(1.02, 1.05)
    for t in sorted(texts, key=lambda t: t.get_fontsize()):
        others = [box(u) for u in texts if u is not t and u.get_visible()]
        if any(box(t).overlaps(b) for b in others):
            t.set_visible(False)
            dropped += 1
    if legend and names:
        lim = 44 if width == "double" else 70 if width == "a3" else 30
        handles = [Patch(facecolor=_cluster_colour(c), edgecolor=S.INK,
                         label=textwrap.shorten(f"Cluster {c}: {n}", lim, placeholder="…"))
                   for c, n in sorted(names.items()) if c > 0][:8]
        fig.legend(handles=handles, loc="lower left", ncol=2 if width != "single" else 1,
                   bbox_to_anchor=(0.01, 0.0), fontsize=9.5 if width != "a3" else 13,
                   handlelength=1.2, columnspacing=1.2)
    return fig, {"labels_dropped": dropped}


def _cluster_colour(c):
    if c <= 0:
        return "#9A9A9A"
    return S.PALETTE[(c - 1) % len(S.PALETTE)]


def thematic_map(df):
    fig = S.new_figure("onehalf", height_mm=110)
    ax = fig.add_subplot(111)
    mc, md = df.attrs.get("median_centrality"), df.attrs.get("median_density")
    x, y = df["Callon centrality"], df["Callon density"]
    occ = df["Occurrences"].astype(float)
    sizes = 120 + 1400 * occ / occ.max()
    cols = [_cluster_colour(int(c)) for c in df["Cluster"]]
    ax.axvline(mc, color=S.LINE, linestyle="--", linewidth=1.0, zorder=1)
    ax.axhline(md, color=S.LINE, linestyle="--", linewidth=1.0, zorder=1)
    ax.scatter(x, y, s=sizes, c=cols, edgecolors=S.INK, linewidths=0.9, zorder=2)
    texts = []
    mid = x.min() + 0.62 * ((x.max() - x.min()) or 1)
    for xi, yi, th, sz in zip(x, y, df["Theme"], sizes):
        label = "\n".join(textwrap.shorten(w, 28, placeholder="…") for w in th.split(", ")[:3])
        right = xi <= mid
        off = (math.sqrt(sz) / 2 + 4) * (1 if right else -1)
        texts.append(ax.annotate(label, (xi, yi), xytext=(off, 0), textcoords="offset points",
                                 fontsize=9, ha="left" if right else "right", va="center", zorder=3,
                                 bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=S.INK, lw=0.6),
                                 gid="label"))
    ax.set_xlabel("Relevance degree (Callon centrality)")
    ax.set_ylabel("Development degree (Callon density)")
    dx = (x.max() - x.min()) or 1
    dy = (y.max() - y.min()) or 1
    ax.set_xlim(x.min() - 0.45 * dx, x.max() + 0.45 * dx)
    ax.set_ylim(y.min() - 0.25 * dy, y.max() + 0.3 * dy)
    corner = dict(fontsize=10, fontweight="bold", transform=ax.transAxes)
    ax.text(0.98, 0.98, "Motor themes", ha="right", va="top", **corner)
    ax.text(0.02, 0.98, "Niche themes", ha="left", va="top", **corner)
    ax.text(0.02, 0.02, "Emerging or\ndeclining themes", ha="left", va="bottom", **corner)
    ax.text(0.98, 0.02, "Basic themes", ha="right", va="bottom", **corner)
    fig.tight_layout(pad=0.4)
    return fig
