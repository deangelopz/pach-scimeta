"""Two-stage structural equation modelling (TSSEM) for meta-analytic SEM.

Stage 1 pools correlation matrices (with missing cells) by multivariate
meta-analysis: a fixed-effects GLS model, or a random-effects model with a
diagonal between-study variance matrix fitted by maximum likelihood.
Sampling covariances of correlations use the Olkin-Siotani formula with the
sample-size-weighted mean correlations (as acov = "weighted" in metaSEM).

Stage 2 fits a path model to the pooled matrix by weighted least squares,
with the inverse of the pooled matrix's sampling covariance as the weight
(Cheung and Chan, 2005; Cheung, 2015). Results can be checked against
metaSEM's tssem1() and tssem2() with the R script SciMeta writes.
"""
from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, field

import numpy as np
from scipy import optimize, stats


# ------------------------------------------------------------- utilities
def pairs_of(p):
    return [(i, j) for j in range(p) for i in range(j + 1, p)]  # column-wise lower triangle


def vech_off(M):
    p = M.shape[0]
    return np.array([M[i, j] for i, j in pairs_of(p)])


def unvech_off(v, p):
    M = np.eye(p)
    for k, (i, j) in enumerate(pairs_of(p)):
        M[i, j] = M[j, i] = v[k]
    return M


def acov_corr(R, n):
    """Olkin-Siotani asymptotic covariance of the off-diagonal correlations."""
    p = R.shape[0]
    P = pairs_of(p)
    m = len(P)
    C = np.zeros((m, m))
    for a, (i, j) in enumerate(P):
        for b, (k, l) in enumerate(P):
            if b < a:
                continue
            r = R
            val = (0.5 * r[i, j] * r[k, l] * (r[i, k] ** 2 + r[i, l] ** 2 + r[j, k] ** 2 + r[j, l] ** 2)
                   + r[i, k] * r[j, l] + r[i, l] * r[j, k]
                   - (r[i, j] * r[i, k] * r[i, l] + r[j, i] * r[j, k] * r[j, l]
                      + r[k, i] * r[k, j] * r[k, l] + r[l, i] * r[l, j] * r[l, k]))
            C[a, b] = C[b, a] = val / n
    return C


@dataclass
class Study:
    label: str
    n: int
    R: np.ndarray  # p x p in the global variable order, NaN where missing


def build_studies(entries, variables):
    """entries: list of dicts {label, n, pairs: {(var_a, var_b): r}}."""
    idx = {v: k for k, v in enumerate(variables)}
    p = len(variables)
    out = []
    for e in entries:
        R = np.full((p, p), np.nan)
        np.fill_diagonal(R, 1.0)
        for (a, b), r in e["pairs"].items():
            if a in idx and b in idx and a != b and r is not None and not (isinstance(r, float) and math.isnan(r)):
                R[idx[a], idx[b]] = R[idx[b], idx[a]] = float(r)
        out.append(Study(e["label"], int(e["n"]), R))
    return out


# ---------------------------------------------------------------- stage 1
@dataclass
class Stage1:
    variables: list
    method: str
    rho: np.ndarray            # pooled off-diagonal correlations
    acov: np.ndarray           # sampling covariance of rho
    tau2: np.ndarray           # between-study variance per correlation (0 for fixed effects)
    k_per_pair: np.ndarray
    n_per_pair: np.ndarray
    I2: np.ndarray
    Q: float
    Q_df: int
    Q_p: float
    total_n: int
    k: int
    loglik: float | None = None
    warnings: list = field(default_factory=list)

    @property
    def R(self):
        return unvech_off(self.rho, len(self.variables))

    def table(self):
        rows = []
        se = np.sqrt(np.diag(self.acov))
        z = stats.norm.ppf(0.975)
        for m, (i, j) in enumerate(pairs_of(len(self.variables))):
            rows.append({"Variable A": self.variables[j], "Variable B": self.variables[i],
                         "Studies (k)": int(self.k_per_pair[m]), "Total N": int(self.n_per_pair[m]),
                         "Pooled r": self.rho[m], "SE": se[m], "CI lower": self.rho[m] - z * se[m],
                         "CI upper": self.rho[m] + z * se[m], "tau2": self.tau2[m],
                         "I2 (%)": self.I2[m]})
        return rows


def stage1(studies: list[Study], variables, method="REM", min_k=1, estimator="ML"):
    p = len(variables)
    P = pairs_of(p)
    m = len(P)
    obs, rvec, nvec = [], [], []
    for s in studies:
        v = vech_off(s.R)
        o = ~np.isnan(v)
        obs.append(o)
        rvec.append(v)
        nvec.append(s.n)
    obs = np.array(obs)
    k_pair = obs.sum(0)
    n_pair = np.array([sum(n for n, o in zip(nvec, obs[:, q]) if o) for q in range(m)])
    warnings = []
    missing = [f"{variables[j]} – {variables[i]}" for q, (i, j) in enumerate(P) if k_pair[q] == 0]
    if missing:
        raise ValueError("No study reports these correlations, so the pooled matrix cannot be "
                         "estimated: " + "; ".join(missing))
    thin = [f"{variables[j]} – {variables[i]} (k = {k_pair[q]})" for q, (i, j) in enumerate(P)
            if k_pair[q] < max(min_k, 3)]
    if thin:
        warnings.append("Correlations based on fewer than 3 studies: " + "; ".join(thin))
    # weighted mean correlations for the sampling covariances
    rbar = np.array([sum(n * r[q] for n, r, o in zip(nvec, rvec, obs) if o[q]) / n_pair[q] for q in range(m)])
    Rbar = unvech_off(rbar, p)
    if np.linalg.eigvalsh(Rbar).min() <= 0:
        warnings.append("The weighted mean correlation matrix is not positive definite; "
                        "sampling covariances were computed from its nearest positive definite form.")
        w, V = np.linalg.eigh(Rbar)
        Rbar = V @ np.diag(np.maximum(w, 1e-3)) @ V.T
        d = np.sqrt(np.diag(Rbar))
        Rbar = Rbar / np.outer(d, d)
    Vfull = [acov_corr(Rbar, n) for n in nvec]
    X = [np.eye(m)[o] for o in obs]
    y = [r[o] for r, o in zip(rvec, obs)]
    V = [Vf[np.ix_(o, o)] for Vf, o in zip(Vfull, obs)]

    def gls(T, reml=False):
        A = np.zeros((m, m))
        b = np.zeros(m)
        ll = 0.0
        Winv = []
        for Xi, yi, Vi in zip(X, y, V):
            Ti = Xi @ np.diag(T) @ Xi.T
            Wi = np.linalg.inv(Vi + Ti)
            A += Xi.T @ Wi @ Xi
            b += Xi.T @ Wi @ yi
            Winv.append(Wi)
        cov = np.linalg.inv(A)
        rho = cov @ b
        for Xi, yi, Vi, Wi in zip(X, y, V, Winv):
            e = yi - Xi @ rho
            sign, logdet = np.linalg.slogdet(Vi + Xi @ np.diag(T) @ Xi.T)
            ll += -0.5 * (logdet + e @ Wi @ e + len(yi) * math.log(2 * math.pi))
        if reml:  # restricted likelihood: accounts for estimating rho
            ll += -0.5 * np.linalg.slogdet(A)[1]
        return rho, cov, ll

    rho_fe, cov_fe, ll_fe = gls(np.zeros(m))
    Q = float(sum((yi - Xi @ rho_fe) @ np.linalg.inv(Vi) @ (yi - Xi @ rho_fe) for Xi, yi, Vi in zip(X, y, V)))
    Q_df = int(obs.sum() - m)
    Q_p = float(stats.chi2.sf(Q, Q_df)) if Q_df > 0 else float("nan")
    if method == "FEM":
        T = np.zeros(m)
        rho, cov, ll = rho_fe, cov_fe, ll_fe
    else:
        # ML for the diagonal between-study variances; rho is the GLS estimate given T
        reml = estimator.upper() == "REML"

        def negll(tau):
            return -gls(tau ** 2, reml)[2]
        # start from univariate DerSimonian-Laird estimates for each correlation
        from .meta import tau2_dl
        t0 = np.zeros(m)
        for q in range(m):
            yq = np.array([r[q] for r, o in zip(rvec, obs) if o[q]])
            vq = np.array([Vf[q, q] for Vf, o in zip(Vfull, obs) if o[q]])
            if len(yq) > 1:
                t0[q] = math.sqrt(tau2_dl(yq, vq))
        best = None
        for start in (np.maximum(t0, 0.01), np.full(m, 0.05), np.full(m, 0.001)):
            res = optimize.minimize(negll, start, method="L-BFGS-B", bounds=[(0, 1)] * m,
                                    options={"ftol": 1e-14, "gtol": 1e-9, "maxiter": 2000})
            if best is None or res.fun < best.fun:
                best = res
        T = best.x ** 2
        T[T < 1e-10] = 0.0
        rho, cov, ll = gls(T)
    # I2 per correlation: tau2 / (tau2 + typical within-study variance)
    I2 = np.zeros(m)
    for q in range(m):
        vq = np.array([Vf[q, q] for Vf, o in zip(Vfull, obs) if o[q]])
        if len(vq) > 1:
            w = 1 / vq
            s2 = (len(vq) - 1) * w.sum() / (w.sum() ** 2 - (w ** 2).sum())
            I2[q] = 100 * T[q] / (T[q] + s2)
    Rp = unvech_off(rho, p)
    if np.linalg.eigvalsh(Rp).min() <= 0:
        warnings.append("The pooled correlation matrix is not positive definite. "
                        "The path model cannot be trusted until this is resolved.")
    return Stage1(list(variables), method + (f" ({estimator.upper()})" if method == "REM" else ""), rho, cov, T, k_pair, n_pair, I2, Q, Q_df, Q_p,
                  int(sum(nvec)), len(studies), ll, warnings)


# ---------------------------------------------------------------- stage 2
@dataclass
class PathModel:
    variables: list
    paths: list                 # (outcome, predictor, label or None)
    covs: list                  # (var a, var b) free covariances (exogenous or residual)
    syntax: str = ""

    @property
    def endogenous(self):
        return sorted({o for o, _, _ in self.paths}, key=self.variables.index)

    @property
    def exogenous(self):
        return [v for v in self.variables if v not in self.endogenous]


def parse_model(syntax: str, variables) -> PathModel:
    """lavaan-style syntax: 'Y ~ X1 + b*X2' for paths and 'X1 ~~ X2' for correlations.
    Exogenous variables are allowed to correlate freely unless the model says otherwise."""
    paths, covs = [], []
    for raw in re.split(r"[\n;]", syntax):
        line = raw.split("#")[0].strip()
        if not line:
            continue
        if "~~" in line:
            a, b = [x.strip() for x in line.split("~~")]
            for bb in b.split("+"):
                bb = bb.strip().split("*")[-1].strip()
                if a != bb:
                    covs.append((a, bb))
        elif "~" in line:
            out, rhs = [x.strip() for x in line.split("~", 1)]
            for term in rhs.split("+"):
                term = term.strip()
                lab = None
                if "*" in term:
                    lab, term = [t.strip() for t in term.split("*", 1)]
                paths.append((out, term, lab))
    used = {o for o, _, _ in paths} | {pr for _, pr, _ in paths} | {v for c in covs for v in c}
    unknown = sorted(used - set(variables))
    if unknown:
        raise ValueError("The model names variables that are not in the data: " + ", ".join(unknown))
    missing = [v for v in variables if v not in used]
    if missing:
        raise ValueError("These variables are in the data but not in the model: " + ", ".join(missing) +
                         ". Add them to the model or leave them out of the analysis.")
    m = PathModel(list(variables), paths, [], syntax)
    exo = m.exogenous
    allc = set(tuple(sorted(c)) for c in covs)
    for a, b in itertools.combinations(exo, 2):
        allc.add(tuple(sorted((a, b))))
    m.covs = sorted(allc)
    return m


@dataclass
class Stage2:
    model: PathModel
    estimates: list
    chi2: float
    df: int
    p: float
    rmsea: float
    rmsea_ci: tuple
    cfi: float
    tli: float
    srmr: float
    r2: dict
    implied: np.ndarray
    indirect: list
    n: int
    converged: bool
    warnings: list = field(default_factory=list)


def _implied(theta, model: PathModel):
    V = model.variables
    p = len(V)
    idx = {v: k for k, v in enumerate(V)}
    npath = len(model.paths)
    A = np.zeros((p, p))
    for k, (o, pr, _) in enumerate(model.paths):
        A[idx[o], idx[pr]] = theta[k]
    S = np.zeros((p, p))
    for k, (a, b) in enumerate(model.covs):
        S[idx[a], idx[b]] = S[idx[b], idx[a]] = theta[npath + k]
    endo = [idx[v] for v in model.endogenous]
    exo = [idx[v] for v in model.exogenous]
    for i in exo:
        S[i, i] = 1.0
    B = np.linalg.inv(np.eye(p) - A)
    psi = np.zeros(p)
    for _ in range(3 * p + 5):  # solve error variances so that the diagonal is 1
        for i in endo:
            S[i, i] = psi[i]
        Sig = B @ S @ B.T
        new = psi.copy()
        for i in endo:
            new[i] = psi[i] + 1 - Sig[i, i]
        if np.max(np.abs(new - psi)) < 1e-13:
            psi = new
            break
        psi = new
    for i in endo:
        S[i, i] = psi[i]
    Sig = B @ S @ B.T
    return Sig, A, S, psi


def stage2(s1: Stage1, model: PathModel, n_mc=20000, seed=42) -> Stage2:
    if list(model.variables) != list(s1.variables):
        raise ValueError("The model's variables must be the same, in the same order, as stage 1's")
    r = s1.rho
    W = np.linalg.inv(s1.acov)
    q = len(model.paths) + len(model.covs)

    def F(theta):
        Sig = _implied(theta, model)[0]
        e = r - vech_off(Sig)
        return float(e @ W @ e)

    # start values: zero-order correlations for covariances, 0.1 for paths
    x0 = np.r_[np.full(len(model.paths), 0.1),
               [s1.R[model.variables.index(a), model.variables.index(b)] for a, b in model.covs]]
    best = None
    for start in (x0, np.zeros(q) + 0.05, x0 * 0.5):
        res = optimize.minimize(F, start, method="BFGS", options={"gtol": 1e-10, "maxiter": 5000})
        if best is None or res.fun < best.fun:
            best = res
    res = optimize.minimize(F, best.x, method="Nelder-Mead",
                            options={"xatol": 1e-10, "fatol": 1e-12, "maxiter": 20000})
    if res.fun > best.fun:
        res = best
    theta = res.x
    Sig, A, S, psi = _implied(theta, model)
    # Jacobian and standard errors
    J = np.zeros((len(r), q))
    h = 1e-6
    for k in range(q):
        tp, tm = theta.copy(), theta.copy()
        tp[k] += h
        tm[k] -= h
        J[:, k] = (vech_off(_implied(tp, model)[0]) - vech_off(_implied(tm, model)[0])) / (2 * h)
    info = J.T @ W @ J
    warnings = []
    try:
        cov = np.linalg.inv(info)
    except np.linalg.LinAlgError:
        cov = np.full((q, q), np.nan)
        warnings.append("The model is not identified: standard errors could not be computed.")
    se = np.sqrt(np.abs(np.diag(cov)))
    zc = stats.norm.ppf(0.975)
    names = [f"{o} <- {pr}" for o, pr, _ in model.paths] + [f"{a} <-> {b}" for a, b in model.covs]
    est = []
    for k, nm in enumerate(names):
        z = theta[k] / se[k] if se[k] > 0 else float("nan")
        est.append({"Parameter": nm, "Type": "Path" if k < len(model.paths) else "Correlation",
                    "Label": model.paths[k][2] if k < len(model.paths) else "",
                    "Estimate": theta[k], "SE": se[k], "CI lower": theta[k] - zc * se[k],
                    "CI upper": theta[k] + zc * se[k], "z": z, "p": float(2 * stats.norm.sf(abs(z)))})
    chi2 = float(res.fun)
    p = len(model.variables)
    df = len(r) - q
    pval = float(stats.chi2.sf(chi2, df)) if df > 0 else float("nan")
    N = s1.total_n
    rmsea = math.sqrt(max(chi2 - df, 0) / (df * (N - 1))) if df > 0 else 0.0
    rmsea_ci = _rmsea_ci(chi2, df, N) if df > 0 else (0.0, 0.0)
    chi0 = float(r @ W @ r)
    df0 = len(r)
    cfi = 1 - max(chi2 - df, 0) / max(chi0 - df0, chi2 - df, 1e-12)
    tli = ((chi0 / df0) - (chi2 / df)) / ((chi0 / df0) - 1) if df > 0 else 1.0
    resid = r - vech_off(Sig)
    srmr = math.sqrt(np.sum(resid ** 2) / (p * (p + 1) / 2))
    r2 = {v: 1 - psi[model.variables.index(v)] for v in model.endogenous}
    indirect = _indirect(theta, cov, model, n_mc, seed)
    if not res.success and res.fun > 1e-6 and df == 0:
        warnings.append("The optimiser reported a convergence problem.")
    return Stage2(model, est, chi2, df, pval, rmsea, rmsea_ci, cfi, tli, srmr, r2, Sig, indirect, N,
                  bool(res.success or res.fun < 1e-8), warnings)


def _rmsea_ci(chi2, df, N, level=0.90):
    def lam_for(pct):
        f = lambda lam: stats.ncx2.cdf(chi2, df, lam) - pct if lam > 0 else stats.chi2.cdf(chi2, df) - pct
        if f(1e-9) < 0:
            return 0.0
        hi = max(chi2 * 3, 10)
        while f(hi) > 0:
            hi *= 2
        return optimize.brentq(f, 1e-9, hi)
    lo = lam_for((1 + level) / 2)
    up = lam_for((1 - level) / 2)
    return (math.sqrt(lo / (df * (N - 1))), math.sqrt(up / (df * (N - 1))))


def _indirect(theta, cov, model, n_mc, seed):
    """All indirect effects (total minus direct), with Monte Carlo 95% CIs."""
    V = model.variables
    p = len(V)
    Sig, A, S, psi = _implied(theta, model)
    B = np.linalg.inv(np.eye(p) - A)
    IND = B - np.eye(p) - A
    pairs = [(i, j) for i in range(p) for j in range(p) if abs(IND[i, j]) > 1e-12]
    if not pairs or np.isnan(cov).any():
        return []
    rng = np.random.default_rng(seed)
    npath = len(model.paths)
    draws = rng.multivariate_normal(theta[:npath], cov[:npath, :npath], size=n_mc, method="cholesky")
    idx = {v: k for k, v in enumerate(V)}
    vals = {pr: [] for pr in pairs}
    for d in draws:
        Ad = np.zeros((p, p))
        for k, (o, pr, _) in enumerate(model.paths):
            Ad[idx[o], idx[pr]] = d[k]
        Bd = np.linalg.inv(np.eye(p) - Ad)
        I = Bd - np.eye(p) - Ad
        for pr in pairs:
            vals[pr].append(I[pr])
    out = []
    for (i, j) in pairs:
        v = np.array(vals[(i, j)])
        lo, hi = np.percentile(v, [2.5, 97.5])
        out.append({"Effect": f"{V[j]} -> {V[i]} (indirect)", "Estimate": IND[i, j], "SE": v.std(ddof=1),
                    "CI lower (Monte Carlo)": lo, "CI upper (Monte Carlo)": hi,
                    "Significant": "yes" if lo > 0 or hi < 0 else "no"})
    return out
