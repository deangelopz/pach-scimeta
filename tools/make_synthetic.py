"""Generate a SYNTHETIC test corpus in the four export formats.

The records are invented. They exist only to test the importers,
de-duplication and analyses against a known ground truth. Never use them
in a real review.

Usage: python tools/make_synthetic.py OUT_DIR
"""
from __future__ import annotations

import csv
import json
import os
import random
import sys

R = random.Random(2026)
N_PAPERS = 260
YEARS = list(range(2010, 2026))

COUNTRIES = {
    "China": ["Tongji University, Shanghai", "Tsinghua University, Beijing"],
    "United States": ["Purdue University, West Lafayette", "Georgia Institute of Technology, Atlanta"],
    "United Kingdom": ["University of Reading, Reading", "Loughborough University, Loughborough"],
    "Australia": ["University of New South Wales, Sydney", "Curtin University, Perth"],
    "Hong Kong": ["The Hong Kong Polytechnic University, Hung Hom"],
    "Malaysia": ["Universiti Teknologi Malaysia, Johor Bahru", "Universiti Malaya, Kuala Lumpur"],
    "Nigeria": ["University of Jos, Jos", "University of Lagos, Lagos", "Ahmadu Bello University, Zaria"],
    "South Africa": ["University of Johannesburg, Johannesburg", "University of Pretoria, Pretoria"],
    "South Korea": ["Yonsei University, Seoul"],
    "Iran": ["University of Tehran, Tehran"],
    "Ghana": ["Kwame Nkrumah University of Science and Technology, Kumasi"],
    "India": ["Indian Institute of Technology Madras, Chennai"],
    "Saudi Arabia": ["King Fahd University of Petroleum and Minerals, Dhahran"],
    "Germany": ["Technical University of Munich, Munich"],
    "Canada": ["University of Alberta, Edmonton"],
}
COUNTRY_W = [22, 16, 14, 10, 7, 7, 6, 5, 4, 4, 3, 3, 3, 2, 2]

SURNAMES = """Adeyemi Afolabi Ahmed Ali Anderson Babatunde Bello Chan Chen Cheng Choi Danjuma Davies Dlamini
Edwards Eze Fang Garba Gupta Hamid Hassan Ibrahim Ismail Jackson Johnson Kim Lee Li Lin Liu Mensah Mohammed
Musa Nguyen Nkosi Obi Okafor Oladipo Owusu Park Patel Rahman Rezaei Roberts Shah Smith Sun Tan Taylor Thomas
Wang Williams Wong Wu Xu Yang Yusuf Zakka Zhang Zhao Zhou Bauer Fischer Martin Brown Wilson Ahmadi Karimi Osei
Boateng Ogunleye Abubakar Lawal Mahmoud Rossi Silva Kumar Singh Tanaka Sato Lim Goh Teo Ng Ho Lam""".split()
GIVEN = """James Mary Wei Li Ahmed Fatima John Grace Chen Yusuf Amina David Sarah Jun Hui Musa Ngozi Kwame Ama
Peter Paul Tunde Bola Ravi Priya Hamid Reza Sipho Thabo Emeka Chidi Aisha Ibrahim Kofi Efua Lars Anna Ming""".split()

JOURNALS = [
    ("Automation in Construction", "AUTOMAT CONSTR", 18),
    ("Engineering, Construction and Architectural Management", "ENG CONSTR ARCHIT MA", 14),
    ("Journal of Construction Engineering and Management", "J CONSTR ENG M", 12),
    ("Construction Management and Economics", "CONSTR MANAG ECON", 9),
    ("Buildings", "BUILDINGS-BASEL", 8),
    ("Sustainability", "SUSTAINABILITY-BASEL", 7),
    ("International Journal of Construction Management", "INT J CONSTR MANAG", 6),
    ("Journal of Management in Engineering", "J MANAGE ENG", 5),
    ("Built Environment Project and Asset Management", "BUILT ENVIRON PROJ A", 3),
    ("Smart and Sustainable Built Environment", "SMART SUST BUILT ENV", 3),
    ("Journal of Engineering, Design and Technology", "J ENG DES TECHNOL", 2),
    ("Construction Innovation", "CONSTR INNOV-ENGL", 2),
    ("Journal of Construction Technology and Management", "J CONSTR TECHNOL MAN", 1),
]

THEMES = {
    "bim": (["building information modelling", "BIM adoption", "technology acceptance model",
             "UTAUT", "top management support", "perceived usefulness"],
            "BIM adoption", 1.0),
    "dt": (["digital twin", "internet of things", "smart construction", "artificial intelligence",
            "machine learning"], "digital twin implementation", 0.0),
    "safety": (["construction safety", "safety climate", "safety behaviour", "accident prevention"],
               "safety climate", 1.0),
    "sust": (["sustainability", "green building", "life cycle assessment", "circular economy"],
             "green building practice", 1.0),
}
METHOD_KW = ["structural equation modelling", "PLS-SEM", "questionnaire survey", "meta-analysis"]
CONTEXTS = ["developing countries", "Nigeria", "Malaysia", "public projects", "small contractors",
            "the UK construction industry", "Chinese contractors", "infrastructure projects",
            "housing projects", "Ghana", "Australia", "megaprojects"]
OPENERS = ["Determinants of", "Drivers of", "Barriers to", "Modelling", "Examining",
           "Critical success factors for", "An empirical study of", "Antecedents of",
           "The role of trust in", "Assessing"]

CLASSICS = []
for i, (au, yr, ti, so) in enumerate([
    ("Davis", 1989, "Perceived usefulness, perceived ease of use, and user acceptance of information technology", "MIS Quarterly"),
    ("Venkatesh", 2003, "User acceptance of information technology: toward a unified view", "MIS Quarterly"),
    ("Hair", 2017, "A primer on partial least squares structural equation modeling", "Sage"),
    ("Fornell", 1981, "Evaluating structural equation models with unobservable variables and measurement error", "Journal of Marketing Research"),
    ("Succar", 2009, "Building information modelling framework: a research and delivery foundation", "Automation in Construction"),
    ("Eastman", 2011, "BIM handbook", "Wiley"),
    ("Zohar", 1980, "Safety climate in industrial organizations", "Journal of Applied Psychology"),
    ("Grieves", 2017, "Digital twin: mitigating unpredictable, undesirable emergent behavior", "Springer"),
    ("Kirkpatrick", 2015, "Digital twins in construction", "Automation in Construction"),
    ("Henseler", 2015, "A new criterion for assessing discriminant validity", "Journal of the Academy of Marketing Science"),
    ("Cheung", 2005, "Meta-analytic structural equation modeling: a two-stage approach", "Psychological Methods"),
    ("Kibert", 2016, "Sustainable construction: green building design and delivery", "Wiley"),
    ("Hinze", 2013, "Leading indicators of construction safety performance", "Safety Science"),
    ("Volk", 2014, "Building information modeling for existing buildings", "Automation in Construction"),
    ("Ajzen", 1991, "The theory of planned behavior", "Organizational Behavior and Human Decision Processes"),
    ("Podsakoff", 2003, "Common method biases in behavioral research", "Journal of Applied Psychology"),
    ("Bryde", 2013, "The project benefits of building information modelling", "International Journal of Project Management"),
    ("Sacks", 2010, "Interaction of lean and building information modeling in construction", "Journal of Construction Engineering and Management"),
    ("Darko", 2017, "Drivers for implementing green building technologies", "Building and Environment"),
    ("Kline", 2015, "Principles and practice of structural equation modeling", "Guilford Press"),
]):
    CLASSICS.append({"key": f"C{i}", "au": au, "ini": R.choice("ABCDEFGHJKLMRS"), "year": yr,
                     "title": ti, "source": so, "doi": f"10.9999/classic.{i:03d}"})
CLASSIC_THEME = {0: "bim", 1: "bim", 4: "bim", 5: "bim", 13: "bim", 16: "bim", 17: "bim",
                 6: "safety", 12: "safety", 7: "dt", 8: "dt", 11: "sust", 18: "sust"}


def weighted(items, weights):
    return R.choices(items, weights=weights, k=1)[0]


def make_authors():
    pool = []
    used = set()
    while len(pool) < 380:
        s = R.choice(SURNAMES)
        g1 = R.choice(GIVEN)
        g2 = R.choice(GIVEN) if R.random() < 0.4 else ""
        key = (s, g1[0] + (g2[0] if g2 else ""))
        if key in used:
            continue
        used.add(key)
        c = weighted(list(COUNTRIES), COUNTRY_W)
        inst = R.choice(COUNTRIES[c])
        pool.append({"surname": s, "given": (g1 + (" " + g2 if g2 else "")), "country": c,
                     "inst": inst, "prod": R.paretovariate(1.6)})
    return pool


def year_counts():
    w = [1.24 ** (y - 2010) for y in YEARS]
    tot = sum(w)
    counts = [max(2, round(N_PAPERS * x / tot)) for x in w]
    counts[-1] += N_PAPERS - sum(counts)
    return dict(zip(YEARS, counts))


def initials(given):
    return "".join(p[0] for p in given.split())


def main(out):
    os.makedirs(out, exist_ok=True)
    authors = make_authors()
    prod = [a["prod"] for a in authors]
    papers = []
    yc = year_counts()
    titles = set()
    idx = 0
    for y in YEARS:
        for _ in range(yc[y]):
            th_w = {"bim": 4, "dt": 0.2 if y < 2018 else 3.5, "safety": 2.5, "sust": 2.5}
            th = weighted(list(th_w), list(th_w.values()))
            kws, phrase, _ = THEMES[th]
            while True:
                t = f"{R.choice(OPENERS)} {phrase} in {R.choice(CONTEXTS)}"
                if R.random() < 0.6:
                    t += ": " + R.choice(["a structural equation modelling approach", "a PLS-SEM analysis",
                                          "evidence from a questionnaire survey", "a mixed-methods study",
                                          "a systematic review", "an empirical investigation"])
                if t.lower() not in titles:
                    titles.add(t.lower())
                    break
            na = R.choice([1, 2, 2, 3, 3, 3, 4, 4, 5])
            aus = []
            while len(aus) < na:
                a = R.choices(range(len(authors)), weights=prod, k=1)[0]
                if a not in aus:
                    aus.append(a)
            jn = weighted(JOURNALS, [j[2] for j in JOURNALS])
            k_auth = R.sample(kws, k=R.randint(2, 4)) + R.sample(METHOD_KW[:3], k=R.randint(0, 2))
            if R.random() < 0.15:
                other = R.choice([t2 for t2 in THEMES if t2 != th and not (t2 == "dt" and y < 2018)])
                k_auth.append(R.choice(THEMES[other][0]))
            k_auth.append("construction industry")
            age = 2026 - y
            cites = int(R.gammavariate(1.2, 4.0) * age ** 0.9)
            papers.append({
                "uid": f"P{idx:04d}", "year": y, "title": t, "theme": th, "authors": aus,
                "journal": jn[0], "jabbr": jn[1], "kw": list(dict.fromkeys(k_auth)),
                "doi": None if R.random() < 0.06 else f"10.9998/synth.{y}.{idx:05d}",
                "cites": cites, "vol": y - 2000 + R.randint(0, 3), "issue": R.randint(1, 12),
                "p1": R.randint(1, 900),
            })
            idx += 1
    # references: classics + earlier corpus papers (preferential attachment)
    for p in papers:
        refs = []
        theme_classics = [i for i, th in CLASSIC_THEME.items() if th == p["theme"]]
        refs += [("C", i) for i in R.sample(theme_classics, k=min(len(theme_classics), R.randint(1, 3)))]
        refs += [("C", i) for i in R.sample([2, 3, 9, 14, 15, 19], k=R.randint(1, 3))]
        if p["theme"] != "bim" and R.random() < 0.3:
            refs.append(("C", 10))
        earlier = [q for q in papers if q["year"] < p["year"]]
        if earlier:
            w = [(q["cites"] + 1) * (3 if q["theme"] == p["theme"] else 0.3) for q in earlier]
            k = min(len(earlier), R.randint(3, 12))
            chosen = set()
            while len(chosen) < k:
                chosen.add(R.choices(range(len(earlier)), weights=w, k=1)[0])
            refs += [("P", earlier[i]["uid"]) for i in sorted(chosen)]
        p["refs"] = refs
    # which databases hold each paper
    for p in papers:
        dbs = set()
        if R.random() < 0.72:
            dbs.add("scopus")
        if R.random() < 0.55:
            dbs.add("wos")
        if R.random() < 0.45:
            dbs.add("dimensions")
        if R.random() < 0.40:
            dbs.add("gs")
        if not dbs:
            dbs.add(R.choice(["scopus", "gs"]))
        p["dbs"] = sorted(dbs)
    byuid = {p["uid"]: p for p in papers}

    def au_scopus(a):
        return f"{a['surname']} {'.'.join(initials(a['given']))}."

    def ref_scopus(ref):
        kind, k = ref
        if kind == "C":
            c = CLASSICS[k]
            return f"{c['au']}, {c['ini']}., {c['title']} ({c['year']}) {c['source']}"
        q = byuid[k]
        names = ", ".join(au_scopus(authors[a]) for a in q["authors"][:3])
        s = f"{names}, {q['title']} ({q['year']}) {q['journal']}, {q['vol']} ({q['issue']}), pp. {q['p1']}-{q['p1']+14}"
        if q["doi"]:
            s += f". Cited {q['cites']} times. https://doi.org/{q['doi']}"
        return s

    def ref_wos(ref):
        kind, k = ref
        if kind == "C":
            c = CLASSICS[k]
            return f"{c['au']} {c['ini']}, {c['year']}, {c['source'].upper()[:20]}, DOI {c['doi']}"
        q = byuid[k]
        a = authors[q["authors"][0]]
        s = f"{a['surname']} {initials(a['given'])}, {q['year']}, {q['jabbr']}, V{q['vol']}, P{q['p1']}"
        if q["doi"]:
            s += f", DOI {q['doi']}"
        return s

    def affil(a):
        return f"{a['inst']}, {a['country']}"

    # ---------------- Scopus CSV
    sc_cols = ["Authors", "Author full names", "Title", "Year", "Source title", "Volume", "Issue",
               "Page start", "Page end", "Cited by", "DOI", "Affiliations", "Authors with affiliations",
               "Abstract", "Author Keywords", "Index Keywords", "References", "Language of Original Document",
               "Document Type", "Source", "EID"]
    rows = []
    for p in papers:
        if "scopus" not in p["dbs"]:
            continue
        aus = [authors[a] for a in p["authors"]]
        title = p["title"]
        rows.append({
            "Authors": "; ".join(au_scopus(a) for a in aus),
            "Author full names": "; ".join(f"{a['surname']}, {a['given']} ({57000000000 + i})" for i, a in enumerate(aus)),
            "Title": title, "Year": p["year"], "Source title": p["journal"], "Volume": p["vol"],
            "Issue": p["issue"], "Page start": p["p1"], "Page end": p["p1"] + 14,
            "Cited by": p["cites"], "DOI": p["doi"] or "",
            "Affiliations": "; ".join(dict.fromkeys(affil(a) for a in aus)),
            "Authors with affiliations": "; ".join(f"{au_scopus(a)}, {affil(a)}" for a in aus),
            "Abstract": f"This study investigates {THEMES[p['theme']][1]}. Data were analysed with structural equation modelling.",
            "Author Keywords": "; ".join(p["kw"]),
            "Index Keywords": "; ".join(k.title() for k in p["kw"][:2]) + "; Construction Industry; Surveys",
            "References": "; ".join(ref_scopus(r) for r in p["refs"]),
            "Language of Original Document": "English", "Document Type": "Article",
            "Source": "Scopus", "EID": f"2-s2.0-85{p['uid'][1:]}0000",
        })
    # five exact duplicate rows (repeated batch export)
    rows += [dict(r) for r in R.sample(rows, 5)]
    with open(os.path.join(out, "SYNTHETIC_scopus.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=sc_cols)
        w.writeheader()
        w.writerows(rows)

    # ---------------- Web of Science plain text
    lines = ["FN Clarivate Analytics Web of Science", "VR 1.0"]
    for p in papers:
        if "wos" not in p["dbs"]:
            continue
        aus = [authors[a] for a in p["authors"]]
        title = p["title"].replace("modelling", "modeling") if R.random() < 0.5 else p["title"]
        lines.append("PT J")
        lines.append("AU " + f"{aus[0]['surname']}, {initials(aus[0]['given'])}")
        lines += [f"   {a['surname']}, {initials(a['given'])}" for a in aus[1:]]
        lines.append("AF " + f"{aus[0]['surname']}, {aus[0]['given']}")
        lines += [f"   {a['surname']}, {a['given']}" for a in aus[1:]]
        lines.append(f"TI {title}")
        lines.append(f"SO {p['journal'].upper()}")
        lines.append("LA English")
        lines.append("DT Article")
        lines.append("DE " + "; ".join(p["kw"]))
        lines.append("ID " + "; ".join(k.upper() for k in p["kw"][:2]) + "; PERFORMANCE; MODEL")
        lines.append(f"AB This study investigates {THEMES[p['theme']][1]}.")
        c1 = [f"[{a['surname']}, {a['given']}] {a['inst']}, {('Peoples R China' if a['country']=='China' else 'England' if a['country']=='United Kingdom' else 'USA' if a['country']=='United States' else a['country'])}." for a in aus]
        lines.append("C1 " + c1[0])
        lines += ["   " + c for c in c1[1:]]
        crs = [ref_wos(r) for r in p["refs"]]
        lines.append("CR " + crs[0])
        lines += ["   " + c for c in crs[1:]]
        lines.append(f"NR {len(crs)}")
        lines.append(f"TC {int(p['cites'] * 0.85)}")
        lines.append(f"Z9 {int(p['cites'] * 0.9)}")
        lines.append(f"J9 {p['jabbr']}")
        lines.append(f"PY {p['year']}")
        lines.append(f"VL {p['vol']}")
        lines.append(f"IS {p['issue']}")
        lines.append(f"BP {p['p1']}")
        if p["doi"]:
            lines.append(f"DI {p['doi'].upper() if R.random() < 0.3 else p['doi']}")
        lines.append(f"UT WOS:000{p['uid'][1:]}00001")
        lines.append("ER")
        lines.append("")
    lines.append("EF")
    with open(os.path.join(out, "SYNTHETIC_wos_savedrecs.txt"), "w", encoding="utf-8-sig") as f:
        f.write("\n".join(lines))

    # ---------------- Dimensions CSV (standard export, no references)
    dm_cols = ["Rank", "Publication ID", "DOI", "Title", "Abstract", "Source title", "PubYear",
               "Volume", "Issue", "Pagination", "Authors", "Authors Affiliations",
               "Research Organizations - standardized", "Country of Research organization",
               "Times cited", "Publication Type"]
    with open(os.path.join(out, "SYNTHETIC_dimensions.csv"), "w", newline="", encoding="utf-8") as f:
        f.write('"About the data: Exported on Dec 19, 2026. Criteria: SYNTHETIC test data."\n')
        w = csv.DictWriter(f, fieldnames=dm_cols)
        w.writeheader()
        r = 1
        for p in papers:
            if "dimensions" not in p["dbs"]:
                continue
            aus = [authors[a] for a in p["authors"]]
            w.writerow({
                "Rank": r, "Publication ID": f"pub.10{p['uid'][1:]}", "DOI": p["doi"] or "",
                "Title": p["title"], "Abstract": f"This study investigates {THEMES[p['theme']][1]}.",
                "Source title": p["journal"], "PubYear": p["year"], "Volume": p["vol"], "Issue": p["issue"],
                "Pagination": f"{p['p1']}-{p['p1']+14}",
                "Authors": "; ".join(f"{a['surname']}, {a['given']}" for a in aus),
                "Authors Affiliations": "; ".join(f"{a['surname']}, {a['given']} ({a['inst'].split(',')[0]})" for a in aus),
                "Research Organizations - standardized": "; ".join(dict.fromkeys(a["inst"].split(",")[0] for a in aus)),
                "Country of Research organization": "; ".join(dict.fromkeys(a["country"] for a in aus)),
                "Times cited": int(p["cites"] * 1.1), "Publication Type": "article",
            })
            r += 1

    def _gsdoi(p):
        keep = bool(p["doi"]) and R.random() < 0.6
        p["gs_doi_kept"] = keep
        return p["doi"] if keep else ""

    # ---------------- Google Scholar via Publish or Perish
    pop_cols = ["Cites", "Authors", "Title", "Year", "Source", "Publisher", "ArticleURL", "GSRank",
                "QueryDate", "Type", "DOI", "ECC", "CitesPerYear", "AuthorCount", "Age", "Abstract"]
    with open(os.path.join(out, "SYNTHETIC_scholar_pop.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=pop_cols)
        w.writeheader()
        for rnk, p in enumerate([p for p in papers if "gs" in p["dbs"]], 1):
            aus = [authors[a] for a in p["authors"]]
            au = ", ".join(f"{initials(a['given'])} {a['surname']}" for a in aus[:4])
            if len(aus) > 4:
                au += ", …"
            title = p["title"]
            if len(title) > 70 and R.random() < 0.25:
                title = title[:68].rstrip() + "…"
            w.writerow({
                "Cites": int(p["cites"] * 1.4), "Authors": au, "Title": title, "Year": p["year"],
                "Source": p["journal"], "Publisher": "Elsevier", "ArticleURL": "", "GSRank": rnk,
                "QueryDate": "2026-12-19", "Type": "", "DOI": _gsdoi(p),
                "ECC": int(p["cites"] * 1.4), "CitesPerYear": round(p["cites"] * 1.4 / max(1, 2026 - p["year"]), 2),
                "AuthorCount": len(aus), "Age": 2026 - p["year"],
                "Abstract": f"This study investigates {THEMES[p['theme']][1]}…",
            })

    # ---------------- ground truth
    from collections import Counter
    truth = {
        "unique_records": len(papers),
        "per_year": {str(y): yc[y] for y in YEARS},
        "per_db": {db: sum(1 for p in papers if db in p["dbs"]) for db in ["scopus", "wos", "dimensions", "gs"]},
        "scopus_rows_incl_dupes": len(rows),
        "author_papers": dict(Counter(
            f"{authors[a]['surname'].upper()} {initials(authors[a]['given'])}" for p in papers for a in p["authors"]
        ).most_common(15)),
        "source_papers": dict(Counter(p["journal"] for p in papers).most_common(10)),
        "keyword_papers": dict(Counter(k.lower() for p in papers for k in p["kw"]).most_common(20)),
        "first_author_country": dict(Counter(authors[p["authors"][0]]["country"] for p in papers).most_common()),
        "papers_without_doi": sum(1 for p in papers if not p["doi"]),
        # what the exports can actually show (Google Scholar has no keywords or
        # affiliations; Publish or Perish often drops the DOI; Dimensions lists
        # countries without saying which is the first author's)
        "doi_visible_missing": sum(1 for p in papers if not p["doi"] or
                                   (set(p["dbs"]) == {"gs"} and not p.get("gs_doi_kept"))),
        "keyword_papers_visible": dict(Counter(k.lower() for p in papers if set(p["dbs"]) & {"scopus", "wos"}
                                               for k in p["kw"]).most_common(20)),
        "first_author_country_visible": dict(Counter(authors[p["authors"][0]]["country"] for p in papers
                                                     if set(p["dbs"]) & {"scopus", "wos"}).most_common()),
    }
    with open(os.path.join(out, "SYNTHETIC_ground_truth.json"), "w") as f:
        json.dump(truth, f, indent=1)
    print(json.dumps({k: truth[k] for k in ("unique_records", "per_db", "scopus_rows_incl_dupes", "papers_without_doi")}))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "test_data")
