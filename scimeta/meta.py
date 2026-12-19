"""Univariate meta-analysis: effect sizes, fixed and random-effects models,
heterogeneity, publication bias and sensitivity analysis.

Formulas follow Borenstein et al. (2009) and Viechtbauer (2010, metafor), so
results can be checked against metafor's rma() with the R scripts SciMeta writes.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import optimize, stats


# ----------------------------------------------------------- effect sizes
def r_to_z(r):
    r = np.clip(np.asarray(r, float), -0.9999, 0.9999)
    return np.arctanh(r)


def z_to_r(z):
    return np.tanh(z)


def var_z(n):
    return 1.0 / (np.asarray(n, float) - 3)


def d_to_r(d, n1=None, n2=None):
    a = 4.0 if n1 is None or n2 is None else (n1 + n2) ** 2 / (n1 * n2)
    return d / math.sqrt(d * d + a)


def t_to_r(t, df):
    return math.copysign(math.sqrt(t * t / (t * t + df)), t)


def f_to_r(f, df_error, sign=1):
    """F with 1 numerator df."""
    return sign * math.sqrt(f / (f + df_error))


def chi2_to_r(chi2, n, sign=1):
    """Chi-square with 1 df."""
    return sign * math.sqrt(chi2 / n)


def beta_to_r(beta):
    """Approximation of Peterson and Brown (2005). Valid for |beta| < .5;
    results are marked as approximate in every output."""
    return beta + 0.05 * (1 if beta >= 0 else 0)


def logor_to_r(log_or):
    d = log_or * math.sqrt(3) / math.pi
    return d_to_r(d)


CONVERSIONS = {"r": lambda v, **k: v, "d": lambda v, **k: d_to_r(v, k.get("n1"), k.get("n2")),
               "t": lambda v, **k: t_to_r(v, k["df"]), "F": lambda v, **k: f_to_r(v, k["df"], k.get("sign", 1)),
               "chi2": lambda v, **k: chi2_to_r(v, k["n"], k.get("sign", 1)),
               "beta": lambda v, **k: beta_to_r(v), "logOR": lambda v, **k: logor_to_r(v)}


# ------------------------------------------------------------------ models
@dataclass
class MAResult:
    k: int
    estimate: float
    se: float
    ci: tuple
    z: float
    p: float
    tau2: float
    tau2_se: float | None
    Q: float
    Q_df: int
    Q_p: float
    I2: float
    H2: float
    pi: tuple
    method: str
    weights: np.ndarray = field(repr=False, default=None)
    yi: np.ndarray = field(repr=False, default=None)
    vi: np.ndarray = field(repr=False, default=None)
    labels: list = field(repr=False, default=None)
    test: str = "z"

    def as_dict(self):
        return {"k": self.k, "Estimate": self.estimate, "SE": self.se, "CI lower": self.ci[0],
                "CI upper": self.ci[1], "z": self.z, "p": self.p, "tau2": self.tau2, "tau": math.sqrt(self.tau2),
                "Q": self.Q, "df": self.Q_df, "p(Q)": self.Q_p, "I2 (%)": self.I2, "H2": self.H2,
                "PI lower": self.pi[0], "PI upper": self.pi[1], "Method": self.method}


def _fe(yi, vi):
    w = 1 / vi
    mu = np.sum(w * yi) / np.sum(w)
    Q = float(np.sum(w * (yi - mu) ** 2))
    return mu, w, Q


def tau2_dl(yi, vi):
    mu, w, Q = _fe(yi, vi)
    k = len(yi)
    c = np.sum(w) - np.sum(w ** 2) / np.sum(w)
    return max(0.0, (Q - (k - 1)) / c)


def _reml_negll(t2, yi, vi):
    w = 1 / (vi + t2)
    mu = np.sum(w * yi) / np.sum(w)
    return 0.5 * (np.sum(np.log(vi + t2)) + math.log(np.sum(w)) + np.sum(w * (yi - mu) ** 2))


def tau2_reml(yi, vi):
    """REML estimate by Fisher scoring (as in metafor), with a bounded search as a fallback."""
    t2 = tau2_dl(yi, vi)
    for _ in range(500):
        w = 1 / (vi + t2)
        P = np.diag(w) - np.outer(w, w) / np.sum(w)
        Py = P @ yi
        adj = (Py @ Py - np.trace(P)) / np.trace(P @ P)
        new = max(0.0, t2 + adj)
        if abs(new - t2) < 1e-10:
            t2 = new
            break
        t2 = new
    # check the boundary/optimum with a direct search
    hi = max(10 * np.var(yi) + 10 * np.max(vi), 1e-6)
    res = optimize.minimize_scalar(_reml_negll, bounds=(0, hi), args=(yi, vi), method="bounded",
                                   options={"xatol": 1e-12})
    if _reml_negll(res.x, yi, vi) < _reml_negll(t2, yi, vi) - 1e-9:
        t2 = res.x
    return float(t2)


def tau2_se_reml(t2, yi, vi):
    w = 1 / (vi + t2)
    P = np.diag(w) - np.outer(w, w) / np.sum(w)
    return math.sqrt(2 / np.trace(P @ P))


def rma(yi, vi, method="REML", labels=None, test="z", level=0.95):
    """Random-effects (REML or DL) or fixed-effect ('FE') model."""
    yi, vi = np.asarray(yi, float), np.asarray(vi, float)
    k = len(yi)
    mu_fe, w_fe, Q = _fe(yi, vi)
    if method == "FE":
        t2 = 0.0
    elif method == "DL":
        t2 = tau2_dl(yi, vi)
    else:
        t2 = tau2_reml(yi, vi)
    w = 1 / (vi + t2)
    mu = float(np.sum(w * yi) / np.sum(w))
    se = math.sqrt(1 / np.sum(w))
    if test == "knha" and k > 1:  # Knapp and Hartung adjustment
        s2 = float(np.sum(w * (yi - mu) ** 2) / (k - 1))
        se = se * math.sqrt(max(s2, 1e-12))
        crit = stats.t.ppf(1 - (1 - level) / 2, k - 1)
        zval = mu / se
        p = 2 * stats.t.sf(abs(zval), k - 1)
    else:
        crit = stats.norm.ppf(1 - (1 - level) / 2)
        zval = mu / se
        p = 2 * stats.norm.sf(abs(zval))
    s2_typ = (k - 1) * np.sum(w_fe) / (np.sum(w_fe) ** 2 - np.sum(w_fe ** 2)) if k > 1 else float("nan")
    I2 = 100 * t2 / (t2 + s2_typ) if k > 1 else 0.0
    H2 = (t2 + s2_typ) / s2_typ if k > 1 else 1.0
    pi_half = crit * math.sqrt(se ** 2 + t2)
    return MAResult(k=k, estimate=mu, se=se, ci=(mu - crit * se, mu + crit * se), z=zval, p=p, tau2=t2,
                    tau2_se=tau2_se_reml(t2, yi, vi) if method == "REML" else None,
                    Q=Q, Q_df=k - 1, Q_p=float(stats.chi2.sf(Q, k - 1)) if k > 1 else float("nan"),
                    I2=float(I2), H2=float(H2), pi=(mu - pi_half, mu + pi_half),
                    method=method + (" (Knapp-Hartung)" if test == "knha" else ""),
                    weights=w / np.sum(w) * 100, yi=yi, vi=vi, labels=labels, test=test)


# ---------------------------------------------------------- bias tests
def egger(yi, vi):
    """Egger's regression test: standard normal deviate on precision."""
    yi, vi = np.asarray(yi, float), np.asarray(vi, float)
    sei = np.sqrt(vi)
    if len(yi) < 3:
        return {"intercept": float("nan"), "se": float("nan"), "t": float("nan"), "p": float("nan")}
    y = yi / sei
    x = 1 / sei
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    df = len(y) - 2
    s2 = resid @ resid / df
    cov = s2 * np.linalg.inv(X.T @ X)
    se = math.sqrt(cov[0, 0])
    t = beta[0] / se
    return {"intercept": float(beta[0]), "se": se, "t": float(t), "df": df, "p": float(2 * stats.t.sf(abs(t), df))}


def failsafe_n(yi, vi, alpha=0.05):
    """Rosenthal's fail-safe N."""
    zi = np.asarray(yi) / np.sqrt(vi)
    k = len(zi)
    za = stats.norm.ppf(1 - alpha / 2)
    return max(0, int(math.floor((zi.sum() ** 2) / za ** 2 - k)))


def trimfill(yi, vi, method="REML", maxiter=100):
    """Duval and Tweedie's trim-and-fill (L0 estimator), side chosen from Egger's sign."""
    yi, vi = np.asarray(yi, float), np.asarray(vi, float)
    k = len(yi)
    side = "left" if egger(yi, vi)["intercept"] > 0 else "right"
    sign = 1 if side == "left" else -1  # flip so missing studies are always on the left
    y = sign * yi
    order = np.argsort(y)
    y, v = y[order], vi[order]
    k0 = 0
    for _ in range(maxiter):
        keep = slice(0, k - k0)
        mu = rma(y[keep], v[keep], method).estimate
        dev = y - mu
        ranks = stats.rankdata(np.abs(dev))
        Tn = np.sum(ranks[dev > 0])
        k0_new = max(0, int(round((4 * Tn - k * (k + 1)) / (2 * k - 1))))
        if k0_new == k0:
            break
        k0 = min(k0_new, k - 2)
    if k0 == 0:
        res = rma(yi, vi, method)
        return {"k0": 0, "side": side, "adjusted": res, "filled_y": np.array([]), "filled_v": np.array([])}
    mu = rma(y[: k - k0], v[: k - k0], method).estimate
    fill_y = 2 * mu - y[k - k0:]
    fill_v = v[k - k0:]
    allr = rma(np.r_[yi, sign * fill_y], np.r_[vi, fill_v], method)
    return {"k0": k0, "side": side, "adjusted": allr, "filled_y": sign * fill_y, "filled_v": fill_v}


def leave_one_out(yi, vi, labels, method="REML"):
    rows = []
    for i in range(len(yi)):
        m = np.ones(len(yi), bool)
        m[i] = False
        r = rma(np.asarray(yi)[m], np.asarray(vi)[m], method)
        rows.append({"Study left out": labels[i], "Estimate": r.estimate, "CI lower": r.ci[0],
                     "CI upper": r.ci[1], "tau2": r.tau2, "I2 (%)": r.I2})
    return rows


def subgroup(yi, vi, groups, method="REML"):
    """Random-effects model per subgroup, plus the Q-between test."""
    yi, vi, groups = np.asarray(yi, float), np.asarray(vi, float), np.asarray(groups)
    rows, est, var = [], [], []
    for g in sorted(set(groups)):
        m = groups == g
        if m.sum() < 2:
            continue
        r = rma(yi[m], vi[m], method)
        rows.append({"Subgroup": g, **r.as_dict()})
        est.append(r.estimate)
        var.append(r.se ** 2)
    qb = qb_p = float("nan")
    if len(est) >= 2:
        est, var = np.array(est), np.array(var)
        w = 1 / var
        mu = np.sum(w * est) / np.sum(w)
        qb = float(np.sum(w * (est - mu) ** 2))
        qb_p = float(stats.chi2.sf(qb, len(est) - 1))
    return rows, {"Q_between": qb, "df": len(rows) - 1, "p": qb_p}


def meta_regression(yi, vi, x, method="REML"):
    """Mixed-effects meta-regression on one continuous moderator (method of moments for tau2)."""
    yi, vi, x = np.asarray(yi, float), np.asarray(vi, float), np.asarray(x, float)
    X = np.column_stack([np.ones_like(x), x])

    def fit(t2):
        W = np.diag(1 / (vi + t2))
        cov = np.linalg.inv(X.T @ W @ X)
        b = cov @ X.T @ W @ yi
        return b, cov, W

    b0, _, W0 = fit(0)
    QE = float((yi - X @ b0) @ W0 @ (yi - X @ b0))
    P = W0 - W0 @ X @ np.linalg.inv(X.T @ W0 @ X) @ X.T @ W0
    t2 = max(0.0, (QE - (len(yi) - 2)) / np.trace(P))
    b, cov, _ = fit(t2)
    se = np.sqrt(np.diag(cov))
    z = b / se
    return {"intercept": b[0], "slope": b[1], "slope_se": se[1], "z": z[1],
            "p": float(2 * stats.norm.sf(abs(z[1]))), "tau2": t2, "QE": QE, "QE_df": len(yi) - 2}
