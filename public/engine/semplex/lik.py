"""Likelihood engine with mean structures (SEMplex 2.0): normal-theory ML with means, FIML for incomplete data,
robust MLR and MLM tests, and multigroup models with equality constraints (measurement invariance).

Conventions follow lavaan (complete data: expected information; FIML and MLR: observed information; Yuan-Bentler
"mplus" scaled test; chi-square = 2 (logl_unrestricted - logl_model)). From-scratch implementation, MIT license.
"""
import math

import numpy as np
from scipy import optimize, sparse, stats

from . import i18n as I18N
from . import sem as S

LOG2PI = math.log(2.0 * math.pi)


# --------------------------------------------------------------------------- data of one group
class GroupData:
    """Rows of one group (NaN = missing), grouped into missingness patterns with sufficient statistics."""

    def __init__(self, X, name=None):
        X = np.asarray(X, float)
        keep = ~np.all(np.isnan(X), axis=1)
        self.n_dropped_empty = int((~keep).sum())
        X = X[keep]
        self.X, self.name = X, name
        self.n, self.p = X.shape
        miss = np.isnan(X)
        self.complete = not bool(miss.any())
        uniq, inv = np.unique(miss, axis=0, return_inverse=True)
        inv = np.asarray(inv).ravel()
        self.patterns = []
        for u in range(len(uniq)):
            rows = np.flatnonzero(inv == u)
            o = np.flatnonzero(~uniq[u])
            Xo = X[np.ix_(rows, o)]
            m = Xo.mean(axis=0)
            Z = Xo - m
            self.patterns.append({"o": o, "rows": rows, "n": len(rows), "mean": m, "cov": Z.T @ Z / len(rows), "full": len(o) == self.p})
        self.coverage = (~miss).mean(axis=0)

    def moments(self):
        """Sample mean and covariance (divisor n) of a complete group."""
        m = self.X.mean(axis=0)
        Z = self.X - m
        return m, Z.T @ Z / self.n


def _vech_pairs(p):
    return [(i, j) for j in range(p) for i in range(j, p)]


def _dup_sparse(m):
    """Duplication matrix (m*m x m(m+1)/2) for the column-major vech ordering used throughout."""
    rows, cols, vals = [], [], []
    for c, (i, j) in enumerate(_vech_pairs(m)):
        rows.append(i * m + j); cols.append(c); vals.append(1.0)
        if i != j:
            rows.append(j * m + i); cols.append(c); vals.append(1.0)
    return sparse.csr_matrix((vals, (rows, cols)), shape=(m * m, m * (m + 1) // 2))


_DUP = {}


def _dup(m):
    if m not in _DUP:
        _DUP[m] = _dup_sparse(m)
    return _DUP[m]


# --------------------------------------------------------------------------- saturated model (h1)
def em_saturated(gd, tol=1e-11, maxit=20000):
    """Unrestricted (mu, Sigma) by ML for incomplete data (EM); sample moments when the group is complete."""
    if gd.complete:
        return gd.moments()
    p = gd.p
    X = gd.X
    mu = np.nanmean(X, axis=0)
    Sig = np.diag(np.nanvar(X, axis=0) + 1e-6)
    for it in range(maxit):
        sx = np.zeros(p)
        sxx = np.zeros((p, p))
        for pat in gd.patterns:
            o, nR = pat["o"], pat["n"]
            mis = np.setdiff1d(np.arange(p), o)
            if len(mis) == 0:
                sx += nR * pat["mean"]
                sxx += nR * (pat["cov"] + np.outer(pat["mean"], pat["mean"]))
                continue
            Soo = Sig[np.ix_(o, o)]
            Smo = Sig[np.ix_(mis, o)]
            Bm = np.linalg.solve(Soo, Smo.T).T                     # |mis| x |o|
            Tm = np.zeros((p, len(o)))
            Tm[o, np.arange(len(o))] = 1.0
            Tm[mis, :] = Bm
            c = np.zeros(p)
            c[mis] = mu[mis] - Bm @ mu[o]
            xm = Tm @ pat["mean"] + c
            Cmm = np.zeros((p, p))
            Cmm[np.ix_(mis, mis)] = Sig[np.ix_(mis, mis)] - Bm @ Smo.T
            second = Tm @ (pat["cov"] + np.outer(pat["mean"], pat["mean"])) @ Tm.T + np.outer(c, Tm @ pat["mean"]) + np.outer(Tm @ pat["mean"], c) + np.outer(c, c)
            sx += nR * xm
            sxx += nR * (second + Cmm)
        mu_new = sx / gd.n
        Sig_new = sxx / gd.n - np.outer(mu_new, mu_new)
        Sig_new = (Sig_new + Sig_new.T) / 2
        delta = max(np.max(np.abs(mu_new - mu)), np.max(np.abs(Sig_new - Sig)))
        mu, Sig = mu_new, Sig_new
        if delta < tol:
            break
    return mu, Sig


def loglik_group(gd, mu, Sigma):
    """Sum over rows of the normal log-likelihood with the observed part of (mu, Sigma)."""
    ll = 0.0
    for pat in gd.patterns:
        o = pat["o"]
        So = Sigma[np.ix_(o, o)]
        L = np.linalg.cholesky(So)
        logdet = 2 * np.sum(np.log(np.diag(L)))
        d = pat["mean"] - mu[o]
        Q = pat["cov"] + np.outer(d, d)
        ll += -0.5 * pat["n"] * (len(o) * LOG2PI + logdet + np.sum(np.linalg.inv(So) * Q))
    return float(ll)


# --------------------------------------------------------------------------- objective of one group
def _moments(spec, theta):
    A, Sm = spec.matrices(theta)
    B = np.linalg.inv(np.eye(spec.m) - A)
    FB = spec.F @ B
    return FB @ Sm @ FB.T, FB @ spec.mvec(theta)


def group_f_grad(spec, theta, gd, want_grad=True):
    """f = -2 loglik / n_g (constants included) and its gradient with respect to the group's free parameters."""
    Sigma, mu = _moments(spec, theta)
    q = spec.q
    f = 0.0
    g = np.zeros(q)
    if want_grad:
        dS = S.dsigma(spec, theta)
        dM = S.dmu(spec, theta)
    for pat in gd.patterns:
        o = pat["o"]
        w = pat["n"] / gd.n
        So = Sigma if pat["full"] else Sigma[np.ix_(o, o)]
        try:
            L = np.linalg.cholesky(So)
        except np.linalg.LinAlgError:
            return 1e10, g
        logdet = 2 * np.sum(np.log(np.diag(L)))
        Si = np.linalg.inv(So)
        d = pat["mean"] - mu[o]
        Q = pat["cov"] + np.outer(d, d)
        f += w * (len(o) * LOG2PI + logdet + np.sum(Si * Q))
        if want_grad:
            G = Si - Si @ Q @ Si
            h = -2.0 * (Si @ d)
            dSo = dS if pat["full"] else dS[:, o[:, None], o]
            dMo = dM if pat["full"] else dM[:, o]
            g += w * (dSo.reshape(q, -1) @ G.ravel() + dMo @ h)
    return f, g


def group_scores(spec, theta, gd):
    """Casewise scores of the log-likelihood with respect to the group's free parameters (n x q), rows as in gd.X."""
    Sigma, mu = _moments(spec, theta)
    dS = S.dsigma(spec, theta)
    dM = S.dmu(spec, theta)
    out = np.zeros((gd.n, spec.q))
    for pat in gd.patterns:
        o, R = pat["o"], pat["rows"]
        So = Sigma if pat["full"] else Sigma[np.ix_(o, o)]
        Si = np.linalg.inv(So)
        Z = (gd.X[np.ix_(R, o)] - mu[o]) @ Si
        dSo = dS if pat["full"] else dS[:, o][:, :, o]
        dMo = dM if pat["full"] else dM[:, o]
        t1 = -0.5 * np.einsum("ij,kij->k", Si, dSo)
        t3 = Z @ dMo.T
        t2 = np.empty((len(R), spec.q))
        for k in range(spec.q):
            t2[:, k] = 0.5 * np.einsum("ni,ni->n", Z @ dSo[k], Z)
        out[R] = t1 + t2 + t3
    return out


def expected_info_group(spec, theta):
    """Per-observation expected information (complete data, normal theory) including the mean part."""
    Sigma, _ = _moments(spec, theta)
    Si = np.linalg.inv(Sigma)
    dS = S.dsigma(spec, theta)
    dM = S.dmu(spec, theta)
    M = np.einsum("ab,kbc->kac", Si, dS)
    return dM @ Si @ dM.T + 0.5 * np.einsum("kab,lba->kl", M, M)


# --------------------------------------------------------------------------- model with one or more groups
class Model:
    def __init__(self, specs, gds, idx, q):
        self.specs, self.gds, self.idx, self.q = specs, gds, idx, q
        self.G = len(specs)
        self.N = sum(gd.n for gd in gds)
        self.w = [gd.n / self.N for gd in gds]

    def theta_g(self, theta, g):
        return theta[self.idx[g]]

    def F(self, theta, want_grad=True):
        F = 0.0
        grad = np.zeros(self.q)
        for g in range(self.G):
            f, gr = group_f_grad(self.specs[g], theta[self.idx[g]], self.gds[g], want_grad)
            if f >= 1e9:
                return 1e10, grad
            F += self.w[g] * f
            if want_grad:
                np.add.at(grad, self.idx[g], self.w[g] * gr)
        return F, grad

    def hessian(self, theta, rel=1e-5):
        H = np.zeros((self.q, self.q))
        for k in range(self.q):
            h = rel * max(1.0, abs(theta[k]))
            tp, tm = theta.copy(), theta.copy()
            tp[k] += h
            tm[k] -= h
            H[:, k] = (self.F(tp)[1] - self.F(tm)[1]) / (2 * h)
        return (H + H.T) / 2

    def expected_info(self, theta):
        I = np.zeros((self.q, self.q))
        for g in range(self.G):
            Ig = expected_info_group(self.specs[g], theta[self.idx[g]])
            ix = self.idx[g]
            np.add.at(I, (ix[:, None], ix[None, :]), self.w[g] * Ig)
        return I

    def scores_by_group(self, theta):
        out = []
        for g in range(self.G):
            sg = group_scores(self.specs[g], theta[self.idx[g]], self.gds[g])
            full = np.zeros((self.gds[g].n, self.q))
            for k in range(sg.shape[1]):
                full[:, self.idx[g][k]] += sg[:, k]
            out.append(full)
        return out


def optimize_model(model, th0, want_hessian=False):
    """L-BFGS followed by Newton polishing. Returns (theta, f, converged, iterations, H); H is the numerical Hessian of f at the
    optimum when want_hessian is True (it is reused for the observed information), otherwise None."""
    fun = lambda t: model.F(t)
    res = optimize.minimize(fun, th0, jac=True, method="L-BFGS-B", options={"maxiter": 20000, "maxfun": 60000, "ftol": 1e-15, "gtol": 1e-10, "maxcor": 40})
    th, iters = res.x, int(res.nit)
    H = None
    for _ in range(6):
        f, g = fun(th)
        if np.max(np.abs(g)) < 1e-8:
            break
        H = model.hessian(th)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        t, ok = 1.0, False
        while t > 1e-4:
            tn = th - t * step
            if fun(tn)[0] <= f + 1e-14:
                ok = True
                break
            t /= 2
        if not ok:
            break
        th = tn
        iters += 1
        H = None                      # theta moved: the Hessian no longer belongs to it
    f, g = fun(th)
    if want_hessian and H is None:
        H = model.hessian(th)
    return th, float(f), bool(f < 1e9 and np.max(np.abs(g)) < 1e-5), iters, (H if want_hessian else None)


# --------------------------------------------------------------------------- unstructured model: information and scores
def h1_info_scores(gd, mu, Sig, return_scores=False):
    """Observed information per observation (A1) and cross-product of casewise scores (B1) of the unstructured
    model with parameters (mu, vech Sigma), at (mu, Sig); works for complete and incomplete groups."""
    p = gd.p
    pairs = _vech_pairs(p)
    pidx = {pr: i for i, pr in enumerate(pairs)}
    d = p + len(pairs)
    A = np.zeros((d, d))
    Sc = np.zeros((gd.n, d))
    for pat in gd.patterns:
        o, R, nR = pat["o"], pat["rows"], pat["n"]
        m = len(o)
        So = Sig[np.ix_(o, o)]
        Si = np.linalg.inv(So)
        Z = (gd.X[np.ix_(R, o)] - mu[o]) @ Si
        zbar = Z.mean(axis=0)
        ZZ = Z.T @ Z / nR
        lp = _vech_pairs(m)
        ia = np.array([a for a, b in lp])
        ib = np.array([b for a, b in lp])
        gcols = p + np.array([pidx[(o[a], o[b])] for a, b in lp])
        off = (ia != ib).astype(float)
        Dm = _dup(m)
        Hmm = 2.0 * Si
        Hms = 2.0 * (Si[:, ia] * zbar[ib] + Si[:, ib] * zbar[ia] * off)
        K = -np.kron(Si, Si) + 2.0 * np.kron(ZZ, Si)
        Hss = Dm.T @ ((Dm.T @ K.T).T)
        Hss = np.asarray(Hss)
        Hss = (Hss + Hss.T) / 2
        cols = np.concatenate([o, gcols])
        Hp = np.block([[Hmm, Hms], [Hms.T, Hss]])
        A[np.ix_(cols, cols)] += (nR / gd.n) * 0.5 * Hp
        wgt = np.where(off > 0, 1.0, 0.5)
        sg = -Si[ia, ib] * wgt + Z[:, ia] * Z[:, ib] * wgt
        Sc[np.ix_(R, o)] = Z
        Sc[np.ix_(R, gcols)] = sg
    if return_scores:
        return A, Sc.T @ Sc / gd.n, Sc
    return A, Sc.T @ Sc / gd.n


def _trace_ratio(B, A):
    try:
        return float(np.sum(B * np.linalg.inv(A).T))
    except np.linalg.LinAlgError:
        return float(np.sum(B * np.linalg.pinv(A).T))


def adf_gamma(X):
    """Asymptotic covariance of the sample (means, vech covariances) without normality (per observation)."""
    n, p = X.shape
    Z = X - X.mean(axis=0)
    pairs = _vech_pairs(p)
    ii = np.array([i for i, j in pairs])
    jj = np.array([j for i, j in pairs])
    Y = np.hstack([X, Z[:, ii] * Z[:, jj]])
    Yc = Y - Y.mean(axis=0)
    return Yc.T @ Yc / n


def nt_weight(Sigma):
    """Normal-theory weight matrix for (means, vech covariances)."""
    p = Sigma.shape[0]
    Si = np.linalg.inv(Sigma)
    Dm = _dup(p)
    Vc = 0.5 * np.asarray(Dm.T @ ((Dm.T @ np.kron(Si, Si).T).T))
    m = Vc.shape[0]
    V = np.zeros((p + m, p + m))
    V[:p, :p] = Si
    V[p:, p:] = (Vc + Vc.T) / 2
    return V


def delta_stack(spec, theta, idx, q):
    """Jacobian of (mu, vech Sigma) with respect to the global parameter vector for one group: (p + p*, q)."""
    p = spec.p
    pairs = _vech_pairs(p)
    ii = np.array([i for i, j in pairs])
    jj = np.array([j for i, j in pairs])
    dS = S.dsigma(spec, theta)
    dM = S.dmu(spec, theta)
    out = np.zeros((p + len(pairs), q))
    block = np.hstack([dM, dS[:, ii, jj]])        # (q_g, d)
    for k in range(spec.q):
        out[:, idx[k]] += block[k]
    return out


# --------------------------------------------------------------------------- independence (baseline) model, closed form
def baseline_group(gd, mu_sat, Sig_sat):
    """Independence model with free means and variances (available cases): loglik, scores, information."""
    p = gd.p
    X = gd.X
    obs = ~np.isnan(X)
    nj = obs.sum(axis=0).astype(float)
    mu = np.nansum(X, axis=0) / nj
    var = np.nansum((X - mu) ** 2, axis=0) / nj
    ll = float(np.sum(-0.5 * nj * (LOG2PI + np.log(var) + 1.0)))
    Z = np.where(obs, X - mu, 0.0)
    s_mu = Z / var
    s_var = np.where(obs, 0.5 * (Z ** 2 / var ** 2 - 1.0 / var), 0.0)
    Sc = np.hstack([s_mu, s_var])
    B0 = Sc.T @ Sc / gd.n
    Einfo = np.concatenate([(nj / gd.n) / var, (nj / gd.n) / (2 * var ** 2)])
    return {"loglik": ll, "mu": mu, "var": var, "B0": B0, "E": np.diag(Einfo), "nj": nj}


def baseline_sb_group(gd, bg):
    """Satorra-Bentler trace pieces of the independence model for a complete group (means and variances)."""
    p = gd.p
    var = bg["var"]
    Sb = np.diag(var)
    V = nt_weight(Sb)
    pairs = _vech_pairs(p)
    d = p + len(pairs)
    Dl = np.zeros((d, 2 * p))
    for j in range(p):
        Dl[j, j] = 1.0
        Dl[p + pairs.index((j, j)), p + j] = 1.0
    Gam = adf_gamma(gd.X)
    return V, Dl, Gam


# --------------------------------------------------------------------------- constraints across groups
import re as _re

_EQUAL_TYPES = ("loadings", "intercepts", "means", "residuals", "residual.covariances", "lv.variances", "lv.covariances", "regressions")


def _ptype(spec, prm):
    op, lhs, rhs = prm["op"], prm["lhs"], prm["rhs"]
    if op == "=~":
        return "loadings"
    if op == "~":
        return "regressions"
    if op == "~1":
        return "means" if lhs in spec.lat else "intercepts"
    if lhs == rhs:
        return "lv.variances" if lhs in spec.lat else "residuals"
    return "lv.covariances" if (lhs in spec.lat and rhs in spec.lat) else "residual.covariances"


def _partial_keys(items):
    """lavaan group.partial strings ('F=~x3', 'x3~1', 'x1~~x1', 'y~F') -> set of (lhs, op, rhs)."""
    out = set()
    for it in items or ():
        m = _re.match(r"^\s*([A-Za-z_.][A-Za-z0-9_.]*)\s*(=~|~~|~)\s*([A-Za-z_.][A-Za-z0-9_.]*|1)\s*$", it)
        if not m:
            raise S.ModelError(I18N.T("Nie rozpoznano parametru „{p0}” w liście parametrów swobodnych.", p0=it))
        lhs, op, rhs = m.groups()
        out.add((lhs, "~1" if (op == "~" and rhs == "1") else op, rhs))
    return out


def build_model(text, data, group=None, equal=(), partial=(), missing="listwise", std_lv=False, names=None, levels=None):
    """Specs, data and parameter mapping for a (multi)group model. `equal`: lavaan group.equal types."""
    cols = list(names) if names is not None else [c for c in data.columns if c != group]
    probe = S.Spec(text, cols, std_lv=std_lv, meanstructure=True)
    obs = probe.obs
    for e in equal:
        if e not in _EQUAL_TYPES:
            raise S.ModelError(I18N.T("Nieznany typ ograniczenia równości: {p0}.", p0=e))
    if group is None:
        parts = [(None, data[obs])]
    else:
        lv = list(levels) if levels is not None else list(dict.fromkeys(data[group].dropna().tolist()))
        parts = [(l, data.loc[data[group] == l, obs]) for l in lv]
    G = len(parts)
    free_means = "intercepts" in equal and G > 1
    specs, gds = [], []
    for g, (lab, sub) in enumerate(parts):
        if missing != "fiml":
            sub = sub.dropna()
        specs.append(S.Spec(text, cols, std_lv=std_lv, meanstructure=True, latent_means_free=bool(free_means and g > 0)))
        gds.append(GroupData(sub.to_numpy(float), name=lab))
    pk = _partial_keys(partial)
    gid, idx = {}, []
    for g, spec in enumerate(specs):
        ix = np.zeros(spec.q, int)
        rep = {}
        for prm in spec.params:
            if prm["k"] is not None and prm["k"] not in rep:
                rep[prm["k"]] = prm
        for k, prm in rep.items():
            key = (prm["lhs"], prm["op"], prm["rhs"])
            shared = G > 1 and _ptype(spec, prm) in equal and key not in pk
            gk = ("s", key) if shared else ("g", g, key)
            ix[k] = gid.setdefault(gk, len(gid))
        idx.append(ix)
    return Model(specs, gds, idx, len(gid)), obs


# --------------------------------------------------------------------------- fit measures
def _rmsea_ci(T, df, N, G, level=0.90):
    if df <= 0:
        return (float("nan"), float("nan"))

    def lam_for(prob):
        if stats.chi2.cdf(T, df) < prob:
            return 0.0
        f = lambda lam: stats.ncx2.cdf(T, df, lam) - prob if lam > 0 else stats.chi2.cdf(T, df) - prob
        hi = max(T, 1.0)
        while f(hi) > 0:
            hi *= 2
            if hi > 1e7:
                break
        return optimize.brentq(f, 1e-10, hi)

    lo = lam_for((1 + level) / 2)
    up = lam_for((1 - level) / 2)
    return (math.sqrt(G * lo / (N * df)), math.sqrt(G * up / (N * df)))


def _indices(T, df, Tb, dfb, N, G):
    cfi = 1 - max(T - df, 0) / max(T - df, Tb - dfb, 1e-12) if (Tb - dfb > 0 or T - df > 0) else 1.0
    tli = ((Tb / dfb) - (T / df)) / ((Tb / dfb) - 1) if df > 0 and dfb > 0 else float("nan")
    rmsea = math.sqrt(G * max(T - df, 0) / (df * N)) if df > 0 else 0.0
    return min(cfi, 1.0), tli, rmsea


class LFit:
    pass


def _srmr(lf):
    num, tot = 0.0, 0.0
    for g in range(lf.G):
        spec = lf.model.specs[g]
        Sigma, mu = _moments(spec, lf.theta[lf.model.idx[g]])
        ms, Ss = lf.sat[g]
        sd = np.sqrt(np.diag(Ss))
        E = (Ss - Sigma) / np.outer(sd, sd)
        iu = np.tril_indices(spec.p)
        ssq = float(np.sum(E[iu] ** 2))
        cnt = spec.p * (spec.p + 1) / 2
        if spec.meanstructure:
            ssq += float(np.sum(((ms - mu) / sd) ** 2))
            cnt += spec.p
        num += lf.model.w[g] * math.sqrt(ssq / cnt)   # lavaan: weighted mean of the group SRMRs
    return num


def fit(text, data, group=None, estimator="ML", missing="listwise", equal=(), partial=(), std_lv=False, se=True,
        names=None, levels=None, theta0=None):
    """Estimates a (multigroup) model with a mean structure. estimator: ML, MLM (complete data) or MLR;
    missing: 'listwise' or 'fiml'. Returns an LFit."""
    warns = []
    est = estimator
    if group is not None and group not in data.columns:
        raise S.ModelError(I18N.T("Zmienna grupująca „{p0}” nie występuje w danych.", p0=group))
    if est not in ("ML", "MLM", "MLR"):
        raise S.ModelError(I18N.T("Nieobsługiwany estymator: {p0}.", p0=est))
    model, obs = build_model(text, data, group, equal, partial, missing, std_lv, names, levels)
    for gd in model.gds:
        if gd.n_dropped_empty:
            warns.append(I18N.T("Pominięto {p0} wierszy bez żadnej obserwacji w grupie {p1}.", p0=gd.n_dropped_empty, p1=gd.name if gd.name is not None else 1))
    complete = all(gd.complete for gd in model.gds)
    if est == "MLM" and not complete:
        est = "MLR"
        warns.append(I18N.T("MLM wymaga danych kompletnych; użyto MLR."))
    G, N = model.G, model.N
    if any(gd.n < 3 for gd in model.gds):
        raise S.ModelError(I18N.T("Grupa ma mniej niż 3 obserwacje."))
    if group is not None and group in data.columns and int(data[group].isna().sum()):
        warns.append(I18N.T("Pominięto {p0} wierszy z brakiem wartości zmiennej grupującej.", p0=int(data[group].isna().sum())))
    for gd in model.gds:
        where = (I18N.T(" w grupie {p1}", p1=gd.name if gd.name is not None else 1)) if G > 1 else ""
        for j, v in enumerate(obs):
            col = gd.X[:, j]
            col = col[~np.isnan(col)]
            if col.size < 2:
                raise S.ModelError(I18N.T("Zmienna {p0} ma mniej niż dwie obserwacje{p1}.", p0=v, p1=where))
            if float(np.ptp(col)) == 0.0:
                raise S.ModelError(I18N.T("Zmienna {p0} jest stała{p1}.", p0=v, p1=where))
    sat = [em_saturated(gd) for gd in model.gds]
    ll_h1 = sum(loglik_group(gd, m, s) for gd, (m, s) in zip(model.gds, sat))
    if theta0 is None:
        acc, cnt = np.zeros(model.q), np.zeros(model.q)
        for g in range(G):
            tg = S.start_values(model.specs[g], sat[g][1], sat[g][0])
            np.add.at(acc, model.idx[g], tg)
            np.add.at(cnt, model.idx[g], 1.0)
        theta0 = acc / np.maximum(cnt, 1)
    for g in range(G):
        if model.specs[g].df() < 0 and G == 1:
            raise S.ModelError(I18N.T("Model nie jest identyfikowany: {p0} parametrów przy {p1} momentach (df = {p2}).", p0=model.specs[g].q, p1=model.specs[g].moments(), p2=model.specs[g].df()))
    need_h = est == "MLR" or (est == "ML" and not complete)
    theta, f, converged, iters, H0 = optimize_model(model, theta0, want_hessian=bool(need_h and se))
    ll_h0 = -0.5 * N * f
    T = max(2 * (ll_h1 - ll_h0), 0.0)
    df = sum(sp.moments() for sp in model.specs) - model.q
    lf = LFit()
    lf.model, lf.theta, lf.G, lf.N, lf.q, lf.df, lf.chi2 = model, theta, G, N, model.q, int(df), float(T)
    lf.sat, lf.obs, lf.estimator, lf.requested_estimator, lf.missing = sat, obs, est, estimator, missing
    lf.converged, lf.iterations, lf.fmin, lf.warnings = converged, iters, float(f), warns
    lf.equal, lf.partial, lf.group = tuple(equal), tuple(partial), group
    lf.loglik, lf.loglik_h1 = float(ll_h0), float(ll_h1)
    lf.npar = model.q
    lf.pvalue = float(stats.chi2.sf(T, df)) if df > 0 else float("nan")
    # baseline (independence) model, separate parameters in every group
    bases = [baseline_group(gd, *s) for gd, s in zip(model.gds, sat)]
    Tb = max(2 * (ll_h1 - sum(b["loglik"] for b in bases)), 0.0)
    dfb = sum(sp.p * (sp.p - 1) // 2 for sp in model.specs)
    lf.chi2_base, lf.df_base = float(Tb), int(dfb)
    # standard errors, scaling factors
    lf.scale = 1.0
    lf.scale_base = None
    acov = None
    if se and model.q:
        try:
            if est == "ML":
                E = model.expected_info(theta) if complete else 0.5 * (H0 if H0 is not None else model.hessian(theta))
                acov = np.linalg.inv(E) / N
            elif est == "MLM":
                acov, lf.scale, lf.scale_base = _sb_pieces(model, theta, bases, df, dfb)
            else:
                acov, lf.scale, lf.scale_base = _yb_pieces(model, theta, sat, bases, df, dfb, H0)
        except np.linalg.LinAlgError:
            warns.append(I18N.T("Macierz informacji jest osobliwa - model może być nieidentyfikowany empirycznie."))
            acov = None
    lf.acov = acov
    lf.se = np.sqrt(np.clip(np.diag(acov), 0, None)) if acov is not None else np.full(model.q, np.nan)
    # fit indices
    cfi, tli, rmsea = _indices(T, df, Tb, dfb, N, G)
    lo, hi = _rmsea_ci(T, df, N, G)
    pclose = float(1 - stats.ncx2.cdf(T, df, 0.05 ** 2 * N * df / G)) if df > 0 else float("nan")
    k = model.q
    lf.aic = float(-2 * ll_h0 + 2 * k)
    lf.bic = float(-2 * ll_h0 + k * math.log(N))
    lf.abic = float(-2 * ll_h0 + k * math.log((N + 2) / 24))
    lf.fit = {"chi2": float(T), "df": int(df), "pvalue": lf.pvalue, "cfi": cfi, "tli": tli, "rmsea": rmsea, "rmsea_lo": lo, "rmsea_hi": hi,
              "pclose": pclose, "srmr": _srmr(lf), "aic": lf.aic, "bic": lf.bic, "abic": lf.abic, "loglik": lf.loglik, "npar": k,
              "chi2_base": float(Tb), "df_base": int(dfb), "n": N, "n_groups": G, "group_n": [gd.n for gd in model.gds]}
    if est in ("MLM", "MLR") and lf.scale_base:
        Ts, Tbs = T / lf.scale, Tb / lf.scale_base
        cfis, tlis, rmseas = _indices(Ts, df, Tbs, dfb, N, G)
        los, his = _rmsea_ci(Ts, df, N, G)
        lf.fit.update({"chi2_scaled": float(Ts), "scaling": float(lf.scale), "pvalue_scaled": float(stats.chi2.sf(Ts, df)) if df > 0 else float("nan"),
                       "cfi_scaled": cfis, "tli_scaled": tlis, "rmsea_scaled": rmseas, "rmsea_lo_scaled": los, "rmsea_hi_scaled": his,
                       "scaling_base": float(lf.scale_base), "chi2_base_scaled": float(Tbs)})
    _finish(lf)
    return lf


def _yb_pieces(model, theta, sat, bases, df, dfb, H0=None):
    """Huber-White covariance of the estimates and Yuan-Bentler (Mplus) scaling factors."""
    N = model.N
    E = 0.5 * (H0 if H0 is not None else model.hessian(theta))
    Einv = np.linalg.inv(E)
    scs = model.scores_by_group(theta)
    B0 = sum(model.w[g] * (scs[g].T @ scs[g]) / model.gds[g].n for g in range(model.G))
    acov = Einv @ B0 @ Einv / N
    tr_h1 = 0.0
    for g in range(model.G):
        A1, B1 = h1_info_scores(model.gds[g], *sat[g])
        tr_h1 += _trace_ratio(B1, A1)
    tr_h0 = float(np.sum(B0 * Einv.T))
    c = (tr_h1 - tr_h0) / df if df > 0 else 1.0
    tr_b = 0.0
    for b in bases:
        tr_b += _trace_ratio(b["B0"], b["E"])
    cb = (tr_h1 - tr_b) / dfb if dfb > 0 else 1.0
    return acov, float(c), float(cb)


def _sb_pieces(model, theta, bases, df, dfb):
    """Satorra-Bentler covariance of the estimates and scaling factors for complete data."""
    N, q = model.N, model.q
    E = np.zeros((q, q))
    M = np.zeros((q, q))
    trVG = 0.0
    for g in range(model.G):
        spec, gd = model.specs[g], model.gds[g]
        tg = theta[model.idx[g]]
        Sigma, _ = _moments(spec, tg)
        V = nt_weight(Sigma)
        Dl = delta_stack(spec, tg, model.idx[g], q)
        Gam = adf_gamma(gd.X)
        w = model.w[g]
        E += w * Dl.T @ V @ Dl
        M += w * Dl.T @ V @ Gam @ V @ Dl
        trVG += float(np.sum(V * Gam.T))
    Einv = np.linalg.inv(E)
    acov = Einv @ M @ Einv / N
    c = (trVG - float(np.sum(M * Einv.T))) / df if df > 0 else 1.0
    tr_total = 0.0
    for g in range(model.G):
        V, Dl, Gam = baseline_sb_group(model.gds[g], bases[g])
        Eb = Dl.T @ V @ Dl
        Mb = Dl.T @ V @ Gam @ V @ Dl
        tr_total += float(np.sum(V * Gam.T)) - float(np.sum(Mb * np.linalg.inv(Eb).T))
    cb = tr_total / dfb if dfb > 0 else 1.0
    return acov, float(c), float(cb)



# --------------------------------------------------------------------------- results
class _GroupView:
    pass


def _finish(lf):
    """Standardized solution, R2 and Heywood checks per group; standard errors of standardized estimates."""
    model = lf.model
    lf.groups = []
    for g in range(lf.G):
        spec = model.specs[g]
        tg = lf.theta[model.idx[g]]
        A, Sm = spec.matrices(tg)
        Bm = np.linalg.inv(np.eye(spec.m) - A)
        o = _GroupView()
        o.spec, o.theta, o.C, o.n, o.name = spec, tg, Bm @ Sm @ Bm.T, model.gds[g].n, model.gds[g].name
        o.Sigma, o.mu = _moments(spec, tg)
        o.std = S.standardized(spec, tg)
        o.heywood = S._heywood(o)
        o.r2 = S._r2(o)
        lf.groups.append(o)
    lf.std_se = None
    if lf.acov is not None:
        fn = lambda t: np.concatenate([S.standardized(model.specs[g], t[model.idx[g]]) for g in range(lf.G)])
        J = S._num_jac(fn, lf.theta)
        sse = np.sqrt(np.clip(np.diag(J @ lf.acov @ J.T), 0, None))
        lf.std_se, pos = [], 0
        for g in range(lf.G):
            m = len(model.specs[g].params)
            lf.std_se.append(sse[pos:pos + m])
            pos += m


def param_rows(lf, ci_level=0.95):
    """Flat parameter table for all groups (group index and label included)."""
    z = stats.norm.ppf(0.5 + ci_level / 2)
    rows = []
    for g, o in enumerate(lf.groups):
        spec = o.spec
        gk = lf.model.idx[g]
        for n, prm in enumerate(spec.params):
            k = prm["k"]
            est = o.theta[k] if k is not None else prm["value"]
            se = float(lf.se[gk[k]]) if (k is not None and lf.acov is not None) else float("nan")
            zv = est / se if (k is not None and se > 0) else float("nan")
            sse = float(lf.std_se[g][n]) if lf.std_se is not None else float("nan")
            std = float(o.std[n])
            rows.append({"group": g, "group_label": o.name if o.name is not None else "", "lhs": prm["lhs"], "op": prm["op"], "rhs": prm["rhs"],
                         "label": prm.get("label") or "", "free": k is not None, "est": float(est), "se": se, "z": float(zv),
                         "p": float(2 * stats.norm.sf(abs(zv))) if (k is not None and se > 0) else float("nan"),
                         "ci_lo": float(est - z * se) if k is not None and se == se else float(est),
                         "ci_hi": float(est + z * se) if k is not None and se == se else float(est),
                         "std": std, "std_se": sse,
                         "std_lo": float(std - z * sse) if (sse == sse and sse > 1e-10) else std,
                         "std_hi": float(std + z * sse) if (sse == sse and sse > 1e-10) else std,
                         "shared": bool(k is not None and sum(1 for h in range(lf.G) if gk[k] in lf.model.idx[h]) > 1)})
    return rows


# --------------------------------------------------------------------------- nested model comparison
def compare(lf0, lf1):
    """Chi-square difference test; lf0 is the more constrained model nested in lf1. For MLM and MLR the scaled
    difference of Satorra and Bentler (2001) is used (as lavTestLRT(method = 'satorra.bentler.2001'))."""
    ddf = lf0.df - lf1.df
    dchi = lf0.chi2 - lf1.chi2
    out = {"ddf": int(ddf), "dchi2_unscaled": float(dchi), "scaled": False, "note": ""}
    if ddf <= 0:
        out.update({"dchi2": float("nan"), "p": float("nan"), "note": "not_nested"})
        return out
    if lf0.estimator in ("MLM", "MLR") and lf0.estimator == lf1.estimator and lf0.scale and lf1.scale:
        cd = (lf0.df * lf0.scale - lf1.df * lf1.scale) / ddf
        out["scaled"] = True
        out["cd"] = float(cd)
        if cd <= 0:
            out.update({"dchi2": float("nan"), "p": float("nan"), "note": "negative_scaling"})
            return out
        d = dchi / cd
    else:
        d = dchi
    out["dchi2"] = float(d)
    out["p"] = float(stats.chi2.sf(d, ddf)) if d == d else float("nan")
    return out


LADDER = {"configural": (), "metric": ("loadings",), "scalar": ("loadings", "intercepts"),
          "strict": ("loadings", "intercepts", "residuals")}


def _pick(fit_dict, key):
    sk = key + "_scaled"
    return fit_dict.get(sk, fit_dict[key])


CHEN_RULES = {"dcfi": -0.010, "drmsea": 0.015, "dsrmr_metric": 0.030, "dsrmr_other": 0.010}


class InvarianceRun:
    """Stepwise fit of the invariance ladder (one level per step) so that the interface can show progress."""

    def __init__(self, text, data, group, levels=("configural", "metric", "scalar", "strict"), estimator="ML", missing="listwise",
                 partial=(), std_lv=False, names=None, group_levels=None, proposals=True):
        if group not in data.columns:
            raise S.ModelError(I18N.T("Zmienna grupująca „{p0}” nie występuje w danych.", p0=group))
        if (len(group_levels) if group_levels is not None else data[group].dropna().nunique()) < 2:
            raise S.ModelError(I18N.T("Zmienna grupująca musi mieć co najmniej dwie wartości."))
        for lv in levels:
            if lv not in LADDER:
                raise S.ModelError(I18N.T("Nieznany poziom inwariancji: {p0}.", p0=lv))
        self.args = dict(text=text, data=data, group=group, estimator=estimator, missing=missing, partial=tuple(partial or ()),
                         std_lv=std_lv, names=names, group_levels=group_levels)
        # proposals: True / "all" (every level), "flagged" (levels whose step is flagged or significant), False (none)
        self.levels, self.proposals = list(levels), proposals
        self.fits, self.done, self.total = {}, 0, len(self.levels)
        self._prop_cache = {}

    def step(self, chunk=1):
        for _ in range(chunk):
            if self.done >= self.total:
                break
            lv = self.levels[self.done]
            a = self.args
            self.fits[lv] = fit(a["text"], a["data"], group=a["group"], estimator=a["estimator"], missing=a["missing"], equal=LADDER[lv],
                                partial=a["partial"] if lv != "configural" else (), std_lv=a["std_lv"], names=a["names"], levels=a["group_levels"])
            self.done += 1
        return self.done >= self.total

    def result(self):
        done = [lv for lv in self.levels if lv in self.fits]
        used = self.fits[done[0]].estimator if done else self.args["estimator"]  # MLM is replaced by MLR when data are incomplete
        out = {"levels": done, "all_levels": self.levels, "estimator": used, "requested_estimator": self.args["estimator"],
               "missing": self.args["missing"],
               "partial": list(self.args["partial"]), "group": self.args["group"], "fits": {}, "steps": [], "params": {},
               "proposals": {}, "latent_means": [], "finished": self.done >= self.total, "rules": CHEN_RULES, "_runfits": dict(self.fits)}
        for lv in done:
            lf = self.fits[lv]
            out["fits"][lv] = {"level": lv, "equal": list(LADDER[lv]), "fit": lf.fit, "df": lf.df, "npar": lf.npar, "converged": lf.converged,
                               "estimator": lf.estimator, "warnings": lf.warnings, "scaled": lf.estimator in ("MLM", "MLR"),
                               "heywood": [g.heywood for g in lf.groups], "group_n": [g.n for g in lf.groups],
                               "group_labels": [g.name for g in lf.groups]}
            out["params"][lv] = [r for r in param_rows(lf) if r["free"]]
        for a, b in zip(done[:-1], done[1:]):
            c = compare(self.fits[b], self.fits[a])
            fa, fb = self.fits[a].fit, self.fits[b].fit
            c.update({"from": a, "to": b, "dcfi": _pick(fb, "cfi") - _pick(fa, "cfi"), "drmsea": _pick(fb, "rmsea") - _pick(fa, "rmsea"),
                      "dsrmr": fb["srmr"] - fa["srmr"], "dtli": _pick(fb, "tli") - _pick(fa, "tli")})
            sr = CHEN_RULES["dsrmr_metric"] if b == "metric" else CHEN_RULES["dsrmr_other"]
            c["flag_cfi"] = bool(c["dcfi"] <= CHEN_RULES["dcfi"])
            c["flag_chen"] = bool(c["flag_cfi"] and (c["drmsea"] >= CHEN_RULES["drmsea"] or c["dsrmr"] >= sr))
            out["steps"].append(c)
        for lv in done:
            if lv != "configural" and "intercepts" in LADDER[lv] and not out["latent_means"]:
                out["latent_means"] = latent_means(self.fits[lv])
                out["latent_means_level"] = lv
        if self.proposals:
            step_of = {s["to"]: s for s in out["steps"]}
            prev = None
            for lv in done:
                if lv != "configural" and prev is not None:
                    st = step_of.get(lv)
                    wanted = self.proposals in (True, "all") or (st is not None and (st["flag_cfi"] or (st["p"] == st["p"] and st["p"] < 0.05)))
                    if wanted:
                        if lv not in self._prop_cache:
                            new_types = set(LADDER[lv]) - set(LADDER[prev])
                            self._prop_cache[lv] = [r for r in release_scores(self.fits[lv]) if r["type"] in new_types][:12]
                        out["proposals"][lv] = self._prop_cache[lv]
                prev = lv
        return out


def invariance(text, data, group, levels=("configural", "metric", "scalar", "strict"), estimator="ML", missing="listwise",
               partial=(), std_lv=False, names=None, group_levels=None, proposals=True):
    """Measurement-invariance ladder: fits each level and reports the change statistics between neighbouring levels."""
    run = InvarianceRun(text, data, group, levels, estimator, missing, partial, std_lv, names, group_levels, proposals)
    run.step(len(run.levels))
    return run.result()


def latent_means(lf, ref=0):
    """Latent means of groups other than `ref` (scalar or stronger models), with SE and standardized difference."""
    rows = []
    for r in param_rows(lf):
        if r["op"] == "~1" and r["lhs"] in lf.model.specs[0].lat and r["free"]:
            o = lf.groups[ref]
            sd = math.sqrt(max(o.C[o.spec.idx[r["lhs"]], o.spec.idx[r["lhs"]]], 1e-12))
            rows.append({**{k: r[k] for k in ("group", "group_label", "lhs", "est", "se", "z", "p", "ci_lo", "ci_hi")}, "d": r["est"] / sd})
    return rows


# --------------------------------------------------------------------------- score tests for releasing equality constraints
def _group_info(lf, g):
    spec, gd = lf.model.specs[g], lf.model.gds[g]
    tg = lf.theta[lf.model.idx[g]]
    if lf.estimator in ("ML", "MLM") and gd.complete:
        return expected_info_group(spec, tg)
    q = spec.q
    H = np.zeros((q, q))
    for k in range(q):
        h = 1e-5 * max(1.0, abs(tg[k]))
        tp, tm = tg.copy(), tg.copy()
        tp[k] += h
        tm[k] -= h
        H[:, k] = (group_f_grad(spec, tp, gd)[1] - group_f_grad(spec, tm, gd)[1]) / (2 * h)
    return 0.25 * (H + H.T)


def release_scores(lf):
    """Lagrange-multiplier (score) tests for releasing each cross-group equality constraint (one key at a time).
    Returns one row per constrained parameter with the joint statistic (df = groups - 1), the per-group
    statistics (group g against group 0) and the expected parameter changes."""
    model, G, N, q = lf.model, lf.G, lf.N, lf.q
    if G < 2:
        return []
    infos = [_group_info(lf, g) for g in range(G)]
    grads = [group_f_grad(model.specs[g], lf.theta[model.idx[g]], model.gds[g])[1] for g in range(G)]
    where = {}
    for g in range(G):
        for k, gi in enumerate(model.idx[g]):
            where.setdefault(int(gi), []).append((g, k))
    rep = {}
    for g in range(G):
        for prm in model.specs[g].params:
            if prm["k"] is not None:
                rep.setdefault((g, prm["k"]), prm)
    out = []
    for gi, lst in where.items():
        if len(lst) < 2:
            continue
        ref_g = lst[0][0]
        prm0 = rep[lst[0]]
        key = (prm0["lhs"], prm0["op"], prm0["rhs"])

        def lm(sub):
            m = len(sub)
            Iaug = np.zeros((q + m, q + m))
            for g in range(G):
                Jg = np.zeros((model.specs[g].q, q + m))
                for l, gl in enumerate(model.idx[g]):
                    Jg[l, gl] = 1.0
                for j, (gg, kk) in enumerate(sub):
                    if gg == g:
                        Jg[kk, q + j] = 1.0
                Iaug += model.w[g] * Jg.T @ infos[g] @ Jg
            gdel = np.array([model.w[gg] * grads[gg][kk] for gg, kk in sub])
            try:
                Iinv = np.linalg.inv(Iaug)
            except np.linalg.LinAlgError:
                Iinv = np.linalg.pinv(Iaug)
            Vdd = Iinv[q:, q:]
            return float(N / 4.0 * gdel @ Vdd @ gdel), -0.5 * Vdd @ gdel

        stat, _ = lm(lst[1:])
        per = []
        for item in lst[1:]:
            s1, e1 = lm([item])
            per.append({"group": item[0], "lm": s1, "p": float(stats.chi2.sf(s1, 1)) if s1 == s1 else float("nan"), "epc": float(e1[0])})
        ptype = _ptype(model.specs[ref_g], prm0)
        out.append({"lhs": key[0], "op": key[1], "rhs": key[2], "type": ptype, "lm": stat, "df": len(lst) - 1,
                    "p": float(stats.chi2.sf(stat, len(lst) - 1)) if stat == stat else float("nan"), "per_group": per})
    out.sort(key=lambda r: -(r["lm"] if r["lm"] == r["lm"] else -1))
    return out
