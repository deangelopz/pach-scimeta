"""Remove duplicates, merge records across databases, normalise keywords and
keep a log of every step so the methods section can report it."""
from __future__ import annotations

from collections import Counter, defaultdict
from difflib import SequenceMatcher

from . import normalise as N

PRIORITY = ["scopus", "wos", "dimensions", "gs"]
MERGE_AT = 0.93       # title similarity at which two records are merged
REVIEW_AT = 0.80      # pairs between REVIEW_AT and MERGE_AT go to a review list


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def title_similarity(a: str, b: str) -> float:
    ta, tb = N.norm_title(a), N.norm_title(b)
    if not ta or not tb:
        return 0.0
    if ta == tb:
        return 1.0
    # a truncated Google Scholar title matches when it is a prefix of the other
    if N.is_truncated(a) or N.is_truncated(b):
        short, long_ = sorted((ta, tb), key=len)
        if len(short) >= 25 and long_.startswith(short.rsplit(" ", 1)[0]):
            return 0.97
    return SequenceMatcher(None, ta, tb).ratio()


def first_surname(rec) -> str:
    return rec["authors"][0].rsplit(" ", 1)[0] if rec["authors"] else ""


def deduplicate(records: list[dict], log: list[dict]):
    n = len(records)
    uf = UnionFind(n)
    reasons = Counter()
    review = []
    # 1. same DOI
    by_doi = defaultdict(list)
    for i, r in enumerate(records):
        if r["doi"]:
            by_doi[r["doi"]].append(i)
    for idx in by_doi.values():
        for j in idx[1:]:
            uf.union(idx[0], j)
            reasons["DOI"] += 1
    # 2. title match within blocks of the same year (and +/- 1 year with a stricter test)
    by_year = defaultdict(list)
    for i, r in enumerate(records):
        by_year[r["year"]].append(i)
    years = sorted(y for y in by_year if y is not None)
    checked = set()
    for y in years + [None]:
        cand = by_year.get(y, [])
        nxt = by_year.get(y + 1, []) if y is not None else []
        pairs = [(a, b) for k, a in enumerate(cand) for b in cand[k + 1:]]
        pairs += [(a, b) for a in cand for b in nxt]
        for a, b in pairs:
            ra, rb = uf.find(a), uf.find(b)
            if ra == rb or (ra, rb) in checked:
                continue
            A, B = records[a], records[b]
            if A["doi"] and B["doi"] and A["doi"] != B["doi"]:
                continue  # two different DOIs are two different papers
            s = title_similarity(A["title"], B["title"])
            if s < REVIEW_AT:
                continue
            same_author = (not first_surname(A) or not first_surname(B) or
                           first_surname(A) == first_surname(B))
            year_gap = (A["year"] or 0) != (B["year"] or 0)
            need = 0.97 if year_gap else MERGE_AT
            if s >= need and same_author:
                uf.union(a, b)
                reasons["Title, year and first author"] += 1
            else:
                review.append((a, b, s, same_author))
            checked.add((ra, rb))
    groups = defaultdict(list)
    for i in range(n):
        groups[uf.find(i)].append(i)
    seen = {}
    for a, b, s, same_author in review:
        key = tuple(sorted((uf.find(a), uf.find(b))))
        if key[0] == key[1]:
            continue
        if key not in seen or s > seen[key]["similarity"]:
            A, B = records[key[0]], records[key[1]]
            seen[key] = {"record_a": f"{A['title']} ({A['year']})",
                         "record_b": f"{B['title']} ({B['year']})",
                         "similarity": round(s, 3), "same_first_author": same_author,
                         "decision": "kept separate (check)"}
    review = sorted(seen.values(), key=lambda d: -d["similarity"])
    merged = [merge_group([records[i] for i in g]) for g in groups.values()]
    merged.sort(key=lambda r: (r["year"] or 0, N.norm_title(r["title"])))
    for k, r in enumerate(merged, 1):
        r["id"] = f"R{k:04d}"
    removed = n - len(merged)
    log.append({"step": "Duplicates removed", "count": removed,
                "detail": "; ".join(f"{k}: {v}" for k, v in reasons.items()) or "none"})
    log.append({"step": "Pairs sent for manual review", "count": len(review),
                "detail": f"title similarity between {REVIEW_AT} and the merge threshold"})
    return merged, review


def merge_group(recs: list[dict]) -> dict:
    recs = sorted(recs, key=lambda r: PRIORITY.index(r["db"]))
    out = {"databases": sorted({r["db"] for r in recs}, key=PRIORITY.index),
           "n_source_records": len(recs)}
    best = recs[0]
    for f in ("title", "year", "source", "doi", "abstract", "doc_type", "language",
              "volume", "issue", "pages", "first_author_country"):
        val = next((r[f] for r in recs if r[f] and not (f == "title" and N.is_truncated(r[f]))), None)
        out[f] = val if val is not None else best[f]
    # list fields: take the richest source, in priority order
    for f in ("authors", "author_full", "affiliations", "institutions", "references"):
        out[f] = next((r[f] for r in recs if r[f]), [])
    out["countries"] = list(dict.fromkeys(c for r in recs for c in r["countries"]))
    out["author_keywords"] = list(dict.fromkeys(k for r in recs for k in r["author_keywords"]))
    out["index_keywords"] = list(dict.fromkeys(k for r in recs for k in r["index_keywords"]))
    for db in PRIORITY:
        out[f"cited_by_{db}"] = next((r["cited_by"] for r in recs if r["db"] == db), None)
    out["cited_by"] = next((r["cited_by"] for r in recs if r["cited_by"] is not None), 0)
    out["cited_by_from"] = next((r["db"] for r in recs if r["cited_by"] is not None), "")
    out["files"] = sorted({r["file"] for r in recs})
    return out


def normalise_keywords(records, thesaurus=None, log=None):
    """Lower-case, British spelling, thesaurus, and merge simple plural forms."""
    thesaurus = {N.norm_keyword(k): N.norm_keyword(v) for k, v in (thesaurus or {}).items()}
    counts = Counter()
    for r in records:
        r["kw_author"] = list(dict.fromkeys(filter(None, (N.norm_keyword(k, thesaurus) for k in r["author_keywords"]))))
        r["kw_index"] = list(dict.fromkeys(filter(None, (N.norm_keyword(k, thesaurus) for k in r["index_keywords"]))))
        counts.update(set(r["kw_author"]) | set(r["kw_index"]))
    plural = {}
    for k in counts:
        if k.endswith("s") and not k.endswith(("ss", "is", "us")) and k[:-1] in counts:
            a, b = k, k[:-1]
            plural[a if counts[a] < counts[b] else b] = b if counts[a] < counts[b] else a
    for r in records:
        r["kw_author"] = list(dict.fromkeys(plural.get(k, k) for k in r["kw_author"]))
        r["kw_index"] = list(dict.fromkeys(plural.get(k, k) for k in r["kw_index"]))
        r["keywords"] = r["kw_author"] or r["kw_index"]
    if log is not None:
        log.append({"step": "Keyword forms merged (spelling, plurals, thesaurus)",
                    "count": len(plural) + len(thesaurus), "detail": ""})
    return records


def filter_records(records, years=None, doc_types=None, languages=None, log=None):
    keep = []
    for r in records:
        if years and r["year"] and not (years[0] <= r["year"] <= years[1]):
            continue
        if doc_types and r["doc_type"] and r["doc_type"].lower() not in {d.lower() for d in doc_types}:
            continue
        if languages and r["language"] and r["language"].lower() not in {x.lower() for x in languages}:
            continue
        keep.append(r)
    if log is not None and len(keep) != len(records):
        log.append({"step": "Removed by filters (years, document type, language)",
                    "count": len(records) - len(keep), "detail": ""})
    return keep


def coverage_report(records) -> list[dict]:
    fields = [("Abstract", "abstract"), ("Author keywords", "kw_author"), ("Cited references", "references"),
              ("Affiliations / countries", "countries"), ("DOI", "doi")]
    out = []
    for label, f in fields:
        have = sum(1 for r in records if r.get(f))
        out.append({"Field": label, "Records with field": have,
                    "Share (%)": round(100 * have / max(1, len(records)), 1)})
    return out
