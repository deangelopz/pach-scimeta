"""Read Scopus, Web of Science, Dimensions and Google Scholar (Publish or Perish)
exports into one common record schema."""
from __future__ import annotations

import csv
import io
import os
import re

import pandas as pd

from . import normalise as N

DB_NAMES = {"scopus": "Scopus", "wos": "Web of Science", "dimensions": "Dimensions",
            "gs": "Google Scholar"}


def empty_record(db: str) -> dict:
    return {"db": db, "db_id": "", "title": "", "year": None, "source": "", "doi": "",
            "authors": [], "author_full": [], "abstract": "", "author_keywords": [],
            "index_keywords": [], "affiliations": [], "countries": [], "first_author_country": "",
            "institutions": [], "cited_by": None, "references": [], "doc_type": "", "language": "",
            "volume": "", "issue": "", "pages": "", "file": ""}


def _int(x):
    try:
        return int(float(str(x).replace(",", "").strip()))
    except (ValueError, TypeError):
        return None


def _uniq(seq):
    return list(dict.fromkeys(x for x in seq if x))


# ------------------------------------------------------------------ detect
def _read_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def _table_from_csv(text):
    lines = text.splitlines()
    start = 0
    # Dimensions puts a one-line note above the header
    if lines and lines[0].lstrip('"').lower().startswith("about the data"):
        start = 1
    body = "\n".join(lines[start:])
    sample = body[:5000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        sep = dialect.delimiter
    except csv.Error:
        sep = ","
    return pd.read_csv(io.StringIO(body), sep=sep, dtype=str, keep_default_na=False,
                       engine="python")


def detect(path: str):
    """Return (db, kind, payload) where payload is text or a DataFrame."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xls", ".xlsx"):
        df = pd.read_excel(path, dtype=str).fillna("")
        return _detect_table(df) + (df,)
    text = _read_text(path)
    head = text.lstrip()[:200]
    if head.startswith(("FN ", "PT ", "VR ")):
        return "wos", "plain", text
    first = text.splitlines()[0] if text else ""
    if "\t" in first and re.search(r"(^|\t)PT(\t|$)", first) and re.search(r"(^|\t)AU(\t|$)", first):
        df = pd.read_csv(io.StringIO(text), sep="\t", dtype=str, keep_default_na=False,
                         quoting=csv.QUOTE_NONE, engine="python")
        return "wos", "tagtable", df
    df = _table_from_csv(text)
    return _detect_table(df) + (df,)


def _detect_table(df):
    cols = {c.strip().lower() for c in df.columns}
    if {"pt", "au", "ti"} <= cols:
        return "wos", "tagtable"
    if "article title" in cols and ("source title" in cols or "publication year" in cols):
        return "wos", "excel"
    if "pubyear" in cols or "publication id" in cols:
        return "dimensions", "table"
    if "gsrank" in cols or ("cites" in cols and "authors" in cols and "source" in cols):
        return "gs", "table"
    if "source title" in cols and ("cited by" in cols or "eid" in cols):
        return "scopus", "table"
    raise ValueError("Could not recognise this file. Expected a Scopus, Web of Science, "
                     "Dimensions or Publish or Perish export. Columns found: " +
                     ", ".join(list(df.columns)[:12]))


# ------------------------------------------------------------------ Scopus
def read_scopus(df) -> list[dict]:
    c = {k.strip().lower(): k for k in df.columns}
    g = lambda row, name: N.clean_space(row.get(c.get(name, ""), "")) if name in c else ""
    out = []
    for _, row in df.iterrows():
        r = empty_record("scopus")
        r["title"] = g(row, "title")
        r["year"] = _int(g(row, "year"))
        r["source"] = g(row, "source title")
        r["doi"] = N.norm_doi(g(row, "doi"))
        au = g(row, "authors")
        sep = ";" if ";" in au else ","
        if sep == "," and re.search(r"\w+ [A-Z]\.", au):
            parts = [p for p in au.split(".,")]
            names = [p.strip() + ("." if not p.strip().endswith(".") else "") for p in parts]
        else:
            names = N.split_list(au, sep)
        if au.strip() == "[No author name available]":
            names = []
        r["authors"] = _uniq(N.parse_author_scopus(a) for a in names)
        r["author_full"] = [re.sub(r"\s*\(\d+\)$", "", x) for x in N.split_list(g(row, "author full names"))]
        r["abstract"] = "" if g(row, "abstract").startswith("[No abstract") else g(row, "abstract")
        r["author_keywords"] = N.split_list(g(row, "author keywords"))
        r["index_keywords"] = N.split_list(g(row, "index keywords"))
        affs = N.split_list(g(row, "affiliations"))
        r["affiliations"] = affs
        r["countries"] = _uniq(N.country_from_affiliation(a) for a in affs)
        awa = N.split_list(g(row, "authors with affiliations"))
        if awa:
            r["first_author_country"] = N.country_from_affiliation(awa[0]) or ""
        elif r["countries"]:
            r["first_author_country"] = r["countries"][0]
        r["institutions"] = _uniq(N.institution_from_affiliation(a) for a in affs)
        r["cited_by"] = _int(g(row, "cited by")) or 0
        r["references"] = N.split_list(g(row, "references"))
        r["doc_type"] = g(row, "document type")
        r["language"] = g(row, "language of original document")
        r["volume"], r["issue"] = g(row, "volume"), g(row, "issue")
        ps, pe = g(row, "page start"), g(row, "page end")
        r["pages"] = f"{ps}-{pe}" if ps and pe else ps
        r["db_id"] = g(row, "eid")
        out.append(r)
    return out


# ------------------------------------------------------------ Web of Science
WOS_MULTI_LIST = {"AU", "AF", "CR", "C1"}


def _wos_plain_records(text):
    recs, cur, tag = [], {}, None
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith("ER"):
            recs.append(cur)
            cur, tag = {}, None
            continue
        if line[:2] in ("FN", "VR", "EF") and not cur:
            continue
        if line[:2].strip() and (len(line) < 3 or line[2] == " "):
            tag = line[:2]
            val = line[3:].strip()
            cur.setdefault(tag, []).append(val)
        elif tag:
            cur[tag].append(line.strip())
    return recs


def _wos_record(d: dict) -> dict:
    def one(t, joiner=" "):
        return N.clean_space(joiner.join(d.get(t, [])))

    r = empty_record("wos")
    r["title"] = one("TI")
    r["year"] = _int(one("PY"))
    r["source"] = one("SO").title()
    r["doi"] = N.norm_doi(one("DI"))
    r["authors"] = _uniq(N.parse_author_comma(a) for a in d.get("AU", []))
    r["author_full"] = d.get("AF", [])
    r["abstract"] = one("AB")
    r["author_keywords"] = N.split_list(one("DE"))
    r["index_keywords"] = N.split_list(one("ID"))
    c1 = d.get("C1", [])
    affs = []
    for line in c1:
        line = re.sub(r"^\[.*?\]\s*", "", line).strip().rstrip(".")
        if line:
            affs.append(line)
    r["affiliations"] = affs
    r["countries"] = _uniq(N.country_from_affiliation(a) for a in affs)
    if affs:
        r["first_author_country"] = N.country_from_affiliation(affs[0]) or ""
    rp = one("RP")
    if rp:
        cc = N.country_from_affiliation(rp.rstrip("."))
        r["first_author_country"] = cc or r["first_author_country"]
    r["institutions"] = _uniq(N.institution_from_affiliation(a) for a in affs)
    r["cited_by"] = _int(one("TC")) or 0
    r["references"] = [N.clean_space(x) for x in d.get("CR", []) if N.clean_space(x)]
    r["doc_type"] = one("DT")
    r["language"] = one("LA")
    r["volume"], r["issue"] = one("VL"), one("IS")
    bp, ep = one("BP"), one("EP")
    r["pages"] = f"{bp}-{ep}" if bp and ep else bp
    r["db_id"] = one("UT")
    return r


def read_wos_plain(text) -> list[dict]:
    return [_wos_record(d) for d in _wos_plain_records(text)]


def read_wos_tagtable(df) -> list[dict]:
    out = []
    for _, row in df.iterrows():
        d = {}
        for col in df.columns:
            v = N.clean_space(row[col])
            if not v:
                continue
            t = col.strip()
            if t in ("AU", "AF", "CR"):
                d[t] = [x.strip() for x in v.split(";") if x.strip()]
            elif t == "C1":
                d[t] = [x.strip() for x in re.split(r";\s*(?=\[)|;\s*(?![^\[]*\])", v) if x.strip()]
            else:
                d[t] = [v]
        out.append(_wos_record(d))
    return out


WOS_EXCEL_MAP = {"authors": "AU", "author full names": "AF", "article title": "TI",
                 "source title": "SO", "publication year": "PY", "doi": "DI", "abstract": "AB",
                 "author keywords": "DE", "keywords plus": "ID", "addresses": "C1",
                 "cited references": "CR", "times cited, wos core": "TC", "document type": "DT",
                 "language": "LA", "volume": "VL", "issue": "IS", "start page": "BP",
                 "end page": "EP", "ut (unique wos id)": "UT", "reprint addresses": "RP"}


def read_wos_excel(df) -> list[dict]:
    ren = {}
    for col in df.columns:
        t = WOS_EXCEL_MAP.get(col.strip().lower())
        if t:
            ren[col] = t
    return read_wos_tagtable(df.rename(columns=ren)[list(ren.values())])


# --------------------------------------------------------------- Dimensions
def read_dimensions(df) -> list[dict]:
    c = {k.strip().lower(): k for k in df.columns}
    g = lambda row, name: N.clean_space(row.get(c[name], "")) if name in c else ""
    out = []
    for _, row in df.iterrows():
        r = empty_record("dimensions")
        r["title"] = g(row, "title")
        r["year"] = _int(g(row, "pubyear"))
        r["source"] = g(row, "source title")
        r["doi"] = N.norm_doi(g(row, "doi"))
        names = N.split_list(g(row, "authors"))
        r["authors"] = _uniq(N.parse_author_comma(a) for a in names)
        r["author_full"] = names
        r["abstract"] = g(row, "abstract")
        kw = g(row, "keywords") or g(row, "author keywords")
        r["author_keywords"] = N.split_list(kw)
        r["index_keywords"] = N.split_list(g(row, "mesh terms"))
        orgs = N.split_list(g(row, "research organizations - standardized"))
        r["institutions"] = orgs
        r["affiliations"] = N.split_list(g(row, "authors affiliations"))
        r["countries"] = _uniq(N.country_from_text(x) for x in N.split_list(g(row, "country of research organization")))
        r["first_author_country"] = r["countries"][0] if r["countries"] else ""
        r["cited_by"] = _int(g(row, "times cited")) or 0
        refs = g(row, "cited references")
        if refs:
            r["references"] = [N.clean_space(x) for x in re.split(r";\s*(?=\[)", refs) if N.clean_space(x)]
        r["doc_type"] = g(row, "publication type")
        r["volume"], r["issue"], r["pages"] = g(row, "volume"), g(row, "issue"), g(row, "pagination")
        r["db_id"] = g(row, "publication id")
        out.append(r)
    return out


# ------------------------------------------- Google Scholar (Publish or Perish)
def read_pop(df) -> list[dict]:
    c = {k.strip().lower(): k for k in df.columns}
    g = lambda row, name: N.clean_space(row.get(c[name], "")) if name in c else ""
    out = []
    for _, row in df.iterrows():
        r = empty_record("gs")
        r["title"] = g(row, "title")
        r["year"] = _int(g(row, "year"))
        r["source"] = g(row, "source")
        r["doi"] = N.norm_doi(g(row, "doi"))
        names = [x for x in N.split_list(g(row, "authors"), ",") if x.strip("…. ")]
        r["authors"] = _uniq(N.parse_author_initials_first(a) for a in names)
        r["author_full"] = names
        r["abstract"] = g(row, "abstract")
        r["cited_by"] = _int(g(row, "cites")) or 0
        r["doc_type"] = g(row, "type")
        r["db_id"] = "GS" + g(row, "gsrank")
        out.append(r)
    return out


def read_file(path: str) -> tuple[str, list[dict]]:
    db, kind, payload = detect(path)
    if db == "scopus":
        recs = read_scopus(payload)
    elif db == "wos":
        recs = {"plain": read_wos_plain, "tagtable": read_wos_tagtable,
                "excel": read_wos_excel}[kind](payload)
    elif db == "dimensions":
        recs = read_dimensions(payload)
    else:
        recs = read_pop(payload)
    for r in recs:
        r["file"] = os.path.basename(path)
    return db, recs
