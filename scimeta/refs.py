"""Cited references: one key per cited work, and local citation counts."""
from __future__ import annotations

from collections import defaultdict

from . import normalise as N


def _sk(surname, ini, year):
    return f"{surname}|{ini}|{year}"


def build_reference_keys(records):
    """Give every cited reference a key, so the same work cited in different
    formats (Scopus, Web of Science) counts as one node. Returns {key: label}."""
    parsed = []
    dois_by_sk = defaultdict(set)
    for r in records:
        rp = []
        for ref in r.get("references", []):
            sn, ini, yr, doi, label = N.ref_parts(ref)
            if not sn or not yr:
                rp.append(None)
                continue
            sk = _sk(sn, ini, yr)
            if doi:
                dois_by_sk[sk].add(doi)
            rp.append((sk, doi, label, sn, yr))
        parsed.append(rp)
    labels = {}
    label_count = defaultdict(set)
    for r, rp in zip(records, parsed):
        keys = []
        for p in rp:
            if p is None:
                continue
            sk, doi, label, sn, yr = p
            key = f"{sk}|{doi}" if (len(dois_by_sk[sk]) > 1 and doi) else sk
            keys.append(key)
            labels.setdefault(key, label)
            label_count[label].add(key)
        r["ref_keys"] = list(dict.fromkeys(keys))
    # several works by the same surname and year: label them a, b, c
    for label, keys in label_count.items():
        if len(keys) > 1:
            for i, k in enumerate(sorted(keys)):
                labels[k] = label.replace(")", f"{chr(97 + i)})")
    _local_citations(records, dois_by_sk)
    return labels


def _local_citations(records, dois_by_sk):
    """How often each record is cited by the other records in the corpus."""
    by_doi, by_sk = {}, defaultdict(list)
    for r in records:
        r["local_citations"] = 0
        if r["doi"]:
            by_doi[r["doi"]] = r
        if r["authors"] and r["year"]:
            sn, ini = (r["authors"][0].rsplit(" ", 1) + [""])[:2]
            sk = _sk(sn, ini[:1], r["year"])
            by_sk[sk].append(r)
            r["self_key"] = sk if len(dois_by_sk.get(sk, ())) <= 1 or not r["doi"] else f"{sk}|{r['doi']}"
    for r in records:
        hit = set()
        for ref in r.get("references", []):
            sn, ini, yr, doi, _ = N.ref_parts(ref)
            target = by_doi.get(doi) if doi else None
            if target is None and sn and yr:
                cands = by_sk.get(_sk(sn, ini, yr), [])
                target = cands[0] if len(cands) == 1 else None
            if target is not None and target is not r and target["id"] not in hit:
                hit.add(target["id"])
                target["local_citations"] += 1
