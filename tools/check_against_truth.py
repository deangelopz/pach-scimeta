"""Independent check: compare SciMeta output with the synthetic ground truth."""
import json, sys
import pandas as pd

out, truth_path = sys.argv[1], sys.argv[2]
t = json.load(open(truth_path))
recs = pd.read_excel(f"{out}/cleaned_records.xlsx")
ok = True
def check(name, got, want):
    global ok
    good = got == want
    ok &= good
    print(f"{'PASS' if good else 'FAIL'}  {name}: got {got}, expected {want}")

check("unique records", len(recs), t["unique_records"])
per_year = recs["Year"].value_counts().sort_index()
check("documents per year", {str(k): int(v) for k, v in per_year.items()}, t["per_year"])
for db, label in [("scopus","Scopus"),("wos","Web of Science"),("dimensions","Dimensions"),("gs","Google Scholar")]:
    check(f"records found in {label}", int(recs["Databases"].str.contains(label).sum()), t["per_db"][db])
src = recs["Source"].str.lower().value_counts()
for s, n in list(t["source_papers"].items())[:5]:
    check(f"documents in '{s}'", int(src.get(s.lower(), 0)), n)
au = recs["Authors"].str.split("; ").explode().value_counts()
for a, n in list(t["author_papers"].items())[:8]:
    check(f"documents by {a}", int(au.get(a, 0)), n)
kw = recs["Author keywords"].fillna("").str.split("; ").explode().value_counts()
for k, n in list(t["keyword_papers_visible"].items())[:8]:
    check(f"keyword '{k}'", int(kw.get(k.lower().replace("modeling","modelling"), 0)), n)
sw = recs[recs["Databases"].str.contains("Scopus|Web of Science")]
fc = sw["First author country"].value_counts()
for c, n in list(t["first_author_country_visible"].items())[:6]:
    check(f"first-author country {c}", int(fc.get(c, 0)), n)
check("records without DOI (as exported)", int(recs["DOI"].isna().sum()), t["doi_visible_missing"])
print("\nALL CHECKS PASSED" if ok else "\nSOME CHECKS FAILED")
