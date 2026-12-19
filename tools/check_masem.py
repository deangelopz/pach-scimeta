"""Checks for the TSSEM engine: exact identities and recovery of a known model."""
import sys, math
import numpy as np
sys.path.insert(0, ".")
from scimeta import masem as M

ok = True
def chk(name, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {name} {detail}")

V = ["TMS", "PU", "TR", "INT", "ADO"]
# population: PU ~ .45 TMS; TR ~ .40 TMS; INT ~ .35 PU + .30 TR; ADO ~ .55 INT
true = {"PU <- TMS": .45, "TR <- TMS": .40, "INT <- PU": .35, "INT <- TR": .30, "ADO <- INT": .55}
syntax = "PU ~ TMS\nTR ~ TMS\nINT ~ PU + TR\nADO ~ INT"
model = M.parse_model(syntax, V)
theta = np.array([true[f"{o} <- {p}"] for o, p, _ in model.paths])
Rpop = M._implied(theta, model)[0]

# 1. one study: stage 1 returns that study's matrix exactly
s = [M.Study("A", 300, Rpop.copy())]
s1 = M.stage1(s, V, "FEM")
chk("single study: pooled matrix = study matrix", np.allclose(s1.R, Rpop, atol=1e-10))
# 2. identical studies: pooled = common matrix, tau2 = 0
s = [M.Study(f"S{i}", 200 + 10 * i, Rpop.copy()) for i in range(8)]
s1 = M.stage1(s, V, "REM")
chk("identical studies: pooled = common matrix", np.allclose(s1.R, Rpop, atol=1e-6))
chk("identical studies: tau2 = 0", np.all(s1.tau2 < 1e-6))
# 3. correct model on the population matrix: chi2 = 0, estimates = population values
s2 = M.stage2(s1, model)
est = {e["Parameter"]: e["Estimate"] for e in s2.estimates}
chk("population matrix: chi2 = 0", s2.chi2 < 1e-8, f"(chi2 = {s2.chi2:.2e})")
chk("population matrix: paths recovered exactly",
    all(abs(est[k] - v) < 1e-5 for k, v in true.items()), str({k: round(est[k], 5) for k in true}))
# 4. saturated regression: TSSEM paths = R_xx^-1 r_xy from the pooled matrix
rng = np.random.default_rng(1)
studies = []
for i in range(12):
    X = rng.multivariate_normal(np.zeros(5), Rpop, size=250)
    studies.append(M.Study(f"S{i}", 250, np.corrcoef(X.T)))
s1 = M.stage1(studies, V, "FEM")
sat = M.parse_model("ADO ~ TMS + PU + TR + INT", V)
s2 = M.stage2(s1, sat)
R = s1.R
b = np.linalg.solve(R[:4, :4], R[:4, 4])
got = np.array([e["Estimate"] for e in s2.estimates[:4]])
chk("saturated regression: paths = R_xx^-1 r_xy", np.allclose(got, b, atol=1e-5),
    f"max diff {np.max(np.abs(got - b)):.1e}")
chk("saturated model: df = 0 and chi2 = 0", s2.df == 0 and s2.chi2 < 1e-6)
chk("saturated regression: R2 = r_xy' b", abs(s2.r2["ADO"] - R[:4, 4] @ b) < 1e-5)

# 5. simulation: 30 studies, heterogeneity, random missing variables
rng = np.random.default_rng(2026)
cover = {k: [] for k in true}
chi_p, rejected_wrong = [], 0
reps = 100  # Wald CIs from random-effects TSSEM run slightly below 95% with k = 30
for rep in range(reps):
    studies = []
    for i in range(30):
        n = int(rng.integers(120, 450))
        # between-study heterogeneity: each correlation varies around the population
        # value with SD .05 (the random-effects model that TSSEM assumes)
        while True:
            Ri = M.unvech_off(M.vech_off(Rpop) + rng.normal(0, 0.05, 10), 5)
            if np.linalg.eigvalsh(Ri).min() > 0.05:
                break
        X = rng.multivariate_normal(np.zeros(5), Ri, size=n)
        Ri = np.corrcoef(X.T)
        drop = rng.choice(5, size=int(rng.integers(0, 2)), replace=False)
        Ri[drop, :] = np.nan
        Ri[:, drop] = np.nan
        np.fill_diagonal(Ri, 1)
        studies.append(M.Study(f"S{i}", n, Ri))
    s1 = M.stage1(studies, V, "REM")
    s2 = M.stage2(s1, model, n_mc=10)
    for e in s2.estimates:
        if e["Parameter"] in true:
            cover[e["Parameter"]].append(e["CI lower"] <= true[e["Parameter"]] <= e["CI upper"])
    chi_p.append(s2.p)
    wrong = M.parse_model("PU ~ TMS\nTR ~ TMS\nINT ~ PU\nADO ~ INT", V)  # drops a true path
    if M.stage2(s1, wrong, n_mc=100).p < 0.05:
        rejected_wrong += 1
for k, v in cover.items():
    rate = np.mean(v)
    chk(f"95% CI coverage for {k} (should be near 95%, at least 85%)", 0.85 <= rate <= 1.0, f"({rate:.0%} of {reps} runs)")
rate_rej = np.mean(np.array(chi_p) < 0.05)
chk("correct model rejected at about the 5% rate", rate_rej <= 0.15, f"({rate_rej:.0%})")
chk("model missing a true path is rejected", rejected_wrong / reps >= 0.9, f"({rejected_wrong}/{reps})")
print("ALL MASEM CHECKS PASSED" if ok else "SOME MASEM CHECKS FAILED")
