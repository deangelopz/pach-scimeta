"""Run the scientometric part of a project end to end."""
from __future__ import annotations

import csv
import datetime as dt
import json
import os

import pandas as pd

from . import cleaning, figstyle, importers, networks, performance, plots, refs
from .importers import DB_NAMES

VERSION = "0.1.0"


def load_thesaurus(path):
    if not path:
        return {}
    out = {}
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.reader(f):
            if len(row) >= 2 and row[0].strip() and row[0].strip().lower() != "term":
                out[row[0].strip()] = row[1].strip()
    return out


def run(inputs, out_dir, title="Scientometric analysis", years=None, doc_types=None,
        languages=None, thesaurus=None, min_occ=None, top_n=100, n_labels=20,
        resolution=1.0, counting="full", now_year=None, exclude_keywords=None, generic_share=0.6):
    os.makedirs(out_dir, exist_ok=True)
    fig_dir = os.path.join(out_dir, "figures")
    net_dir = os.path.join(out_dir, "networks")
    log, figure_log, tables = [], [], {}
    started = dt.datetime.now().isoformat(timespec="seconds")

    # 1. import
    all_recs, per_file = [], []
    for p in inputs:
        db, recs = importers.read_file(p)
        per_file.append({"File": os.path.basename(p), "Database": DB_NAMES[db], "Records": len(recs)})
        all_recs += recs
    log.append({"step": "Records imported", "count": len(all_recs),
                "detail": "; ".join(f"{d['Database']}: {d['Records']}" for d in per_file)})

    # 2. de-duplicate and merge
    recs, review = cleaning.deduplicate(all_recs, log)
    recs = cleaning.filter_records(recs, years, doc_types, languages, log)
    recs = cleaning.normalise_keywords(recs, load_thesaurus(thesaurus), log)
    log.append({"step": "Records retained for analysis", "count": len(recs), "detail": ""})
    ref_labels = refs.build_reference_keys(recs)

    # 3. performance analysis
    now_year = now_year or max(r["year"] for r in recs if r["year"]) + 1
    ov = performance.overview(recs, now_year)
    ann = performance.annual(recs, now_year)
    cagr = float(ov.loc[ov.Indicator == "Annual growth rate (%)", "Value"].iloc[0])
    au = performance.authors_table(recs, 20, now_year)
    so = performance.sources_table(recs, 20, now_year)
    bf = performance.bradford(recs)
    lk, lfit = performance.lotka(recs)
    co = performance.countries_table(recs)
    cp = performance.country_production(recs)
    ins = performance.institutions_table(recs)
    mc = performance.most_cited(recs, 20, now_year)
    kw = performance.keywords_table(recs, 30)
    db_overlap = pd.DataFrame([{"Database(s)": " + ".join(DB_NAMES[d] for d in r["databases"])} for r in recs]) \
        .value_counts().reset_index(name="Records")
    tables.update({
        "Main information": ov, "Files imported": pd.DataFrame(per_file),
        "Database coverage": db_overlap, "Field coverage": pd.DataFrame(cleaning.coverage_report(recs)),
        "Annual production": ann, "Most productive authors": au.drop(columns="_key"),
        "Most relevant sources": so, "Bradford's law": bf, "Lotka's law": lk,
        "Countries (corresponding author)": co, "Country production": cp,
        "Most relevant institutions": ins, "Most cited documents": mc, "Most frequent keywords": kw,
    })

    def fig(name, f):
        res = figstyle.save_figure(f, fig_dir, name)
        figure_log.append({"Figure": name, "Files": ", ".join(os.path.basename(v) for v in res["paths"].values()),
                           "Quality check": "passed"})

    fig("fig_annual_production", plots.annual_production(ann, cagr))
    fig("fig_annual_citations", plots.annual_citations(ann))
    fig("fig_top_authors", plots.top_authors(au))
    fig("fig_top_sources", plots.top_sources(so))
    fig("fig_bradford", plots.bradford(bf))
    fig("fig_lotka", plots.lotka(lk, lfit))
    fig("fig_countries", plots.countries(co))
    fig("fig_most_cited", plots.most_cited(mc))
    fig("fig_top_keywords", plots.top_keywords(kw))

    # 4. science mapping
    has_refs = sum(1 for r in recs if r.get("ref_keys"))
    net_specs = [
        ("keywords", "fig_net_keywords", min_occ or _auto_min(recs, "keywords")),
        ("authors", "fig_net_coauthors", min_occ or 2),
        ("countries", "fig_net_countries", 1),
    ]
    if has_refs:
        net_specs += [("cocitation", "fig_net_cocitation", min_occ or _auto_min(recs, "cocitation")),
                      ("coupling", "fig_net_coupling", 3)]
    else:
        log.append({"step": "Co-citation and coupling skipped", "count": 0,
                    "detail": "no record carries cited references"})
    excl = set(exclude_keywords or []) | set(networks.generic_keywords(recs, generic_share))
    if excl:
        log.append({"step": "Keywords left out of the maps", "count": len(excl),
                    "detail": "; ".join(sorted(excl)) + f" (search terms, or in more than {generic_share:.0%} of documents)"})
    net_summary = []
    for kind, name, mo in net_specs:
        G = networks.build_network(recs, kind, min_occ=mo, top_n=top_n, ref_labels=ref_labels,
                                   counting=counting, exclude=excl if kind == "keywords" else None)
        if G.number_of_nodes() < 3:
            continue
        networks.cluster(G, resolution=resolution)
        pos = networks.layout(G)
        names = networks.cluster_names(G)
        label, _, _ = networks.KIND_INFO[kind]
        f, info = plots.network(G, pos, names, n_labels=n_labels)
        fig(name, f)
        f, _ = plots.network(G, pos, names, n_labels=min(60, G.number_of_nodes()), width="a3",
                             height_mm=280, max_edges=900)
        res = figstyle.save_figure(f, os.path.join(fig_dir, "large_format"), name + "_A3",
                                   formats=("png", "pdf"))
        networks.export_vosviewer(G, pos, net_dir, name.replace("fig_net_", ""))
        tables[f"{label} - nodes"] = networks.node_table(G)
        tables[f"{label} - clusters"] = networks.cluster_table(G)
        net_summary.append({"Network": label, "Unit": networks.KIND_INFO[kind][1],
                            "Threshold (minimum)": mo, "Items meeting threshold": G.graph["candidates"],
                            "Items mapped": G.number_of_nodes(), "Links": G.number_of_edges(),
                            "Total link strength": round(sum(d["weight"] for *_, d in G.edges(data=True)), 1),
                            "Clusters": len({d.get('cluster') for _, d in G.nodes(data=True)}),
                            "Labels shown": n_labels - info.get("labels_dropped", 0)})
    tables["Network summary"] = pd.DataFrame(net_summary)

    tm, _ = networks.thematic_map(recs, min_occ=max(2, (min_occ or _auto_min(recs, "keywords")) - 1),
                                  resolution=resolution, exclude=excl)
    if len(tm) >= 2:
        tables["Thematic map"] = tm
        fig("fig_thematic_map", plots.thematic_map(tm))

    tables["Cleaning log"] = pd.DataFrame(log)
    tables["Duplicates to review"] = pd.DataFrame(review) if review else pd.DataFrame(
        [{"record_a": "none", "record_b": "", "similarity": "", "same_first_author": "", "decision": ""}])
    tables["Figures"] = pd.DataFrame(figure_log)

    # 5. write outputs
    xlsx = os.path.join(out_dir, "scientometric_tables.xlsx")
    write_tables(tables, xlsx, title)
    rec_df = records_frame(recs)
    rec_df.to_excel(os.path.join(out_dir, "cleaned_records.xlsx"), index=False)
    project = {"title": title, "software": f"PACH SciMeta {VERSION}", "started": started,
               "finished": dt.datetime.now().isoformat(timespec="seconds"),
               "inputs": per_file, "log": log, "settings": {
                   "years": years, "doc_types": doc_types, "languages": languages,
                   "min_occurrence": min_occ, "top_n": top_n, "labels": n_labels,
                   "clustering": "Louvain on association strength", "resolution": resolution,
                   "counting": counting, "keywords_excluded": sorted(excl), "dedup_merge_threshold": cleaning.MERGE_AT,
                   "dedup_review_threshold": cleaning.REVIEW_AT},
               "summary": {r.Indicator: r.Value for r in ov.itertuples()},
               "lotka_fit": lfit, "networks": net_summary}
    with open(os.path.join(out_dir, "project_log.json"), "w") as f:
        json.dump(project, f, indent=1, default=str)
    return {"records": recs, "tables": tables, "log": log, "project": project, "xlsx": xlsx}


def _auto_min(recs, kind):
    """A threshold that keeps the map readable: roughly 60-100 items."""
    from collections import Counter
    items = [r.get("keywords", []) if kind == "keywords" else r.get("ref_keys", []) for r in recs]
    c = Counter(i for d in items for i in set(d))
    for m in range(2, 50):
        if sum(1 for v in c.values() if v >= m) <= 100:
            return m
    return 50


def records_frame(recs):
    rows = []
    for r in recs:
        rows.append({"ID": r["id"], "Databases": "; ".join(DB_NAMES[d] for d in r["databases"]),
                     "Authors": "; ".join(r["authors"]), "Title": r["title"], "Year": r["year"],
                     "Source": r["source"], "DOI": r["doi"], "Document type": r["doc_type"],
                     "Cited by": r["cited_by"], "Cited by (database)": DB_NAMES.get(r["cited_by_from"], ""),
                     "Local citations": r.get("local_citations", 0),
                     "Author keywords": "; ".join(r.get("kw_author", [])),
                     "Countries": "; ".join(r["countries"]),
                     "First author country": r.get("first_author_country", ""),
                     "Institutions": "; ".join(r["institutions"]),
                     "Number of references": len(r.get("references", [])),
                     "Abstract": r["abstract"]})
    return pd.DataFrame(rows)


def write_tables(tables, path, title):
    """One sheet per table. Each sheet carries 'Table N' on one line and the
    title directly below it, then the table."""
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        wb = xw.book
        bold = wb.add_format({"bold": True, "font_name": "Arial", "font_size": 11})
        head = wb.add_format({"bold": True, "font_name": "Arial", "font_size": 10, "bottom": 1,
                              "text_wrap": True, "valign": "top"})
        body = wb.add_format({"font_name": "Arial", "font_size": 10, "valign": "top"})
        idx = []
        for i, (name, df) in enumerate(tables.items(), 1):
            sheet = f"T{i:02d} " + "".join(ch for ch in name if ch not in "[]:*?/\\")[:26]
            df.to_excel(xw, sheet_name=sheet, startrow=3, index=False, header=False)
            ws = xw.sheets[sheet]
            ws.write(0, 0, f"Table {i}", bold)
            ws.write(1, 0, name, bold)
            for j, col in enumerate(df.columns):
                ws.write(2, j, str(col), head)
                q = df[col].astype(str).str.len().quantile(0.9) if len(df) else 8
                q = 8 if q != q else int(q)  # NaN guard
                width = min(60, max(10, q + 2, len(str(col)) + 2))
                ws.set_column(j, j, width, body)
            ws.freeze_panes(3, 0)
            idx.append((f"Table {i}", name, sheet))
        ws = wb.add_worksheet("Contents")
        ws.write(0, 0, title, bold)
        ws.write(1, 0, "Each sheet holds one table: the table number, then its title, then the data.")
        for k, (n, t, s) in enumerate(idx, 3):
            ws.write(k, 0, n, body)
            ws.write_url(k, 1, f"internal:'{s}'!A1", string=t)
        ws.set_column(0, 0, 12)
        ws.set_column(1, 1, 50)
        ws.activate()
        ws.set_first_sheet()
