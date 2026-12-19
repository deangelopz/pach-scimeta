"""Generate SYNTHETIC full-text papers (PDF and Word) with known correlation
matrices, for testing extraction and MASEM. The papers are invented and must
never be used in a real review.

Usage: python tools/make_synthetic_papers.py CLEANED_RECORDS.xlsx OUT_DIR
"""
import json
import os
import random
import sys

import numpy as np
import pandas as pd
from docx import Document
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scimeta import masem as M  # noqa: E402

R = random.Random(11)
rng = np.random.default_rng(11)
CODES = ["TMS", "PU", "TR", "INT", "ADO"]
LABELS = {
    "TMS": ["Top management support", "Management commitment", "Top management support (TMS)"],
    "PU": ["Perceived usefulness", "Usefulness", "Perceived usefulness (PU)"],
    "TR": ["Trust", "Inter-organisational trust", "Trust in partners"],
    "INT": ["Behavioural intention", "Intention to adopt BIM", "Adoption intention"],
    "ADO": ["BIM adoption", "Actual use", "BIM implementation"],
}
MODEL = M.parse_model("PU ~ TMS\nTR ~ TMS\nINT ~ PU + TR\nADO ~ INT", CODES)
THETA = np.array([.45, .40, .35, .30, .55])
RPOP = M._implied(THETA, MODEL)[0]


def study_matrix(n, present):
    while True:
        Ri = M.unvech_off(M.vech_off(RPOP) + rng.normal(0, 0.05, 10), 5)
        if np.linalg.eigvalsh(Ri).min() > 0.05:
            break
    X = rng.multivariate_normal(np.zeros(5), Ri, size=n)
    S = np.corrcoef(X.T)
    idx = [CODES.index(c) for c in present]
    return np.round(S[np.ix_(idx, idx)], 2)


def fmt(x):
    s = f"{x:.2f}"
    return s.replace("0.", ".") if R.random() < 0.6 else s


def table_rows(kind, labels, Rm):
    p = len(labels)
    if kind == "lower_desc":
        head = ["Construct", "Mean", "SD"] + [str(i + 1) for i in range(p)]
        rows = [head]
        for i in range(p):
            row = [f"{i + 1}. {labels[i]}", f"{R.uniform(3.1, 4.3):.2f}", f"{R.uniform(.6, 1.1):.2f}"]
            row += [fmt(Rm[i, j]) for j in range(i)] + ["1"] + [""] * (p - i - 1)
            rows.append(row)
    elif kind == "fornell":
        head = ["Construct"] + [l.split("(")[0].strip()[:14] for l in labels]
        rows = [head]
        for i in range(p):
            row = [labels[i]] + [fmt(Rm[i, j]) for j in range(i)] + [f"{R.uniform(.74, .88):.3f}"] + [""] * (p - i - 1)
            rows.append(row)
    else:  # upper triangle
        head = ["Variable"] + [str(i + 1) for i in range(p)]
        rows = [head]
        for i in range(p):
            row = [f"{i + 1}. {labels[i]}"] + [""] * i + ["1.00"] + [fmt(Rm[i, j]) for j in range(i + 1, p)]
            rows.append(row)
    return rows


def main(records_xlsx, out):
    os.makedirs(out, exist_ok=True)
    recs = pd.read_excel(records_xlsx)
    pool = recs[recs["Title"].str.contains("BIM adoption") & recs["DOI"].notna()].sample(19, random_state=3)
    truth = []
    for k, (_, rec) in enumerate(pool.iterrows()):
        n = R.randint(140, 480)
        present = [c for c in CODES if not (c in ("TR", "TMS") and R.random() < 0.2)]
        Rm = study_matrix(n, present)
        labels = [R.choice(LABELS[c]) for c in present]
        kind = ["lower_desc", "fornell", "upper"][k % 3]
        method = R.choice(["PLS-SEM using SmartPLS 4", "covariance-based SEM in AMOS 26"])
        country = R.choice(["Nigeria", "Malaysia", "Ghana", "the United Kingdom", "China", "Australia"])
        distributed = n + R.randint(60, 200)
        no_matrix = k == 7
        text_method = (f"Questionnaires were distributed to {distributed} construction professionals in {country}. "
                       f"After screening, {n} usable responses remained (N = {n}), a response rate of "
                       f"{100 * n / distributed:.1f}%. A pilot with 12 experts refined the items. "
                       f"The model was estimated with {method}.")
        abstract = (f"This study examines {rec['Title'].lower()}. Survey data from {n} respondents were analysed. "
                    "Results show that top management support shapes perceived usefulness and trust, "
                    "which drive the intention to adopt BIM.")
        fn = f"SYNTHETIC_study_{k + 1:02d}" + (".docx" if k % 5 == 4 else ".pdf")
        rows = table_rows(kind, labels, Rm)
        title = rec["Title"]
        authors = str(rec["Authors"]).replace(";", ",").title()
        doi = rec["DOI"]
        if fn.endswith(".pdf"):
            st = getSampleStyleSheet()
            doc = SimpleDocTemplate(os.path.join(out, fn), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm)
            flow = [Paragraph("SYNTHETIC TEST PAPER - NOT A REAL STUDY", st["Normal"]),
                    Paragraph(title, st["Title"]), Paragraph(authors, st["Normal"]),
                    Paragraph(f"https://doi.org/{doi}", st["Normal"]), Spacer(1, 6 * mm),
                    Paragraph("Abstract", st["Heading2"]), Paragraph(abstract, st["Normal"]),
                    Paragraph("3. Research method", st["Heading2"]), Paragraph(text_method, st["Normal"]),
                    PageBreak(), Paragraph("4. Results", st["Heading2"])]
            if no_matrix:
                flow.append(Paragraph("Table 4. Structural model results", st["Normal"]))
                t = Table([["Path", "Beta", "t", "Supported"], ["TMS -> PU", "0.43", "7.21", "Yes"],
                           ["PU -> INT", "0.31", "4.02", "Yes"], ["INT -> ADO", "0.52", "9.88", "Yes"]])
            else:
                flow.append(Paragraph("Table 3. " + ("Discriminant validity (Fornell-Larcker criterion)" if kind == "fornell"
                                                     else "Means, standard deviations and correlations"), st["Normal"]))
                t = Table(rows)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                                   ("FONTSIZE", (0, 0), (-1, -1), 8)]))
            flow.append(t)
            flow.append(Spacer(1, 4 * mm))
            flow.append(Paragraph("Note: all correlations above .12 are significant at p < .05. N = " + str(n) + ".",
                                  st["Normal"]))
            doc.build(flow)
        else:
            d = Document()
            d.add_paragraph("SYNTHETIC TEST PAPER - NOT A REAL STUDY")
            d.add_heading(title, 0)
            d.add_paragraph(authors)
            d.add_paragraph(f"https://doi.org/{doi}")
            d.add_heading("Abstract", 1)
            d.add_paragraph(abstract)
            d.add_heading("3. Research method", 1)
            d.add_paragraph(text_method)
            d.add_heading("4. Results", 1)
            d.add_paragraph("Table 3. Means, standard deviations and correlations")
            tb = d.add_table(rows=len(rows), cols=len(rows[0]))
            for i, row in enumerate(rows):
                for j, v in enumerate(row):
                    tb.cell(i, j).text = v
            d.save(os.path.join(out, fn))
        pairs = {} if no_matrix else {f"{present[i]}|{present[j]}": float(Rm[i, j])
                                      for i in range(len(present)) for j in range(i)}
        truth.append({"file": fn, "record_id": rec["ID"], "doi": doi, "n": n, "constructs": present,
                      "labels": labels, "table": "path coefficients only" if no_matrix else kind,
                      "pairs": pairs, "method": "PLS-SEM" if "PLS" in method else "CB-SEM", "country": country})
    with open(os.path.join(out, "SYNTHETIC_papers_truth.json"), "w") as f:
        json.dump(truth, f, indent=1)
    print(f"{len(truth)} papers written to {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
