"""Project workbook: the review's title, authors, aim, objectives, questions,
search strategy, eligibility criteria, quality checklist and hypotheses."""
from __future__ import annotations

import pandas as pd

ANALYSES = ["Performance analysis", "Science mapping", "Pooled correlations", "MASEM", "Research gaps"]

REVIEW_FIELDS = [
    ("Title", "", "Full title of the review"),
    ("Running title", "", "Short title (under 50 characters)"),
    ("Review type", "Scientometric review with systematic review and MASEM", ""),
    ("Topic", "", "The topic in a few words, used in the text, e.g. 'BIM adoption'"),
    ("Constructs phrase", "", "How the constructs are named together in prose, e.g. 'the drivers of BIM adoption'"),
    ("Framework", "CIMO", "CIMO, PICO, PEO or SPIDER"),
    ("Framework: Context / Population", "", ""),
    ("Framework: Intervention / Exposure", "", ""),
    ("Framework: Mechanism / Comparison", "", ""),
    ("Framework: Outcome", "", ""),
    ("Aim", "", "One sentence"),
    ("Background (optional)", "", "A paragraph of your own for the introduction; left as a marked placeholder if empty"),
    ("Protocol registration", "", "e.g. OSF registration DOI, or leave empty"),
    ("Keywords", "", "Separated by semicolons"),
    ("Journal style", "Elsevier", "Elsevier, Emerald, Taylor & Francis, Springer, Wiley or Thesis"),
    ("Abstract style", "structured", "structured or unstructured"),
    ("Abstract word limit", 250, ""),
    ("Spelling", "British", "British or American"),
    ("Language filter", "English", ""),
    ("Years searched", "", "e.g. 2010-2025"),
    ("Date of search", "", "e.g. 15 December 2026"),
    ("Reviewers", 2, "Number of people who screened"),
    ("Funding", "", "Leave empty for 'This research received no external funding.'"),
    ("Conflict of interest", "", "Leave empty for 'The authors declare no conflict of interest.'"),
]


def make_template(path):
    review = pd.DataFrame([{"Field": f, "Value": v, "Guidance": g} for f, v, g in REVIEW_FIELDS])
    authors = pd.DataFrame([{"Name": "", "Qualifications": "", "Department": "", "Institution": "",
                             "City and country": "", "Email": "", "ORCID": "", "Corresponding": "yes"}])
    objectives = pd.DataFrame([{"No.": i + 1, "Objective": "", "Research question": "", "Linked analysis": a}
                               for i, a in enumerate(ANALYSES)])
    search = pd.DataFrame([{"Database": d, "Search string": "", "Fields searched": f, "Date searched": "",
                            "Filters": ""} for d, f in (("Scopus", "TITLE-ABS-KEY"), ("Web of Science", "Topic (TS)"),
                                                        ("Dimensions", "Title and abstract"),
                                                        ("Google Scholar (Publish or Perish)", "Title words"))])
    elig = pd.DataFrame([{"Type": "Inclusion", "Criterion": "", "Reason": ""},
                         {"Type": "Exclusion", "Criterion": "", "Reason": ""}])
    quality = pd.DataFrame([{"Item": "Q1", "Question": "Is the sampling frame and method described?", "Scoring": "0 = no, 1 = partly, 2 = yes"},
                            {"Item": "Q2", "Question": "Is the sample size adequate for the SEM method used?", "Scoring": "0-2"},
                            {"Item": "Q3", "Question": "Are reliability and validity of the measures reported?", "Scoring": "0-2"},
                            {"Item": "Q4", "Question": "Is common method bias addressed?", "Scoring": "0-2"},
                            {"Item": "Q5", "Question": "Is the full correlation matrix reported?", "Scoring": "0-2"}])
    hyp = pd.DataFrame([{"Code": "H1", "Path": "", "Statement": ""}])
    with pd.ExcelWriter(path, engine="xlsxwriter") as xw:
        for name, df in (("Review", review), ("Authors", authors), ("Objectives", objectives),
                         ("Search", search), ("Eligibility", elig), ("Quality", quality), ("Hypotheses", hyp)):
            df.to_excel(xw, sheet_name=name, index=False)
            ws = xw.sheets[name]
            fmt = xw.book.add_format({"text_wrap": True, "valign": "top", "font_name": "Arial", "font_size": 10})
            for j, c in enumerate(df.columns):
                ws.set_column(j, j, 60 if c in ("Value", "Objective", "Research question", "Search string",
                                                "Criterion", "Statement", "Question") else 22, fmt)
        ws = xw.sheets["Objectives"]
        ws.data_validation(1, 3, 50, 3, {"validate": "list", "source": ANALYSES})
    return path


def load(path):
    xl = pd.ExcelFile(path)
    rv = pd.read_excel(xl, "Review").fillna("")
    review = {r.Field: r.Value for r in rv.itertuples()}
    get = lambda s: pd.read_excel(xl, s).fillna("") if s in xl.sheet_names else pd.DataFrame()
    proj = {"review": review, "authors": get("Authors"), "objectives": get("Objectives"), "search": get("Search"),
            "eligibility": get("Eligibility"), "quality": get("Quality"), "hypotheses": get("Hypotheses")}
    obj = proj["objectives"]
    if len(obj):
        obj = obj[obj["Objective"].astype(str).str.strip() != ""]
        proj["objectives"] = obj.reset_index(drop=True)
    return proj
