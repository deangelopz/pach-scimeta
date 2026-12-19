"""Read PDF and Word papers and suggest values for extraction: sample size,
correlation matrices (with page references), SEM method and country.

Everything found here is a suggestion. The extraction workbook asks a person to
confirm each value before it can enter the meta-analysis.
"""
from __future__ import annotations

import os
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from . import normalise as N

NUM_RE = re.compile(r"^[\(\[]?[−–-]?\s?\d*\.\d+[\)\]]?\**[a-z†‡]?$|^[−–-]?1(\.0+)?$")
DIAG_MARKS = {"—", "–", "-", "1", "1.0", "1.00", "1.000", ""}
DESC_HEADS = {"mean", "m", "sd", "s.d.", "std", "std. dev.", "standard deviation", "α", "alpha",
              "cronbach's α", "cr", "ave", "√ave", "sqrt(ave)", "vif", "rho_a", "skewness", "kurtosis"}


# ----------------------------------------------------------------- reading
def read_document(path):
    """Return {'pages': [text], 'tables': [(page_no, rows)]}."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        import pdfplumber
        pages, tables = [], []
        with pdfplumber.open(path) as pdf:
            for pg in pdf.pages:
                pages.append(pg.extract_text() or "")
                for t in pg.extract_tables() or []:
                    tables.append((pg.page_number, [[N.clean_space(c) for c in row] for row in t]))
                if not pg.extract_tables():
                    try:  # tables printed without rules
                        for t in pg.extract_tables({"vertical_strategy": "text", "horizontal_strategy": "text"}) or []:
                            tables.append((pg.page_number, [[N.clean_space(c) for c in row] for row in t]))
                    except Exception:
                        pass
        return {"pages": pages, "tables": tables}
    if ext == ".docx":
        from docx import Document
        d = Document(path)
        text = "\n".join(p.text for p in d.paragraphs)
        tables = [(1, [[N.clean_space(c.text) for c in row.cells] for row in t.rows]) for t in d.tables]
        return {"pages": [text], "tables": tables}
    if ext in (".txt", ".md"):
        return {"pages": [open(path, encoding="utf-8", errors="replace").read()], "tables": []}
    raise ValueError(f"Unsupported file type: {ext} (use PDF or Word .docx)")


# ------------------------------------------------------------ sample size
N_PATTERNS = [
    (re.compile(r"\b[Nn]\s*=\s*(\d{2,6})\b"), 3),
    (re.compile(r"\b(\d{2,6})\s+(?:usable|valid|useable|complete|completed|returned)\s+"
                r"(?:responses|questionnaires|surveys|cases|respondents)", re.I), 4),
    (re.compile(r"(?:final|effective)\s+sample\s+(?:size\s+)?(?:of|was|is|=)\s+(\d{2,6})", re.I), 4),
    (re.compile(r"sample\s+(?:size\s+)?(?:of|was|is|comprised|consisted of)\s+(\d{2,6})", re.I), 2),
    (re.compile(r"\b(\d{2,6})\s+(?:respondents|participants|professionals|responses)", re.I), 2),
]
NEG_CONTEXT = re.compile(r"distribut|sent|administered|pilot|expert|interview|target|population of|"
                         r"items|hypothes|construct|years", re.I)


def find_sample_size(pages):
    scores = defaultdict(float)
    where = {}
    for pno, text in enumerate(pages, 1):
        for pat, sc in N_PATTERNS:
            for m in pat.finditer(text):
                v = int(m.group(1))
                if v < 20 or v > 200000:
                    continue
                ctx = text[max(0, m.start() - 60): m.end() + 40].replace("\n", " ")
                local = text[max(0, m.start() - 25): m.end() + 5]
                s = sc - (3 if NEG_CONTEXT.search(local) else 0)
                scores[v] += s
                if v not in where or s > where[v][2]:
                    where[v] = (pno, ctx.strip(), s)
    if not scores:
        return None
    best = max(scores, key=lambda v: (scores[v], -v))
    if scores[best] <= 0:
        return None
    return {"n": best, "page": where[best][0], "context": where[best][1], "score": scores[best],
            "alternatives": [v for v in sorted(scores, key=lambda v: -scores[v]) if v != best][:3]}


# ------------------------------------------------------ correlation tables
def _num(s):
    if s is None:
        return None
    t = s.strip().replace("−", "-").replace("–", "-").replace(" ", "")
    t = re.sub(r"[\*†‡a-z]+$", "", t)
    t = t.strip("()[]")
    if t in ("—", "-", ""):
        return "DIAG" if s.strip() in ("—", "–", "-") else None
    try:
        v = float(t)
    except ValueError:
        return None
    return v


def _label(s):
    s = re.sub(r"^\s*\(?\d{1,2}[\.\)]\s*", "", s or "")
    return N.clean_space(s)


def _is_label(s):
    return bool(s) and bool(re.search(r"[A-Za-z]{2,}", s)) and _num(s) is None


def parse_table(rows):
    """Recognise a correlation matrix in a table. Returns dict or None."""
    rows = [r for r in rows if any(c for c in r)]
    if len(rows) < 3:
        return None
    # header: first row whose first cell is not a data label with numbers
    header = rows[0]
    body = [r for r in rows[1:] if _is_label(r[0])]
    p = len(body)
    if p < 3:
        return None
    ncol = max(len(r) for r in rows)
    head = [(header[j] if j < len(header) else "").strip() for j in range(ncol)]
    desc_cols = {j for j, h in enumerate(head) if h.lower().strip(" .") in DESC_HEADS}
    cand = [j for j in range(1, ncol) if j not in desc_cols]
    if len(cand) < p:
        return None
    ccols = cand[-p:]  # the last p non-descriptive columns hold the matrix
    labels = [_label(r[0]) for r in body]
    M = [[None] * p for _ in range(p)]
    diag = []
    for i, r in enumerate(body):
        for k, j in enumerate(ccols):
            v = _num(r[j]) if j < len(r) else None
            if i == k:
                diag.append(v)
            elif isinstance(v, float):
                M[i][k] = v
    lower = sum(1 for i in range(p) for k in range(i) if M[i][k] is not None)
    upper = sum(1 for i in range(p) for k in range(i + 1, p) if M[i][k] is not None)
    need = p * (p - 1) / 2
    tri = "lower" if lower >= upper else "upper"
    filled = max(lower, upper)
    vals = [M[i][k] for i in range(p) for k in range(p) if M[i][k] is not None]
    if filled < 0.8 * need or not vals or max(abs(v) for v in vals) > 1:
        return None
    full = [[1.0 if i == k else None for k in range(p)] for i in range(p)]
    for i in range(p):
        for k in range(p):
            if i == k:
                continue
            v = M[i][k] if (tri == "lower" and k < i) or (tri == "upper" and k > i) else M[k][i]
            full[i][k] = v
    dnum = [d for d in diag if isinstance(d, float)]
    note = ""
    if dnum and all(0.5 < d < 0.999 for d in dnum):
        note = "Diagonal holds square roots of AVE (Fornell-Larcker table); off-diagonal values are construct correlations."
    return {"labels": labels, "R": full, "triangle": tri, "note": note, "filled": filled / need}


def tables_from_text(text):
    """Fallback for tables printed without rules: label followed by numbers, line by line."""
    blocks, cur = [], []
    for line in text.splitlines():
        toks = line.strip().split()
        nums = []
        while toks and (_num(toks[-1]) is not None or toks[-1] in ("—", "–")):
            nums.insert(0, toks.pop())
        label = " ".join(toks)
        last = _num(nums[-1]) if nums else None
        is_row = isinstance(last, float) and abs(last) <= 1 or last == "DIAG"
        if label and re.search(r"[A-Za-z]{2,}", label) and nums and is_row and len(label) < 70:
            cur.append((label, nums))
        else:
            if len(cur) >= 3:
                blocks.append(cur)
            cur = []
    if len(cur) >= 3:
        blocks.append(cur)
    out = []
    for b in blocks:
        p = len(b)
        counts = [len(n) for _, n in b]
        if counts == sorted(counts) and counts[-1] - counts[0] == p - 1:  # lower triangle
            d = counts[0] - 1
            rows = [["Label"] + ["x"] * (d + p)]
            for i, (lab, nums) in enumerate(b):
                rows.append([lab] + nums[:d] + nums[d:] + [""] * (p - i - 1))
            # mark descriptive columns so parse_table skips them
            rows[0] = ["Label"] + ["mean"] * d + [str(k + 1) for k in range(p)]
            out.append(rows)
        elif counts == sorted(counts, reverse=True) and counts[0] - counts[-1] == p - 1:  # upper
            d = counts[-1] - 1
            rows = [["Label"] + ["mean"] * d + [str(k + 1) for k in range(p)]]
            for i, (lab, nums) in enumerate(b):
                rows.append([lab] + nums[:d] + [""] * i + nums[d:])
            out.append(rows)
    return out


def find_correlation_tables(doc):
    found = []
    for pno, rows in doc["tables"]:
        t = parse_table(rows)
        if t:
            t["page"] = pno
            found.append(t)
    if not found:
        for pno, text in enumerate(doc["pages"], 1):
            for rows in tables_from_text(text):
                t = parse_table(rows)
                if t:
                    t["page"] = pno
                    t["note"] = (t["note"] + " Read from the page text (no ruled table found).").strip()
                    found.append(t)
    return found


# ------------------------------------------------------------- other fields
def sem_method(text):
    t = text.lower()
    pls = len(re.findall(r"pls-sem|smartpls|partial least squares|warppls|plsc", t))
    cb = len(re.findall(r"amos|lisrel|mplus|covariance-based|cb-sem|lavaan|eqs\b|maximum likelihood", t))
    if pls > cb:
        return "PLS-SEM"
    if cb > pls:
        return "CB-SEM"
    return ""


def country(text):
    hits = Counter()
    for c in N.COUNTRIES:
        n = len(re.findall(r"\b" + re.escape(c) + r"\b", text))
        if n:
            hits[c] += n
    for alias, c in (("UK", "United Kingdom"), ("USA", "United States"), ("U.S.", "United States")):
        hits[c] += len(re.findall(r"\b" + re.escape(alias) + r"(?![A-Za-z])", text))
    return hits.most_common(1)[0][0] if hits and hits.most_common(1)[0][1] > 0 else ""


def match_record(doc, records):
    """Find the bibliographic record a paper belongs to: DOI first, then title."""
    head = "\n".join(doc["pages"][:2])
    for m in N.DOI_RE.finditer(head):
        d = N.norm_doi(m.group(0))
        hit = records[records["DOI"].fillna("").str.lower() == d]
        if len(hit):
            return hit.iloc[0]["ID"], "DOI"
    first = N.norm_title(" ".join(doc["pages"][0].splitlines()[:6]))
    best, score = None, 0
    for _, r in records.iterrows():
        t = N.norm_title(str(r["Title"]))
        if t and t[:60] in first:
            return r["ID"], "title"
        s = SequenceMatcher(None, t, first[: len(t) + 20]).ratio()
        if s > score:
            best, score = r["ID"], s
    return (best, f"title ({score:.2f})") if score > 0.8 else (None, "")


# ------------------------------------------------------ construct matching
def suggest_construct(label, codebook):
    """codebook: {code: {'name': str, 'aliases': [str]}} -> (code, score)."""
    lab = label.lower()
    abbr = re.findall(r"\(([A-Za-z\-]{2,6})\)", label)
    for a in abbr:
        if a.upper() in codebook:
            return a.upper(), 1.0
    core = N.norm_title(re.sub(r"\(.*?\)", "", lab))
    best, score = None, 0.0
    for code, info in codebook.items():
        for cand in [info["name"]] + info.get("aliases", []) + [code]:
            c = N.norm_title(cand)
            if not c:
                continue
            s = 1.0 if c == core else SequenceMatcher(None, core, c).ratio()
            if c in core.split() or (len(c) > 4 and c in core):
                s = max(s, 0.9)
            if s > score:
                best, score = code, s
    return (best, round(score, 2)) if score >= 0.55 else (None, round(score, 2))


def extract_paper(path, codebook=None, records=None):
    doc = read_document(path)
    text = "\n".join(doc["pages"])
    res = {"file": os.path.basename(path), "pages": len(doc["pages"]), "n": find_sample_size(doc["pages"]),
           "tables": find_correlation_tables(doc), "sem_method": sem_method(text), "country": country(text),
           "record": (None, "")}
    if records is not None:
        res["record"] = match_record(doc, records)
    if codebook:
        for t in res["tables"]:
            t["suggested"] = [suggest_construct(l, codebook) for l in t["labels"]]
    return res
