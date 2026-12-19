"""Act as the reviewer on SYNTHETIC data: compare every suggested value with the
known truth, correct it if wrong, and mark it checked. Also fill a screening sheet.
Prints how many suggestions needed correcting (the extraction accuracy)."""
import json, sys, random
import pandas as pd
sys.path.insert(0, ".")
from scimeta import screening

ext, papers_dir, cleaned, scr_out = sys.argv[1:5]
truth = {t["file"]: t for t in json.load(open(f"{papers_dir}/SYNTHETIC_papers_truth.json"))}
xl = pd.ExcelFile(ext)
sheets = {s: pd.read_excel(xl, s) for s in xl.sheet_names}
st, va, co = sheets["Studies"], sheets["Variables"], sheets["Correlations"]
fixes = {"N": 0, "construct": 0, "r": 0}
fmap = dict(zip(st["Study ID"], st["File"]))
for i, s in st.iterrows():
    t = truth[s["File"]]
    if s["N"] != t["n"]:
        st.at[i, "N"] = t["n"]; fixes["N"] += 1
    st.at[i, "N checked"] = "yes"
    st.at[i, "SEM method"] = t["method"]
for i, v in va.iterrows():
    t = truth[fmap[v["Study ID"]]]
    want = t["constructs"][t["labels"].index(v["Label in paper"])]
    if v["Construct"] != want:
        va.at[i, "Construct"] = want; fixes["construct"] += 1
    va.at[i, "Checked"] = "yes"
for i, c in co.iterrows():
    t = truth[fmap[c["Study ID"]]]
    a = t["constructs"][t["labels"].index(c["Variable A"])]
    b = t["constructs"][t["labels"].index(c["Variable B"])]
    want = t["pairs"].get(f"{a}|{b}", t["pairs"].get(f"{b}|{a}"))
    if abs(c["r"] - want) > 1e-9:
        co.at[i, "r"] = want; fixes["r"] += 1
    co.at[i, "Checked"] = "yes"
with pd.ExcelWriter(ext, engine="openpyxl") as xw:
    for name, df in sheets.items():
        df.to_excel(xw, sheet_name=name, index=False)
print(f"Reviewer corrections needed: {fixes} (out of {len(st)} N, {len(va)} mappings, {len(co)} r)")

# screening: the 19 papers plus a realistic set of exclusions
screening.make_screening_sheet(cleaned, scr_out)
sc = pd.read_excel(scr_out, "Screening")
rng = random.Random(5)
included = {t["record_id"]: f for f, t in truth.items()}
for col in ["Title/abstract decision", "Title/abstract reason", "Reviewer 2 title/abstract", "Full-text file",
            "Full-text decision", "Full-text reason", "Reviewer 2 full text"]:
    sc[col] = sc[col].astype(object)
for i, r in sc.iterrows():
    if r["ID"] in included:
        sc.at[i, "Title/abstract decision"] = "Include"
        sc.at[i, "Reviewer 2 title/abstract"] = "Include"
        sc.at[i, "Full-text file"] = included[r["ID"]]
        sc.at[i, "Full-text decision"] = "Include"
        sc.at[i, "Reviewer 2 full text"] = "Include"
    elif "BIM adoption" in str(r["Title"]):
        sc.at[i, "Title/abstract decision"] = "Include"
        sc.at[i, "Reviewer 2 title/abstract"] = rng.choice(["Include"] * 9 + ["Exclude"])
        if rng.random() < 0.15:
            sc.at[i, "Full-text decision"] = "Not retrieved"
        else:
            sc.at[i, "Full-text file"] = "on file"
            sc.at[i, "Full-text decision"] = "Exclude"
            sc.at[i, "Full-text reason"] = rng.choice(["No correlation matrix or usable effect size"] * 3 +
                                                      ["Wrong constructs", "Duplicate sample"])
    else:
        sc.at[i, "Title/abstract decision"] = "Exclude"
        sc.at[i, "Title/abstract reason"] = rng.choice(["Not on topic"] * 4 + ["Wrong study design"])
        sc.at[i, "Reviewer 2 title/abstract"] = rng.choice(["Exclude"] * 19 + ["Include"])
with pd.ExcelWriter(scr_out, engine="openpyxl") as xw:
    sc.to_excel(xw, sheet_name="Screening", index=False)
print("Screening sheet filled:", scr_out)
