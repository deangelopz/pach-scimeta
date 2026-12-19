"""Meta-analysis and MASEM from a checked extraction workbook."""
from __future__ import annotations

import datetime as dt
import json
import os
import re

import numpy as np
import pandas as pd

from . import extraction, figstyle, masem, meta, plots_meta, rscripts, screening
from .pipeline import VERSION, write_tables


def model_variables(syntax):
    toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", re.sub(r"[A-Za-z_][A-Za-z0-9_]*\s*\*", "", syntax))
    return list(dict.fromkeys(toks))


def run_meta(extraction_xlsx, model_syntax, out_dir, codebook=None, method="REM", estimator="ML",
             accept_unchecked=False, project_log=None, screening_xlsx=None, title="Meta-analysis"):
    os.makedirs(out_dir, exist_ok=True)
    fig_dir = os.path.join(out_dir, "figures")
    log = {"software": f"PACH SciMeta {VERSION}", "started": dt.datetime.now().isoformat(timespec="seconds"),
           "title": title, "settings": {"stage1": method, "estimator": estimator,
                                        "accept_unchecked": accept_unchecked, "effect size": "Fisher's z of r",
                                        "univariate": "random effects, REML"}}
    if os.path.exists(model_syntax):
        model_syntax = open(model_syntax, encoding="utf-8").read()
    entries, info, notes = extraction.read_extraction(extraction_xlsx, accept_unchecked)
    names = {c: v["name"] for c, v in (extraction.load_codebook(codebook) if codebook else {}).items()}
    if not names:
        cb = pd.read_excel(extraction_xlsx, "Codebook")
        names = {r.Code: r.Construct for r in cb.itertuples()} if len(cb) else {}
    V = model_variables(model_syntax)
    tables, figs, warnings = {}, [], list(notes)
    tables["Studies included"] = info

    def save(name, f):
        res = figstyle.save_figure(f, fig_dir, name)
        figs.append({"Figure": name, "Files": ", ".join(os.path.basename(p) for p in res["paths"].values()),
                     "Quality check": "passed"})

    # 1. univariate meta-analysis of every correlation in the model
    uni_rows, bias_rows, loo_rows, sub_rows = [], [], [], []
    for i, a in enumerate(V):
        for b in V[i + 1:]:
            key = tuple(sorted((a, b)))
            data = [(e["label"], e["n"], e["pairs"][key]) for e in entries if key in e["pairs"]]
            if len(data) < 2:
                uni_rows.append({"Variable A": a, "Variable B": b, "k": len(data), "Note": "fewer than 2 studies"})
                continue
            labs = [d[0] for d in data]
            yi = meta.r_to_z([d[2] for d in data])
            vi = meta.var_z([d[1] for d in data])
            res = meta.rma(yi, vi, "REML", labels=labs)
            r = res.as_dict()
            uni_rows.append({"Variable A": a, "Variable B": b, "k": res.k, "Total N": int(sum(d[1] for d in data)),
                             "Pooled r": float(meta.z_to_r(res.estimate)),
                             "CI lower": float(meta.z_to_r(res.ci[0])), "CI upper": float(meta.z_to_r(res.ci[1])),
                             "PI lower": float(meta.z_to_r(res.pi[0])), "PI upper": float(meta.z_to_r(res.pi[1])),
                             "z": res.z, "p": res.p, "tau2 (z)": res.tau2, "Q": res.Q, "df": res.Q_df,
                             "p(Q)": res.Q_p, "I2 (%)": res.I2})
            eg = meta.egger(yi, vi)
            tf = meta.trimfill(yi, vi)
            bias_rows.append({"Variable A": a, "Variable B": b, "k": res.k, "Egger intercept": eg["intercept"],
                              "Egger p": eg["p"], "Trim-and-fill: studies added": tf["k0"],
                              "Trim-and-fill side": tf["side"] if tf["k0"] else "",
                              "Adjusted r": float(meta.z_to_r(tf["adjusted"].estimate)),
                              "Fail-safe N (Rosenthal)": meta.failsafe_n(yi, vi)})
            for row in meta.leave_one_out(yi, vi, labs):
                loo_rows.append({"Variable A": a, "Variable B": b, "Study left out": row["Study left out"],
                                 "Pooled r": float(meta.z_to_r(row["Estimate"])), "I2 (%)": row["I2 (%)"]})
            meth = [info.set_index("Citation").get("SEM method", pd.Series()).get(l, "") for l in labs] if len(info) else []
            groups = [str(m) if isinstance(m, str) and m else "Not reported" for m in meth]
            if len(set(groups)) > 1:
                rows, qb = meta.subgroup(yi, vi, groups)
                for rr in rows:
                    sub_rows.append({"Variable A": a, "Variable B": b, "Moderator": "SEM method",
                                     "Subgroup": rr["Subgroup"], "k": rr["k"],
                                     "Pooled r": float(meta.z_to_r(rr["Estimate"])), "I2 (%)": rr["I2 (%)"],
                                     "Q between": qb["Q_between"], "p (between)": qb["p"]})
            tag = f"{a}_{b}"
            save(f"fig_forest_{tag}", plots_meta.forest(res, labs))
            if res.k >= 3:
                save(f"fig_funnel_{tag}", plots_meta.funnel(res, tf))
    tables["Pooled correlations (univariate)"] = pd.DataFrame(uni_rows)
    tables["Publication bias"] = pd.DataFrame(bias_rows)
    tables["Leave-one-out"] = pd.DataFrame(loo_rows)
    if sub_rows:
        tables["Subgroups (SEM method)"] = pd.DataFrame(sub_rows)

    # 2. TSSEM
    s1 = s2 = None
    studies = masem.build_studies(entries, V)
    try:
        s1 = masem.stage1(studies, V, method, estimator=estimator)
        warnings += s1.warnings
        t1 = pd.DataFrame(s1.table())
        tables["MASEM stage 1 - pooled correlations"] = t1
        tables["MASEM stage 1 - pooled matrix"] = pd.DataFrame(np.round(s1.R, 3), index=V, columns=V).reset_index() \
            .rename(columns={"index": "Construct"})
        tables["MASEM stage 1 - homogeneity"] = pd.DataFrame([{
            "Studies (k)": s1.k, "Total N": s1.total_n, "Model": s1.method, "Q": s1.Q, "df": s1.Q_df,
            "p": s1.Q_p, "Log-likelihood": s1.loglik}])
        model = masem.parse_model(model_syntax, V)
        s2 = masem.stage2(s1, model)
        warnings += s2.warnings
        tables["MASEM stage 2 - estimates"] = pd.DataFrame(s2.estimates)
        tables["MASEM stage 2 - fit"] = pd.DataFrame([{
            "chi2": s2.chi2, "df": s2.df, "p": s2.p, "RMSEA": s2.rmsea, "RMSEA 90% CI lower": s2.rmsea_ci[0],
            "RMSEA 90% CI upper": s2.rmsea_ci[1], "CFI": s2.cfi, "TLI": s2.tli, "SRMR": s2.srmr,
            "N (harmonic use: total)": s2.n}])
        tables["MASEM stage 2 - R squared"] = pd.DataFrame([{"Construct": k_, "R2": v} for k_, v in s2.r2.items()])
        if s2.indirect:
            tables["MASEM stage 2 - indirect effects"] = pd.DataFrame(s2.indirect)
        save("fig_path_model", plots_meta.path_diagram(model, s2, names, k=s1.k))
        rscripts.write_r_script(out_dir, V, model, method, estimator)
    except ValueError as e:
        warnings.append(f"MASEM could not be run: {e}")
    rscripts.write_long_data(entries, V, os.path.join(out_dir, "masem_data_long.csv"))

    # 3. PRISMA
    prisma = None
    if project_log and screening_xlsx:
        prisma = screening.prisma_counts(project_log, screening_xlsx, n_meta=len(entries))
        save("fig_prisma_2020", plots_meta.prisma(prisma))
        tables["PRISMA counts"] = pd.DataFrame([{"Stage": k_, "Count": json.dumps(v) if isinstance(v, (dict, tuple, list)) else v}
                                                for k_, v in prisma.items()])
    tables["Warnings and notes"] = pd.DataFrame({"Note": warnings or ["none"]})
    tables["Figures"] = pd.DataFrame(figs)
    write_tables(tables, os.path.join(out_dir, "meta_analysis_tables.xlsx"), title)
    log.update({"finished": dt.datetime.now().isoformat(timespec="seconds"), "variables": V,
                "names": names, "model": model_syntax, "k": len(entries), "warnings": warnings,
                "prisma": prisma,
                "univariate": uni_rows, "bias": bias_rows,
                "stage1": None if s1 is None else {"k": s1.k, "N": s1.total_n, "Q": s1.Q, "df": s1.Q_df,
                                                    "p": s1.Q_p, "table": s1.table()},
                "stage2": None if s2 is None else {"estimates": s2.estimates, "chi2": s2.chi2, "df": s2.df,
                                                    "p": s2.p, "rmsea": s2.rmsea, "rmsea_ci": s2.rmsea_ci,
                                                    "cfi": s2.cfi, "tli": s2.tli, "srmr": s2.srmr,
                                                    "r2": s2.r2, "indirect": s2.indirect}})
    with open(os.path.join(out_dir, "meta_log.json"), "w") as f:
        json.dump(log, f, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    return {"tables": tables, "warnings": warnings, "stage1": s1, "stage2": s2, "log": log}
