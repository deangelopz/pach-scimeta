"""Write data files and R scripts that reproduce SciMeta's results with metafor
and metaSEM, for checking and for supplementary material."""
from __future__ import annotations

import os

import pandas as pd


def write_long_data(entries, variables, path):
    rows = []
    for e in entries:
        for (a, b), r in e["pairs"].items():
            if a in variables and b in variables and r is not None:
                rows.append({"study": e["label"], "n": e["n"], "var_a": a, "var_b": b, "r": r})
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)
    return df


def _metasem_model(model):
    lines = []
    for o, p, lab in model.paths:
        lines.append(f"{o} ~ {lab + '*' if lab else ''}{p}")
    for v in model.exogenous:
        lines.append(f"{v} ~~ 1*{v}")
    for a, b in model.covs:
        lines.append(f"{a} ~~ {b}")
    return "\n".join(lines)


def write_r_script(folder, variables, model, method="REM", estimator="ML", data_file="masem_data_long.csv"):
    os.makedirs(folder, exist_ok=True)
    vars_r = ", ".join(f'"{v}"' for v in variables)
    msyntax = _metasem_model(model).replace("\n", "\\n")
    re_type = "Diag" if method == "REM" else "Zero"
    script = f'''# PACH SciMeta - cross-check script for metafor and metaSEM
# Reproduces the univariate meta-analyses and the TSSEM in R.
# First time only:  install.packages(c("metafor", "metaSEM"))
# Then run this file from the folder that holds {data_file}.

library(metafor)
library(metaSEM)

d <- read.csv("{data_file}", stringsAsFactors = FALSE)
vars <- c({vars_r})

## 1. Univariate random-effects meta-analysis of each correlation (Fisher's z, REML)
pairs <- unique(t(apply(d[, c("var_a", "var_b")], 1, function(x) sort(x))))
for (i in seq_len(nrow(pairs))) {{
  x <- d[(d$var_a == pairs[i, 1] & d$var_b == pairs[i, 2]) |
         (d$var_a == pairs[i, 2] & d$var_b == pairs[i, 1]), ]
  if (nrow(x) < 2) next
  es <- escalc(measure = "ZCOR", ri = x$r, ni = x$n)
  res <- rma(yi, vi, data = es, method = "REML")
  cat("\\n==== ", pairs[i, 1], " - ", pairs[i, 2], " ====\\n")
  print(res)
  print(predict(res, transf = transf.ztor))
  print(regtest(res, model = "lm"))   # Egger's test (classical form)
}}

## 2. TSSEM
studies <- unique(d$study)
mats <- lapply(studies, function(s) {{
  m <- matrix(NA, length(vars), length(vars), dimnames = list(vars, vars))
  x <- d[d$study == s, ]
  for (k in seq_len(nrow(x))) {{
    m[x$var_a[k], x$var_b[k]] <- x$r[k]
    m[x$var_b[k], x$var_a[k]] <- x$r[k]
  }}
  present <- apply(m, 1, function(r) any(!is.na(r)))
  diag(m)[present] <- 1           # metaSEM: a variable a study did not measure is NA throughout
  m
}})
names(mats) <- studies
n <- sapply(studies, function(s) d$n[d$study == s][1])

stage1 <- tssem1(mats, n, method = "{method}", RE.type = "{re_type}", acov = "weighted")
summary(stage1)

model <- "{msyntax}"
RAM <- lavaan2RAM(model, obs.variables = vars)
stage2 <- tssem2(stage1, RAM = RAM, intervals.type = "LB")
summary(stage2)
'''
    if estimator.upper() == "REML" and method == "REM":
        script = script.replace('acov = "weighted")', 'acov = "weighted", model.name = "TSSEM1 (SciMeta used REML; ML results will differ slightly)")')
    path = os.path.join(folder, "check_in_R_metafor_metaSEM.R")
    with open(path, "w", encoding="utf-8") as f:
        f.write(script)
    return path
