"""Check the Word manuscript against the analysis tables: every key number in the
prose, and every value in the main results tables, must match."""
import json, re, sys
import pandas as pd
from docx import Document
sys.path.insert(0, ".")
from scimeta.report import read_tables, r2s

docx, sci, met = sys.argv[1:4]
doc = Document(docx)
text = "\n".join(p.text for p in doc.paragraphs)
facts = json.load(open(docx.replace(".docx", "_facts.json")))["facts"]
st = read_tables(f"{sci}/scientometric_tables.xlsx")
mt = read_tables(f"{met}/meta_analysis_tables.xlsx")
ok = True
def chk(name, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {name} {detail}")

ov = st["Main information"].set_index("Indicator")["Value"]
fit = mt["MASEM stage 2 - fit"].iloc[0]
expect = {"identified": f"{int(st['Files imported']['Records'].sum()):,}", "n_docs": f"{int(ov['Documents']):,}",
          "cagr": f"{float(ov['Annual growth rate (%)']):.1f}",
          "dup": f"{int(st['Cleaning log'].set_index('step').loc['Duplicates removed', 'count']):,}",
          "k_meta": str(len(mt["Studies included"])),
          "N_meta": f"{int(mt['MASEM stage 1 - homogeneity']['Total N'].iloc[0]):,}",
          "chi2": f"{fit['chi2']:.2f}", "rmsea": f"{fit['RMSEA']:.3f}", "cfi": f"{fit['CFI']:.3f}", "srmr": f"{fit['SRMR']:.3f}"}
for e in mt["MASEM stage 2 - estimates"].itertuples():
    if e.Type == "Path":
        o, p = [x.strip() for x in e.Parameter.split("<-")]
        expect[f"beta_{p}_{o}"] = r2s(e.Estimate)
for k, v in expect.items():
    chk(f"'{k}' in the text equals the tables", facts.get(k) == v and v in text, f"(text {facts.get(k)}, table {v})")

# results tables in the document against the analysis tables
def doc_table(title):
    paras = doc.paragraphs
    body = doc.element.body
    found = False
    for el in body.iterchildren():
        if el.tag.endswith("}p") and "".join(t.text or "" for t in el.iter() if t.tag.endswith("}t")) == title:
            found = True
            continue
        if found and el.tag.endswith("}tbl"):
            from docx.table import Table
            t = Table(el, doc)
            return [[c.text for c in r.cells] for r in t.rows]
    return None
pt = doc_table("Path coefficients of the structural model (TSSEM stage 2)")
est = [e for e in mt["MASEM stage 2 - estimates"].itertuples() if e.Type == "Path"]
chk("path table matches stage 2 estimates", pt and all(row[2] == r2s(e.Estimate) for row, e in zip(pt[1:], est)))
pc = doc_table("Pooled correlations (random effects, REML)")
uni = mt["Pooled correlations (univariate)"]
uni = uni[uni["k"] >= 2]
chk("pooled correlation table matches", pc and all(row[3] == r2s(u) and row[1] == str(int(k))
                                                for row, u, k in zip(pc[1:], uni["Pooled r"], uni["k"])))
mi = doc_table("Main information about the data set")
chk("main information table matches", mi and all(row[1] == (f"{v:.2f}" if isinstance(v, float) else str(v))
                                                 for row, v in zip(mi[1:], st["Main information"]["Value"])))
# table labels: 'Table N' on its own line, the title directly below
paras = [p.text for p in doc.paragraphs]
labels = [i for i, t in enumerate(paras) if re.fullmatch(r"Table \d+", t)]
chk("every table is labelled 'Table N' with the title on the next line",
    len(labels) == len(doc.tables) and all(paras[i + 1].strip() for i in labels), f"({len(labels)} tables)")
nums = [int(paras[i].split()[1]) for i in labels]
chk("tables numbered in order", nums == list(range(1, len(nums) + 1)))
figs = [t for t in paras if re.match(r"Figure \d+\. ", t)]
chk("figures numbered in order", [int(re.match(r"Figure (\d+)", f).group(1)) for f in figs] == list(range(1, len(figs) + 1)),
    f"({len(figs)} figures)")
body = "\n".join(paras[:paras.index("References")])
refs = paras[paras.index("References") + 1:]
missing, n_cit = [], 0
for grp in re.findall(r"\(([^()]*?\d{4}[a-z]?)\)", body):
    for item in grp.split(";"):
        m = re.match(r"(.+?),?\s+(\d{4})$", item.strip())
        if not m:
            continue
        n_cit += 1
        sn = m.group(1).replace("van ", "").split()[0].strip(",&")
        if not any(r.lstrip("*").replace("van ", "").startswith(sn) and m.group(2) in r for r in refs):
            missing.append(item.strip())
chk("every in-text citation is in the reference list", not missing, f"({n_cit} citations; missing: {missing[:3]})")
print("ALL REPORT CHECKS PASSED" if ok else "SOME REPORT CHECKS FAILED")
