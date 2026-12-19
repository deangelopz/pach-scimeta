"""End-to-end check of extraction and MASEM on the SYNTHETIC papers."""
import json, sys, os, shutil
import numpy as np
sys.path.insert(0, ".")
from scimeta import masem as M, extraction, pipeline_meta

papers, records = sys.argv[1], sys.argv[2]
tmp = "_check_s2"
shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
cb = extraction.load_codebook(f"{papers}/SYNTHETIC_codebook.csv")
res = extraction.build_extraction(papers, cb, records, f"{tmp}/extraction.xlsx")
truth = {t["file"]: t for t in json.load(open(f"{papers}/SYNTHETIC_papers_truth.json"))}
ok = True
def chk(name, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {name} {detail}")
st = {s["Study ID"]: s for s in res["studies"]}
chk("sample sizes found", all(s["N"] == truth[s["File"]]["n"] for s in res["studies"]), f"({len(st)} papers)")
chk("papers linked to their records", all(s["Record ID"] == truth[s["File"]]["record_id"] for s in res["studies"]))
good = 0
for v in res["variables"]:
    t = truth[st[v["Study ID"]]["File"]]
    good += v["Construct"] == t["constructs"][t["labels"].index(v["Label in paper"])]
chk("construct labels mapped", good == len(res["variables"]), f"({good}/{len(res['variables'])})")
good = 0
for c in res["correlations"]:
    t = truth[st[c["Study ID"]]["File"]]
    a = t["constructs"][t["labels"].index(c["Variable A"])]; b = t["constructs"][t["labels"].index(c["Variable B"])]
    good += abs(c["r"] - t["pairs"].get(f"{a}|{b}", t["pairs"].get(f"{b}|{a}"))) < 1e-9
chk("correlations read", good == len(res["correlations"]), f"({good}/{len(res['correlations'])})")
chk("paper without a matrix is flagged", any("No correlation matrix" in p["Problem"] for p in res["problems"]))
# unchecked values are refused by default
entries, _, notes = extraction.read_extraction(f"{tmp}/extraction.xlsx")
chk("unchecked values are not used", len(entries) == 0, f"({notes[0][:60]}...)")
# MASEM from the workbook equals MASEM computed straight from the truth file
r = pipeline_meta.run_meta(f"{tmp}/extraction.xlsx", f"{papers}/SYNTHETIC_model.txt", f"{tmp}/out",
                           accept_unchecked=True)
V = ["PU", "TMS", "TR", "INT", "ADO"]
ent = [{"label": t["file"], "n": t["n"], "pairs": {tuple(sorted(k.split("|"))): v for k, v in t["pairs"].items()}}
       for t in truth.values() if t["pairs"]]
s1 = M.stage1(M.build_studies(ent, V), V, "REM")
s2 = M.stage2(s1, M.parse_model(open(f"{papers}/SYNTHETIC_model.txt").read(), V))
a = np.array([e["Estimate"] for e in r["stage2"].estimates]); b = np.array([e["Estimate"] for e in s2.estimates])
chk("workbook route gives the same MASEM as the true values", np.allclose(a, b, atol=1e-6))
true = {"PU <- TMS": .45, "TR <- TMS": .40, "INT <- PU": .35, "INT <- TR": .30, "ADO <- INT": .55}
cov = [e["CI lower"] <= true[e["Parameter"]] <= e["CI upper"] for e in r["stage2"].estimates if e["Parameter"] in true]
chk("population paths inside the 95% CIs", sum(cov) >= 4, f"({sum(cov)}/5)")
chk("correct model is not rejected", r["stage2"].p > 0.05, f"(p = {r['stage2'].p:.3f})")
shutil.rmtree(tmp)
print("ALL SESSION 2 CHECKS PASSED" if ok else "SOME SESSION 2 CHECKS FAILED")
