"""Rule-based research gaps. Every gap points to evidence in the project: a
theme's position on the thematic map, a count, an empty or thin correlation
cell, a heterogeneity value or an untested moderator."""
from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

REGIONS = {
    "Africa": "Algeria Angola Benin Botswana Burkina Faso Burundi Cameroon Cape Verde|Central African Republic|Chad|"
              "Comoros|Congo|Cote d'Ivoire|Democratic Republic of the Congo|Djibouti|Egypt|Equatorial Guinea|Eritrea|"
              "Eswatini|Ethiopia|Gabon|Gambia|Ghana|Guinea|Kenya|Lesotho|Liberia|Libya|Madagascar|Malawi|Mali|"
              "Mauritania|Mauritius|Morocco|Mozambique|Namibia|Niger|Nigeria|Rwanda|Senegal|Seychelles|Sierra Leone|"
              "Somalia|South Africa|South Sudan|Sudan|Tanzania|Togo|Tunisia|Uganda|Zambia|Zimbabwe",
    "Latin America": "Argentina|Bolivia|Brazil|Chile|Colombia|Costa Rica|Cuba|Dominican Republic|Ecuador|"
                     "El Salvador|Guatemala|Haiti|Honduras|Jamaica|Mexico|Nicaragua|Panama|Paraguay|Peru|Uruguay|Venezuela",
}


def _region_sets():
    out = {}
    for reg, s in REGIONS.items():
        parts = s.replace(" Cape Verde", "|Cape Verde").replace("Algeria Angola Benin Botswana Burkina Faso Burundi Cameroon",
                                                                 "Algeria|Angola|Benin|Botswana|Burkina Faso|Burundi|Cameroon")
        out[reg] = {p.strip() for p in parts.split("|") if p.strip()}
    return out


def lc(s):
    """Lower-case a construct name for use mid-sentence, keeping acronyms (BIM, PLS-SEM)."""
    s = str(s)
    return s if len(s) > 1 and s[:2].isupper() else s[:1].lower() + s[1:]


def theme(t):
    parts = [p for p in str(t).split(", ") if p]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def identify(sciento_tables, meta_log=None, studies_info=None, records=None, names=None):
    """Return a ranked DataFrame of gaps."""
    names = names or {}
    nm = lambda c: lc(names.get(c, c))
    gaps = []

    # 1. thematic: emerging/declining and niche themes
    tm = sciento_tables.get("Thematic map")
    if tm is not None and len(tm):
        for _, r in tm.iterrows():
            if r["Quadrant"] == "Emerging or declining themes":
                gaps.append(dict(type="Thematic", priority=3, evidence=(
                    f"The cluster of {theme(r['Theme'])} lies in the emerging or declining quadrant (Callon centrality "
                    f"{r['Callon centrality']:.2f}, density {r['Callon density']:.2f}; {int(r['Occurrences'])} keyword occurrences)."),
                    gap=f"The theme formed by {theme(r['Theme'])} is weakly developed and loosely tied to the main body of work.",
                    question=f"How does {r['Theme'].split(', ')[0]} connect with the field's motor themes, and is the theme growing or fading?"))
            elif r["Quadrant"] == "Niche themes":
                gaps.append(dict(type="Thematic", priority=2, evidence=(
                    f"The cluster of {theme(r['Theme'])} is a niche theme: well developed internally (density "
                    f"{r['Callon density']:.2f}) but with low centrality ({r['Callon centrality']:.2f})."),
                    gap=f"Work on {theme(r['Theme'])} is well developed but isolated from the rest of the field.",
                    question=f"What would linking {r['Theme'].split(', ')[0]} to the field's basic themes add to theory and practice?"))

    # 2. rising keywords (share of occurrences in the last three years)
    if records is not None and len(records):
        yrs = records["Year"].dropna()
        last = int(yrs.max())
        kw = records[["Year", "Author keywords"]].dropna()
        recent, older = Counter(), Counter()
        for _, r in kw.iterrows():
            for k in str(r["Author keywords"]).split("; "):
                (recent if r["Year"] >= last - 2 else older)[k] += 1
        n_recent = (records["Year"] >= last - 2).sum()
        n_old = (records["Year"] < last - 2).sum()
        rising = []
        for k, c in recent.items():
            if c >= 5:
                share_new = c / max(1, n_recent)
                share_old = older.get(k, 0) / max(1, n_old)
                if share_new >= 2 * share_old and share_new - share_old >= 0.05:
                    rising.append((share_new - share_old, k, share_new, share_old))
        for diff, k, sn, so in sorted(rising, reverse=True)[:3]:
            gaps.append(dict(type="Thematic", priority=2, evidence=(
                f"'{k}' appears in {sn:.0%} of documents from {last - 2} to {last}, against {so:.0%} before."),
                gap=f"Interest in {k} is rising quickly, but the evidence base is still recent and small.",
                question=f"What are the conditions under which {k} delivers measurable benefits, and for whom?"))

    # 3. geographic: regions with little or no output
    cp = sciento_tables.get("Country production")
    if cp is not None and len(cp):
        total = int(cp.iloc[:, 1].sum())
        regs = _region_sets()
        for reg, members in regs.items():
            n = int(cp[cp["Country"].isin(members)].iloc[:, 1].sum())
            share = n / max(1, total)
            if share < 0.10:
                top = ", ".join(cp[cp["Country"].isin(members)]["Country"].head(3)) or "no country"
                ev = (f"No document in the set has an author based in {reg} (0 of {total} country affiliations)."
                      if n == 0 else
                      f"{reg} accounts for {n} of {total} country affiliations ({share:.1%}), mainly from {top}.")
                gaps.append(dict(type="Geographic", priority=3 if share < 0.05 else 2, evidence=ev,
                    gap=f"Evidence from {reg} is scarce, so findings may not transfer to its construction markets.",
                    question=f"Do the relationships found here hold for contractors and clients in {reg}?"))

    # 4. relational, inconsistency and model gaps from the meta-analysis
    if meta_log:
        for r in meta_log.get("univariate", []):
            a, b = nm(r["Variable A"]), nm(r["Variable B"])
            k = r.get("k", 0)
            if k < 3:
                gaps.append(dict(type="Relational", priority=3, evidence=(
                    f"Only {k} {'study reports' if k == 1 else 'studies report'} the correlation between {a} and {b}."),
                    gap=f"The link between {a} and {b} has hardly been measured.",
                    question=f"How strongly are {a} and {b} related, and does the relationship vary by context?"))
                continue
            i2 = r.get("I2 (%)", 0)
            pil, piu = r.get("PI lower", 0), r.get("PI upper", 0)
            if i2 >= 75 or (pil < 0 < piu):
                gaps.append(dict(type="Inconsistency", priority=3 if (pil < 0 < piu) else 2, evidence=(
                    f"Pooled r = {r['Pooled r']:.2f} for {a} and {b}, but I² = {i2:.1f}% and the 95% prediction "
                    f"interval runs from {pil:.2f} to {piu:.2f} (k = {k})."),
                    gap=f"The strength of the {a}–{b} relationship differs widely between studies"
                        + (", and in some settings it may even reverse." if pil < 0 < piu else "."),
                    question=f"Which project, firm or country characteristics explain the variation in the {a}–{b} relationship?"))
        s2 = meta_log.get("stage2")
        if s2:
            for e in s2["estimates"]:
                if e["Type"] == "Path" and e["p"] >= 0.05:
                    o, p = [nm(x.strip()) for x in e["Parameter"].split("<-")]
                    gaps.append(dict(type="Model", priority=2, evidence=(
                        f"The path from {p} to {o} is not significant in the pooled model "
                        f"(β = {e['Estimate']:.2f}, 95% CI [{e['CI lower']:.2f}, {e['CI upper']:.2f}])."),
                        gap=f"The proposed effect of {p} on {o} is not supported by the pooled evidence.",
                        question=f"Is the effect of {p} on {o} conditional on a moderator, or mediated by another construct?"))
            for c, r2 in s2.get("r2", {}).items():
                if r2 < 0.30:
                    gaps.append(dict(type="Model", priority=1, evidence=(
                        f"The model explains {r2:.0%} of the variance in {nm(c)} (R² = {r2:.2f})."),
                        gap=f"Most of the variation in {nm(c)} is left unexplained by the constructs studied so far.",
                        question=f"Which further antecedents of {nm(c)} should be measured alongside those in the model?"))

    # 5. contextual and methodological gaps from the coded studies
    if studies_info is not None and len(studies_info):
        k = len(studies_info)
        for col in ("Sector", "Country", "SEM method"):
            if col not in studies_info:
                continue
            vals = studies_info[col].fillna("").astype(str).str.strip()
            known = vals[vals != ""]
            if len(known) < 0.5 * k:
                gaps.append(dict(type="Contextual", priority=1, evidence=(
                    f"{col} is reported or coded for only {len(known)} of {k} included studies."),
                    gap=f"{col} cannot yet be tested as a moderator.",
                    question=f"Does {col.lower()} change the strength of the relationships in the model?"))
            elif known.nunique() == 1:
                gaps.append(dict(type="Contextual", priority=1, evidence=(
                    f"All {len(known)} coded studies share one {col.lower()}: {known.iloc[0]}."),
                    gap=f"The findings rest on a single {col.lower()}.",
                    question=f"Do the results hold in other {col.lower()}s?"))
        if "SEM method" in studies_info:
            m = studies_info["SEM method"].fillna("").astype(str)
            pls = int((m == "PLS-SEM").sum())
            if k and pls / k >= 0.6:
                gaps.append(dict(type="Methodological", priority=2, evidence=(
                    f"{pls} of {k} included studies ({pls / k:.0%}) used PLS-SEM."),
                    gap="The evidence leans heavily on PLS-SEM, which favours prediction over testing model fit.",
                    question="Do covariance-based or longitudinal designs confirm the structure found in cross-sectional PLS-SEM studies?"))
    if records is not None and len(records):
        text = (records["Title"].fillna("") + " " + records["Abstract"].fillna("") + " " +
                records["Author keywords"].fillna("")).str.lower()
        n = len(records)
        longi = int(text.str.contains("longitudinal|panel data|time series|follow-up").sum())
        exper = int(text.str.contains("experiment|quasi-experiment|intervention study").sum())
        if longi / n < 0.05:
            gaps.append(dict(type="Methodological", priority=2, evidence=(
                f"Only {longi} of {n} documents ({longi / n:.1%}) mention a longitudinal design; "
                f"{exper} mention an experimental design."),
                gap="Almost all the evidence is cross-sectional, so causal order is assumed rather than tested.",
                question="Does the proposed causal order hold when the constructs are measured over time?"))
    df = pd.DataFrame(gaps)
    if df.empty:
        return df
    df = df.sort_values(["priority", "type"], ascending=[False, True]).reset_index(drop=True)
    df.insert(0, "No.", [f"G{i + 1}" for i in range(len(df))])
    df["Priority"] = df["priority"].map({3: "High", 2: "Medium", 1: "Low"})
    return df.drop(columns="priority").rename(columns={"type": "Gap type", "evidence": "Evidence",
                                                       "gap": "Gap", "question": "Future research question"})


def gap_matrix(entries, studies_info, variables):
    """Studies per construct and country (constructs against contexts)."""
    if studies_info is None or not len(studies_info) or "Country" not in studies_info:
        return None
    info = studies_info.set_index("Study ID")
    rows = {}
    for e in entries:
        c = str(info.loc[e["study_id"], "Country"]) if e["study_id"] in info.index else ""
        c = c or "Not reported"
        present = {v for pair in e["pairs"] for v in pair}
        for v in variables:
            rows.setdefault(c, Counter())[v] += v in present
    M = pd.DataFrame(rows).T.reindex(columns=variables).fillna(0).astype(int)
    M = M.loc[M.sum(1).sort_values(ascending=False).index]
    return M
