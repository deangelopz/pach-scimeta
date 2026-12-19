"""Performance analysis: output, impact and productivity indicators."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from . import normalise as N

ANALYSIS_YEAR = None  # set from the data (latest year + 1) unless given


def h_index(cites) -> int:
    c = sorted((x or 0 for x in cites), reverse=True)
    return sum(1 for i, x in enumerate(c, 1) if x >= i)


def g_index(cites) -> int:
    c = sorted((x or 0 for x in cites), reverse=True)
    tot, g = 0, 0
    for i, x in enumerate(c, 1):
        tot += x
        if tot >= i * i:
            g = i
    return g


def overview(records, now_year=None) -> pd.DataFrame:
    years = [r["year"] for r in records if r["year"]]
    now_year = now_year or max(years) + 1
    first, last = min(years), max(years)
    yc = Counter(years)
    span = last - first
    cagr = ((yc[last] / yc[first]) ** (1 / span) - 1) * 100 if span > 0 and yc[first] > 0 else float("nan")
    authors = Counter(a for r in records for a in r["authors"])
    single = sum(1 for r in records if len(r["authors"]) == 1)
    intl = sum(1 for r in records if len(r["countries"]) > 1)
    cites = [r["cited_by"] or 0 for r in records]
    ages = [now_year - r["year"] for r in records if r["year"]]
    rows = [
        ("Timespan", f"{first}–{last}"),
        ("Documents", len(records)),
        ("Sources (journals, books, etc.)", len({r["source"].lower() for r in records if r["source"]})),
        ("Annual growth rate (%)", round(cagr, 2)),
        ("Average document age (years)", round(float(np.mean(ages)), 2)),
        ("Average citations per document", round(float(np.mean(cites)), 2)),
        ("Total citations", int(sum(cites))),
        ("Authors", len(authors)),
        ("Authors of single-authored documents", len({r["authors"][0] for r in records if len(r["authors"]) == 1})),
        ("Single-authored documents", single),
        ("Co-authors per document", round(float(np.mean([len(r["authors"]) for r in records if r["authors"]])), 2)),
        ("International co-authorship (%)", round(100 * intl / len(records), 2)),
        ("Author keywords (distinct)", len({k for r in records for k in r.get("kw_author", [])})),
        ("Cited references (distinct)", len({rk for r in records for rk in r.get("ref_keys", [])})),
        ("h-index of the corpus", h_index(cites)),
    ]
    return pd.DataFrame(rows, columns=["Indicator", "Value"])


def annual(records, now_year=None) -> pd.DataFrame:
    years = [r["year"] for r in records if r["year"]]
    now_year = now_year or max(years) + 1
    rng = range(min(years), max(years) + 1)
    n = Counter(years)
    tc = defaultdict(int)
    for r in records:
        if r["year"]:
            tc[r["year"]] += r["cited_by"] or 0
    rows = []
    cum = 0
    for y in rng:
        cum += n[y]
        mean_tc = tc[y] / n[y] if n[y] else 0
        rows.append({"Year": y, "Documents": n[y], "Cumulative documents": cum,
                     "Total citations": tc[y], "Mean citations per document": round(mean_tc, 2),
                     "Mean citations per year": round(mean_tc / max(1, now_year - y), 2)})
    return pd.DataFrame(rows)


def authors_table(records, top=20, now_year=None) -> pd.DataFrame:
    years = [r["year"] for r in records if r["year"]]
    now_year = now_year or max(years) + 1
    docs, frac, cites, first_year = defaultdict(int), defaultdict(float), defaultdict(list), {}
    for r in records:
        na = len(r["authors"]) or 1
        for a in r["authors"]:
            docs[a] += 1
            frac[a] += 1 / na
            cites[a].append(r["cited_by"] or 0)
            if r["year"]:
                first_year[a] = min(first_year.get(a, 9999), r["year"])
    rows = []
    for a in docs:
        h = h_index(cites[a])
        py = first_year.get(a)
        rows.append({"Author": N.author_display(a), "Documents": docs[a],
                     "Fractionalised documents": round(frac[a], 2), "Citations": sum(cites[a]),
                     "h-index": h, "g-index": g_index(cites[a]),
                     "m-index": round(h / max(1, now_year - py), 3) if py else None,
                     "First year": py, "_key": a})
    df = pd.DataFrame(rows).sort_values(["Documents", "Citations"], ascending=False)
    return df.head(top).reset_index(drop=True)


def sources_table(records, top=20, now_year=None) -> pd.DataFrame:
    years = [r["year"] for r in records if r["year"]]
    now_year = now_year or max(years) + 1
    by = defaultdict(list)
    names = {}
    for r in records:
        if r["source"]:
            k = N.norm_title(r["source"])
            by[k].append(r)
            names.setdefault(k, r["source"])
    rows = []
    for k, rs in by.items():
        c = [x["cited_by"] or 0 for x in rs]
        py = min(x["year"] for x in rs if x["year"])
        h = h_index(c)
        rows.append({"Source": names[k], "Documents": len(rs), "Citations": sum(c), "h-index": h,
                     "g-index": g_index(c), "m-index": round(h / max(1, now_year - py), 3), "First year": py})
    df = pd.DataFrame(rows).sort_values(["Documents", "Citations"], ascending=False).reset_index(drop=True)
    return df.head(top) if top else df


def bradford(records) -> pd.DataFrame:
    df = sources_table(records, top=None)[["Source", "Documents"]].copy()
    total = df["Documents"].sum()
    df["Cumulative documents"] = df["Documents"].cumsum()
    df["Rank"] = range(1, len(df) + 1)
    zone = []
    for c in df["Cumulative documents"]:
        zone.append("Zone 1 (core)" if c <= total / 3 + 1e-9 else "Zone 2" if c <= 2 * total / 3 + 1e-9 else "Zone 3")
    # make sure the source that crosses one third is in the core
    if zone and "Zone 1 (core)" not in zone:
        zone[0] = "Zone 1 (core)"
    df["Zone"] = zone
    return df[["Rank", "Source", "Documents", "Cumulative documents", "Zone"]]


def lotka(records) -> tuple[pd.DataFrame, dict]:
    docs = Counter(a for r in records for a in r["authors"])
    dist = Counter(docs.values())
    total = sum(dist.values())
    xs = sorted(dist)
    rows = [{"Documents written": x, "Number of authors": dist[x],
             "Share of authors (%)": round(100 * dist[x] / total, 2),
             "Lotka expected share (%)": round(100 * (dist[1] / total) / x ** 2, 2)} for x in xs]
    fit = {}
    if len(xs) >= 2:
        b, a = np.polyfit(np.log10(xs), np.log10([dist[x] / total for x in xs]), 1)
        fit = {"exponent": round(-b, 3), "constant": round(10 ** a, 3)}
    return pd.DataFrame(rows), fit


def countries_table(records, top=20) -> pd.DataFrame:
    """Country of the first (corresponding) author, split into single-country (SCP)
    and multiple-country (MCP) publications."""
    by = defaultdict(lambda: {"Documents": 0, "SCP": 0, "MCP": 0, "Citations": 0})
    for r in records:
        c = r.get("first_author_country") or (r["countries"][0] if r["countries"] else "")
        if not c:
            continue
        d = by[c]
        d["Documents"] += 1
        d["Citations"] += r["cited_by"] or 0
        if len(r["countries"]) > 1:
            d["MCP"] += 1
        else:
            d["SCP"] += 1
    rows = [{"Country": c, **v, "MCP ratio": round(v["MCP"] / v["Documents"], 3),
             "Citations per document": round(v["Citations"] / v["Documents"], 2)} for c, v in by.items()]
    df = pd.DataFrame(rows).sort_values(["Documents", "Citations"], ascending=False).reset_index(drop=True)
    return df.head(top)


def country_production(records) -> pd.DataFrame:
    """Every country that appears in an affiliation (full counting)."""
    c = Counter(x for r in records for x in r["countries"])
    return pd.DataFrame(c.most_common(), columns=["Country", "Documents (full counting)"])


def institutions_table(records, top=20) -> pd.DataFrame:
    c = Counter(i for r in records for i in dict.fromkeys(r["institutions"]))
    return pd.DataFrame(c.most_common(top), columns=["Institution", "Documents"])


def most_cited(records, top=20, now_year=None) -> pd.DataFrame:
    years = [r["year"] for r in records if r["year"]]
    now_year = now_year or max(years) + 1
    rows = []
    for r in records:
        fa = N.author_display(r["authors"][0]).split(",")[0] if r["authors"] else "Anon."
        rows.append({"Document": f"{fa} et al. ({r['year']})" if len(r["authors"]) > 1 else f"{fa} ({r['year']})",
                     "Title": r["title"], "Source": r["source"], "DOI": r["doi"],
                     "Global citations": r["cited_by"] or 0,
                     "Citations per year": round((r["cited_by"] or 0) / max(1, now_year - (r["year"] or now_year)), 2),
                     "Local citations": r.get("local_citations", 0)})
    df = pd.DataFrame(rows).sort_values("Global citations", ascending=False).reset_index(drop=True)
    return df.head(top)


def keywords_table(records, top=30, field="keywords") -> pd.DataFrame:
    c = Counter(k for r in records for k in r.get(field, []))
    return pd.DataFrame(c.most_common(top), columns=["Keyword", "Occurrences"])
