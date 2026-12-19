"""Extraction workbook: write suggested values for a person to check, then read
back only the confirmed values for the meta-analysis."""
from __future__ import annotations

import math
import os
from collections import defaultdict

import pandas as pd

from . import fulltext as F
from . import normalise as N

YES = {"yes", "y", "true", "1", "x", "checked", "ok"}


def load_codebook(path):
    """CSV or Excel with columns: Code, Construct, Aliases (separated by ;), Definition."""
    df = pd.read_excel(path) if path.lower().endswith((".xlsx", ".xls")) else pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    cb = {}
    for _, r in df.iterrows():
        code = str(r["code"]).strip()
        if not code or code.lower() == "nan":
            continue
        cb[code] = {"name": str(r.get("construct", code)).strip(),
                    "aliases": [a.strip() for a in str(r.get("aliases", "")).split(";") if a.strip() and a.strip().lower() != "nan"],
                    "definition": str(r.get("definition", "") or "").replace("nan", "")}
    return cb


def _citation(rec):
    if rec is None:
        return ""
    au = str(rec.get("Authors", "")).split(";")[0].strip()
    sn = au.rsplit(" ", 1)[0].title() if au else "Anon."
    n_au = len(str(rec.get("Authors", "")).split(";"))
    return f"{sn}{' et al.' if n_au > 2 else ''} ({rec.get('Year', '')})"


def build_extraction(papers_dir, codebook, records_xlsx=None, out_path="extraction.xlsx", files=None):
    recs = pd.read_excel(records_xlsx) if records_xlsx else None
    files = files or sorted(f for f in os.listdir(papers_dir) if f.lower().endswith((".pdf", ".docx")))
    studies, variables, cors, problems = [], [], [], []
    for k, fn in enumerate(files, 1):
        path = os.path.join(papers_dir, fn)
        try:
            res = F.extract_paper(path, codebook, recs)
        except Exception as e:  # unreadable file
            problems.append({"File": fn, "Problem": f"Could not read the file: {e}"})
            continue
        rec = None
        if recs is not None and res["record"][0]:
            rec = recs[recs["ID"] == res["record"][0]].iloc[0].to_dict()
        sid = f"S{k:02d}"
        cit = _citation(rec) or os.path.splitext(fn)[0]
        n = res["n"]
        studies.append({"Study ID": sid, "Record ID": res["record"][0] or "", "Matched by": res["record"][1],
                        "Citation": cit, "File": fn,
                        "N (suggested)": n["n"] if n else "", "N page": n["page"] if n else "",
                        "N evidence": n["context"] if n else "No sample size found",
                        "N": n["n"] if n else "", "N checked": "no",
                        "SEM method": res["sem_method"], "Country": res["country"], "Sector": "",
                        "Quality score": "", "Include": "yes" if res["tables"] else "no",
                        "Notes": "" if res["tables"] else "No correlation matrix found: record path "
                                                          "coefficients below or ask the authors for the matrix."})
        if not res["tables"]:
            problems.append({"File": fn, "Problem": "No correlation matrix found"})
        for t in res["tables"][:1]:
            for lab, (code, score) in zip(t["labels"], t["suggested"]):
                variables.append({"Study ID": sid, "Label in paper": lab, "Table page": t["page"],
                                  "Suggested construct": code or "", "Match score": score,
                                  "Construct": code or "", "Checked": "no"})
            p = len(t["labels"])
            for i in range(p):
                for j in range(i):
                    r = t["R"][i][j]
                    if r is None:
                        continue
                    cors.append({"Study ID": sid, "Variable A": t["labels"][i], "Variable B": t["labels"][j],
                                 "r": r, "Page": t["page"], "Note": t["note"], "Checked": "no"})
    cb_rows = [{"Code": c, "Construct": v["name"], "Aliases": "; ".join(v["aliases"]),
                "Definition": v.get("definition", "")} for c, v in codebook.items()]
    write_workbook(out_path, studies, variables, cors, cb_rows, problems)
    return {"studies": studies, "variables": variables, "correlations": cors, "problems": problems}


INSTRUCTIONS = [
    "How to use this workbook",
    "1. Studies: check N against the page and evidence shown, correct it if needed, then set 'N checked' to yes.",
    "   Set 'Include' to no for any study that should not enter the meta-analysis. Add SEM method, country, sector and quality score.",
    "2. Variables: check that each label in the paper maps to the right construct code (see Codebook). Correct the code, then set 'Checked' to yes.",
    "   Two labels mapped to the same construct in one study are averaged, and the report says so.",
    "3. Correlations: compare each value with the table on the page given. Correct any misread value, then set 'Checked' to yes.",
    "4. Paths: for studies with no correlation matrix, record the path coefficients here. They are kept for the record and are not pooled in MASEM.",
    "Only rows marked yes are used. Values suggested by the software and not checked are ignored unless you run with --accept-unchecked, and the report then says so.",
]


def write_workbook(path, studies, variables, cors, codebook_rows, problems):
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        wb = xw.book
        bold = wb.add_format({"bold": True, "font_name": "Arial", "font_size": 11})
        norm = wb.add_format({"font_name": "Arial", "font_size": 10, "text_wrap": True, "valign": "top"})
        sugg = wb.add_format({"font_name": "Arial", "font_size": 10, "bg_color": "#FFF2CC"})
        head = wb.add_format({"bold": True, "font_name": "Arial", "font_size": 10, "bottom": 1, "text_wrap": True,
                              "bg_color": "#D9E2F3"})
        ws = wb.add_worksheet("Read me")
        for i, line in enumerate(INSTRUCTIONS):
            ws.write(i, 0, line, bold if i == 0 else norm)
        ws.set_column(0, 0, 130)
        sheets = [("Studies", pd.DataFrame(studies, columns=list(studies[0].keys()) if studies else ["Study ID"]),
                   {"N checked", "Include"}),
                  ("Variables", pd.DataFrame(variables), {"Checked"}),
                  ("Correlations", pd.DataFrame(cors), {"Checked"}),
                  ("Paths", pd.DataFrame(columns=["Study ID", "Outcome", "Predictor", "Beta", "SE or t", "Checked"]),
                   {"Checked"}),
                  ("Codebook", pd.DataFrame(codebook_rows), set()),
                  ("Problems", pd.DataFrame(problems or [{"File": "", "Problem": "none"}]), set())]
        for name, df, yn in sheets:
            df.to_excel(xw, sheet_name=name, index=False)
            w = xw.sheets[name]
            for j, c in enumerate(df.columns):
                w.write(0, j, c, head)
                width = 14 if len(df) == 0 else min(55, max(10, int(df[c].astype(str).str.len().quantile(0.9)) + 2))
                w.set_column(j, j, max(width, len(str(c)) + 2))
                if c in yn:
                    w.data_validation(1, j, max(len(df), 1) + 300, j, {"validate": "list", "source": ["yes", "no"]})
                if c in ("N", "Construct", "r"):
                    w.conditional_format(1, j, max(len(df), 1), j, {"type": "no_blanks", "format": sugg})
            w.freeze_panes(1, 1)
            w.autofilter(0, 0, max(len(df), 1), max(len(df.columns) - 1, 0))


def _yes(v):
    return str(v).strip().lower() in YES


def read_extraction(path, accept_unchecked=False):
    """Return (entries for MASEM, study info DataFrame, notes)."""
    xl = pd.ExcelFile(path)
    st = pd.read_excel(xl, "Studies")
    va = pd.read_excel(xl, "Variables")
    co = pd.read_excel(xl, "Correlations")
    notes = []
    unchecked = {"N": int((~st["N checked"].map(_yes)).sum()),
                 "variables": int((~va["Checked"].map(_yes)).sum()),
                 "correlations": int((~co["Checked"].map(_yes)).sum())}
    if any(unchecked.values()):
        msg = (f"Unchecked values: {unchecked['N']} sample sizes, {unchecked['variables']} construct mappings, "
               f"{unchecked['correlations']} correlations.")
        if accept_unchecked:
            notes.append(msg + " They were USED because --accept-unchecked was set. Results are provisional "
                               "until every value has been checked against the papers.")
        else:
            notes.append(msg + " They were left out.")
    ok = lambda v: accept_unchecked or _yes(v)
    entries, info = [], []
    for _, s in st.iterrows():
        if not _yes(s["Include"]):
            continue
        n = s["N"]
        if not ok(s["N checked"]) or pd.isna(n):
            continue
        sid = s["Study ID"]
        vmap = {}
        for _, v in va[va["Study ID"] == sid].iterrows():
            if ok(v["Checked"]) and isinstance(v["Construct"], str) and v["Construct"].strip():
                vmap[v["Label in paper"]] = v["Construct"].strip()
        acc = defaultdict(list)
        for _, c in co[co["Study ID"] == sid].iterrows():
            if not ok(c["Checked"]) or pd.isna(c["r"]):
                continue
            a, b = vmap.get(c["Variable A"]), vmap.get(c["Variable B"])
            if not a or not b or a == b:
                continue
            acc[tuple(sorted((a, b)))].append(float(c["r"]))
        if any(len(v) > 1 for v in acc.values()):
            notes.append(f"{sid}: several measures of one construct were averaged.")
        pairs = {k: sum(v) / len(v) for k, v in acc.items()}
        if not pairs:
            continue
        entries.append({"label": s["Citation"] if isinstance(s["Citation"], str) and s["Citation"] else sid,
                        "study_id": sid, "n": int(n), "pairs": pairs})
        info.append({"Study ID": sid, "Citation": s["Citation"], "N": int(n),
                     "SEM method": s.get("SEM method", ""), "Country": s.get("Country", ""),
                     "Sector": s.get("Sector", ""), "Quality score": s.get("Quality score", ""),
                     "Correlations used": len(pairs)})
    # make labels unique (two papers by the same author in one year)
    seen = defaultdict(int)
    for e in entries:
        seen[e["label"]] += 1
    count = defaultdict(int)
    for e in entries:
        if seen[e["label"]] > 1:
            count[e["label"]] += 1
            e["label"] = e["label"].replace(")", f"{chr(96 + count[e['label']])})")
    return entries, pd.DataFrame(info), notes
