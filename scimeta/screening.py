"""Screening workbook, inter-rater agreement and PRISMA 2020 counts."""
from __future__ import annotations

import json
from collections import Counter

import pandas as pd

YES = {"include", "yes", "y", "maybe"}
TA_REASONS = ["Not on topic", "Wrong study design", "Wrong population or setting", "Not empirical",
              "Not in English", "Conference abstract only", "Other"]
FT_REASONS = ["No correlation matrix or usable effect size", "Wrong study design", "Wrong constructs",
              "Duplicate sample", "Full text not available", "Other"]


def make_screening_sheet(records_xlsx, out_path):
    recs = pd.read_excel(records_xlsx)
    cols = ["ID", "Authors", "Year", "Title", "Source", "DOI", "Abstract"]
    df = recs[cols].copy()
    for c in ["Title/abstract decision", "Title/abstract reason", "Reviewer 2 title/abstract",
              "Full-text file", "Full-text decision", "Full-text reason", "Reviewer 2 full text"]:
        df[c] = ""
    with pd.ExcelWriter(out_path, engine="xlsxwriter") as xw:
        df.to_excel(xw, "Screening", index=False)
        wb, ws = xw.book, xw.sheets["Screening"]
        head = wb.add_format({"bold": True, "font_name": "Arial", "bg_color": "#D9E2F3", "text_wrap": True})
        wrap = wb.add_format({"font_name": "Arial", "font_size": 10, "text_wrap": True, "valign": "top"})
        for j, c in enumerate(df.columns):
            ws.write(0, j, c, head)
        ws.set_column(0, 0, 8)
        ws.set_column(1, 1, 22, wrap)
        ws.set_column(2, 2, 6)
        ws.set_column(3, 3, 50, wrap)
        ws.set_column(4, 5, 20, wrap)
        ws.set_column(6, 6, 60, wrap)
        ws.set_column(7, 13, 18)
        n = len(df) + 1
        dec = {"validate": "list", "source": ["Include", "Exclude", "Maybe"]}
        for c in ("Title/abstract decision", "Reviewer 2 title/abstract"):
            j = df.columns.get_loc(c)
            ws.data_validation(1, j, n, j, dec)
        for c in ("Full-text decision", "Reviewer 2 full text"):
            j = df.columns.get_loc(c)
            ws.data_validation(1, j, n, j, {"validate": "list", "source": ["Include", "Exclude", "Not retrieved"]})
        ws.data_validation(1, df.columns.get_loc("Title/abstract reason"), n, df.columns.get_loc("Title/abstract reason"),
                           {"validate": "list", "source": TA_REASONS, "error_type": "information"})
        ws.data_validation(1, df.columns.get_loc("Full-text reason"), n, df.columns.get_loc("Full-text reason"),
                           {"validate": "list", "source": FT_REASONS, "error_type": "information"})
        ws.freeze_panes(1, 4)
        ws.autofilter(0, 0, n - 1, len(df.columns) - 1)
        r = wb.add_worksheet("Read me")
        for i, t in enumerate([
            "Screen titles and abstracts first: Include, Exclude or Maybe, with a reason for each exclusion.",
            "For every record marked Include or Maybe, put the full-text file name in 'Full-text file' "
            "(or mark the full-text decision 'Not retrieved'), then make the full-text decision with a reason.",
            "A second reviewer can screen blind in the 'Reviewer 2' columns; Cohen's kappa is reported for agreement.",
            "Save the papers you include in one folder. SciMeta reads them from there."]):
            r.write(i, 0, t)
        r.set_column(0, 0, 120)
    return out_path


def cohen_kappa(a, b):
    pairs = [(x, y) for x, y in zip(a, b) if isinstance(x, str) and isinstance(y, str) and x and y]
    if len(pairs) < 2:
        return None, len(pairs)
    norm = lambda v: "include" if v.strip().lower() in YES else v.strip().lower()
    pairs = [(norm(x), norm(y)) for x, y in pairs]
    n = len(pairs)
    po = sum(x == y for x, y in pairs) / n
    ca, cb = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n ** 2
    return (round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0), n


def prisma_counts(project_log_json, screening_xlsx, n_meta=None):
    log = json.load(open(project_log_json))
    sc = pd.read_excel(screening_xlsx, "Screening").fillna("")
    by_db = Counter()
    for f in log["inputs"]:
        by_db[f["Database"]] += f["Records"]
    step = {s["step"]: s["count"] for s in log["log"]}
    dup = step.get("Duplicates removed", 0)
    filt = step.get("Removed by filters (years, document type, language)", 0)
    ta = sc["Title/abstract decision"].str.strip().str.lower()
    screened = int((ta != "").sum())
    ta_excl = int((ta == "exclude").sum())
    sought = sc[ta.isin(["include", "maybe"])]
    ft = sought["Full-text decision"].str.strip().str.lower()
    not_ret = int((ft == "not retrieved").sum() + ((sought["Full-text file"].astype(str).str.strip() == "") & (ft == "")).sum())
    assessed = sought[ft.isin(["include", "exclude"])]
    ft_ex = assessed[assessed["Full-text decision"].str.strip().str.lower() == "exclude"]
    reasons = Counter(r if r else "No reason given" for r in ft_ex["Full-text reason"].astype(str).str.strip())
    included = int((assessed["Full-text decision"].str.strip().str.lower() == "include").sum())
    k_ta = cohen_kappa(list(sc["Title/abstract decision"]), list(sc["Reviewer 2 title/abstract"]))
    k_ft = cohen_kappa(list(sought["Full-text decision"]), list(sought["Reviewer 2 full text"]))
    return {"identified": dict(by_db), "identified_total": int(sum(by_db.values())), "duplicates": int(dup),
            "filtered": int(filt), "screened": screened, "excluded_screening": ta_excl,
            "sought": int(len(sought)), "not_retrieved": not_ret, "assessed": int(len(assessed)),
            "excluded_fulltext": int(len(ft_ex)), "fulltext_reasons": dict(reasons.most_common()),
            "included": included, "in_meta_analysis": n_meta, "kappa_title_abstract": k_ta,
            "kappa_full_text": k_ft,
            "ta_reasons": dict(Counter(r if r else "No reason given" for r in
                                       sc[ta == "exclude"]["Title/abstract reason"].astype(str).str.strip()).most_common())}
