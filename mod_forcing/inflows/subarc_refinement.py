"""
Sub-Arc Refinement
==================
Re-divides the flow of each multi-arc rim system among its arcs, toward the CalSim 3 baseline's
arc series, and keeps each system's water-year volume as the rim-inflow model gives it. It is
optional (config ``subarc_refinement``, on by default): _3_fit_subarc_refinement.py fits it
once per model pin and _4_apply_subarc_refinement.py applies it to each climate set.

Arcs
----
``reference/subarc_systems.csv`` (arc, system, kind) holds the 199 rim arcs. The systems are the
closure groups of SAC-SMA's ``data/reference/calsim3/arc_hierarchy.csv``.

- ``sub-arc``: an arc of one of the 11 systems of two or more arcs (139 arcs), refined;
- ``single-arc system``: a system of one arc (7 arcs), the model's flow;
- ``non-anchor``: an arc of no system (53 arcs), the model's flow. Whiskeytown (group FU_WH) is
  one: it lies inside the Bend Bridge anchor, to which no arc is closed.

Method
------
Per sub-arc and month a timing factor ``f = log 2 * tanh(a + w . x)``, bounded to a factor of
two, with per arc an intercept ``a`` and one weight per input. The inputs ``x``: the month as
sin and cos, the arc's log share of its system's flow and that share's lags of 1, 2, 3, 6 and
12 months, and the log system flow. The shares and the system flow are centered on their means
over WY1950-2015 (``center_wy``; over the whole record for Product B, whose water years are not
the historical ones), then scaled by the fit's means and standard deviations. A lag that reaches
before the first month of a series (in its first 12 months) takes the fit's mean. Then:

1. ``q = (flow + floor) * exp(f)``, and the system's monthly flow is divided in proportion to q;
2. each (arc, water year) is rescaled to ``V_system * k_arc D_arc / sum(k D)`` over the system's
   arcs, D the model's water-year volume of the arc and k its ratio of baseline to model volume
   over the fit years (clipped to 0.1-10).

A system's arcs therefore sum to the model's system flow over every water year; inside the year
their sum moves by a few percent of the monthly flow.

Fit
---
On water years 1950-2015 less the held-out WY1976-85, on the months in which every arc of a
system has a baseline value, from the model's flows on the historical non-detrended climate.
Loss: the mean over systems of the arcs' ``1 - NSE`` against the baseline (arcs weighted
equally inside a system). Adam (learning rate 1e-2, weight decay 1e-5, 300 epochs) on the
gradient written out below, from all parameters zero, which is the model's own split. The
timing factor is kept only if, out of fold over 7 blocks of training water years (``select``),
its median arc KGE is higher than that of the model's split closed to the ``k`` volumes.

This fit is for the current climate: the sets this repository delivers. It does not hold the
arcs' response to a warmer or wetter climate near the model's.

Climate response (optional)
---------------------------
With passes of the model at climate points (the historical non-detrended climate with
temperature added and precipitation scaled; ``TRAIN_POINTS``, ``VALIDATION_POINTS``), the loss
gains ``mu`` times a penalty: at 3 of the 11 training points (drawn anew each epoch) the
squared miss, per arc, of the refined flow's volume change (%) and April-July share change
(percentage points) against the model's own. No climate variable enters the refinement itself.
``mu`` is then selected out of fold (``select``), and the response gate is read at the 5
validation points no fit sees: per point the median and 90th percentile over arcs of the
absolute misses, full gate = median <= 1 and p90 <= 3 on both.

The method is the share model of SAC-SMA's commit 75266d6 (``sacsma/dpl/calsim/product.py``,
the per-arc linear timing factor), ported to numpy.

Usage
-----
    from mod_forcing.inflows.subarc_refinement import apply, load_systems, read_parameters
    par, fit = read_parameters(SUBARC_FIT_DIR)
    out = apply(par, flows, load_systems())

    from mod_forcing.inflows.subarc_refinement import Fit, fit_parameters, select
    F = Fit(load_systems(), {"base": flows}, target)      # current climate
    F = Fit(load_systems(), {"base": flows, **point_passes}, target)   # with climate response
    mu, candidates = select(F, rng)
    par, Q = fit_parameters(F, mu, rng)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

SYSTEMS_CSV = Path(__file__).resolve().parent / "reference" / "subarc_systems.csv"
SUBARC = "sub-arc"
CLIP = float(np.log(2.0))
LAGS = (1, 2, 3, 6, 12)
FEATURES = ["msin", "mcos", "lshare"] + [f"lshare_l{k}" for k in LAGS] + ["lsys"]
FIT_WY = (1950, 2015)
HOLDOUT_WY = (1976, 1985)
#: the training climate points, name -> (temperature added, degC; precipitation scale)
TRAIN_POINTS = {"t1": (1.0, 1.0), "t3": (3.0, 1.0), "t4": (4.0, 1.0), "p85": (0.0, 0.85),
                "p115": (0.0, 1.15), "t1p85": (1.0, 0.85), "t1p115": (1.0, 1.15),
                "t3p85": (3.0, 0.85), "t3p115": (3.0, 1.15), "t4p85": (4.0, 0.85),
                "t4p115": (4.0, 1.15)}
#: the climate points no fit sees: the response gate is read at them
VALIDATION_POINTS = {"t25": (2.5, 1.0), "p95": (0.0, 0.95), "p105": (0.0, 1.05),
                     "t25p95": (2.5, 0.95), "t25p105": (2.5, 1.05)}
MUS = (0.03, 0.1, 0.3)
EPOCHS = 300
LR = 1e-2
WEIGHT_DECAY = 1e-5
ADAM_BETAS = (0.9, 0.999)
ADAM_EPS = 1e-8
N_BLOCKS = 7
PENALTY_POINTS = 3
SEED = 0
APR_JUL = (4, 5, 6, 7)


def load_systems() -> pd.DataFrame:
    """The rim arcs, indexed by arc: ``system`` (blank for a non-anchor arc) and ``kind``."""
    return pd.read_csv(SYSTEMS_CSV).set_index("arc")


def kge(sim: np.ndarray, obs: np.ndarray) -> float:
    """Kling-Gupta efficiency (Gupta et al. 2009) on the pairs where both are finite."""
    ok = np.isfinite(sim) & np.isfinite(obs)
    sim, obs = np.asarray(sim, float)[ok], np.asarray(obs, float)[ok]
    if sim.size == 0:
        return np.nan
    mu_s, mu_o, sd_s, sd_o = sim.mean(), obs.mean(), sim.std(), obs.std()
    if mu_o == 0 or sd_o == 0 or sd_s == 0:
        return np.nan
    r = float(np.mean((sim - mu_s) * (obs - mu_o)) / (sd_s * sd_o))
    return 1.0 - np.sqrt((r - 1.0) ** 2 + (sd_s / sd_o - 1.0) ** 2 + (mu_s / mu_o - 1.0) ** 2)


def features(D: pd.DataFrame, eps: pd.Series, center_wy=FIT_WY) -> np.ndarray:
    """The inputs (``FEATURES`` order, unscaled) for a frame of sub-arc flows sorted by arc and
    month: ``arc, month`` (consecutive months), ``wy``, ``moy``, ``sim`` (the model's flow,
    TAF) and ``system``. ``eps`` (per arc) keeps the log share finite. ``center_wy`` is a pair
    of water years, which the frame must span, or ``"all"``."""
    wy = D.wy.to_numpy()
    if isinstance(center_wy, str):
        if center_wy != "all":
            raise ValueError(f"center_wy {center_wy!r}: a pair of water years or 'all'")
        fit = np.ones(len(wy), dtype=bool)
    else:
        if wy.min() > center_wy[0] or wy.max() < center_wy[1]:
            raise ValueError(f"the flows span WY{wy.min()}-{wy.max()}; the inputs are centered "
                             f"on WY{center_wy[0]}-{center_wy[1]}")
        fit = (wy >= center_wy[0]) & (wy <= center_wy[1])
    tot = D.groupby(["system", "month"]).sim.transform("sum")
    sh = np.log((D.sim + D.arc.map(eps)) / (tot + 1e-9))
    cols = {"lshare": sh - sh.where(fit).groupby(D.arc).transform("mean")}
    g = cols["lshare"].groupby(D.arc)
    for k in LAGS:
        cols[f"lshare_l{k}"] = g.shift(k)
    lsys = np.log(tot + 1e-9)
    cols["lsys"] = lsys - lsys.where(fit).groupby(D.system).transform("mean")
    cols["msin"] = np.sin(2 * np.pi * D.moy / 12)
    cols["mcos"] = np.cos(2 * np.pi * D.moy / 12)
    return pd.DataFrame(cols)[FEATURES].to_numpy(float)


def system_flow(D: pd.DataFrame) -> np.ndarray:
    """Per row, the model's flow of the row's system in its month."""
    return D.groupby(["system", "month"]).sim.transform("sum").to_numpy()


def _seg(x: np.ndarray, g: np.ndarray, n: int = 0) -> np.ndarray:
    return np.bincount(g, weights=x, minlength=n)


def _groups(*cols) -> np.ndarray:
    return pd.MultiIndex.from_arrays(cols).factorize()[0]


class Rows:
    """The row structure of a frame of sub-arc flows: arc index, the (system, month),
    (arc, water year) and (system, water year) groups, and the closure of a timing factor."""

    def __init__(self, D: pd.DataFrame, arcs: list[str], n_per_system: pd.Series):
        self.n_arcs = len(arcs)
        self.arc_i = D.arc.map({a: i for i, a in enumerate(arcs)}).to_numpy()
        self.g_sm = _groups(D.system, D.month)
        self.g_aw = _groups(D.arc, D.wy)
        self.g_sw = _groups(D.system, D.wy)
        self.nsys = D.system.map(n_per_system).to_numpy(float)
        self.aj = D.moy.isin(APR_JUL).to_numpy()

    def close(self, f, sim, anchor, kv, floor) -> tuple[np.ndarray, tuple]:
        """Arc flow from the timing factor ``f``: shares of the system-month flow ``anchor``,
        then each (arc, water year) closed to its ``k x model`` share of the system's
        volume. Returns the flow and what ``back`` needs."""
        q = (sim + floor) * np.exp(f)
        S = _seg(q, self.g_sm)[self.g_sm]
        Qm = q / S * anchor
        Vs = _seg(anchor / self.nsys, self.g_sw)[self.g_sw]
        kD = kv * sim
        Va = Vs * _seg(kD, self.g_aw)[self.g_aw] / np.maximum(_seg(kD, self.g_sw)[self.g_sw],
                                                              1e-12)
        T_raw = _seg(Qm, self.g_aw)[self.g_aw]
        T = np.maximum(T_raw, 1e-12)
        Q = Qm * Va / T
        return Q, (q, S, Qm, Va, T, T_raw >= 1e-12, anchor, Q)

    def back(self, gQ: np.ndarray, cache: tuple) -> np.ndarray:
        """The gradient with respect to ``f`` of a loss whose gradient with respect to the
        closed flow is ``gQ``. ``Va`` does not depend on ``f``."""
        q, S, Qm, Va, T, live, anchor, Q = cache
        gQm = (gQ * Va - live * _seg(gQ * Q, self.g_aw)[self.g_aw]) / T
        gq = (gQm * anchor - _seg(gQm * Qm, self.g_sm)[self.g_sm]) / S
        return gq * q

    def sums(self, Q, m):
        """Per arc over the rows ``m``: the volume and the April-July volume of ``Q``."""
        n = self.n_arcs
        return _seg(Q * m, self.arc_i, n), _seg(Q * m * self.aj, self.arc_i, n)


def timing(a: np.ndarray, w: np.ndarray, X: np.ndarray, arc_i: np.ndarray):
    """The timing factor ``f = log 2 * tanh(a + w . x)`` per row, and the tanh for ``back``."""
    t = np.tanh(a[arc_i] + np.einsum("ij,ij->i", w[arc_i], X))
    return CLIP * t, t


def timing_grad(gf, t, X, arc_i, n_arcs):
    """The gradients of ``a`` and ``w`` from the gradient ``gf`` with respect to f."""
    gu = gf * CLIP * (1.0 - t * t)
    ga = _seg(gu, arc_i, n_arcs)
    gw = np.stack([_seg(gu * X[:, j], arc_i, n_arcs) for j in range(X.shape[1])], axis=1)
    return ga, gw


def response_misses(model_b, model_p, out_b, out_p, unit, aj) -> pd.DataFrame:
    """Per unit, the refined flow's miss against the model's at one climate point, from the
    model's flow (``model_*``) and the refined flow (``out_*``) at the base and the point:
    ``mV`` = difference of the volume changes (%), ``mAJ`` = difference of the April-July share
    changes (percentage points)."""
    d = pd.DataFrame({"u": unit, "tb": model_b, "tp": model_p, "cb": out_b, "cp": out_p,
                      "aj": aj})
    rows = []
    for u, x in d.groupby("u"):
        if x.tb.sum() <= 0 or x.cb.sum() <= 0:
            continue
        a = x.aj.to_numpy()
        dVt = 100 * (x.tp.sum() / x.tb.sum() - 1)
        dVc = 100 * (x.cp.sum() / x.cb.sum() - 1)
        dAt = 100 * (x.tp[a].sum() / x.tp.sum() - x.tb[a].sum() / x.tb.sum())
        dAc = 100 * (x.cp[a].sum() / x.cp.sum() - x.cb[a].sum() / x.cb.sum())
        rows.append((u, dVc - dVt, dAc - dAt))
    return pd.DataFrame(rows, columns=["unit", "mV", "mAJ"])


def gate_table(R: pd.DataFrame) -> pd.DataFrame:
    """Per climate point: median and p90 over units of the absolute misses, with the full gate
    (median <= 1 and p90 <= 3) and the half gate (half those) on each of dV and dAJ."""
    def p90(v):
        return v.abs().quantile(.9)

    def med(v):
        return v.abs().median()
    g = R.groupby("pt", sort=False).agg(medV=("mV", med), p90V=("mV", p90),
                                        medAJ=("mAJ", med), p90AJ=("mAJ", p90))
    for nm, (a, b) in (("half", (.5, 1.5)), ("full", (1.0, 3.0))):
        g[f"V_{nm}"] = (g.medV <= a) & (g.p90V <= b)
        g[f"AJ_{nm}"] = (g.medAJ <= a) & (g.p90AJ <= b)
    return g


def arc_kge(Q, ref, unit, mask) -> pd.Series:
    s = pd.DataFrame({"Q": Q[mask], "r": ref[mask], "u": unit[mask]})
    return pd.Series({u: kge(d.Q.to_numpy(), d.r.to_numpy()) for u, d in s.groupby("u")})


class Adam:
    """Adam with L2 weight decay added to the gradient (as torch.optim.Adam's weight_decay)."""

    def __init__(self, params: list[np.ndarray], lr=LR, weight_decay=WEIGHT_DECAY):
        self.p, self.lr, self.wd = params, lr, weight_decay
        self.m = [np.zeros_like(x) for x in params]
        self.v = [np.zeros_like(x) for x in params]
        self.t = 0

    def step(self, grads: list[np.ndarray]) -> None:
        b1, b2 = ADAM_BETAS
        self.t += 1
        for x, g, m, v in zip(self.p, grads, self.m, self.v):
            g = g + self.wd * x
            m *= b1
            m += (1 - b1) * g
            v *= b2
            v += (1 - b2) * g * g
            mh = m / (1 - b1 ** self.t)
            vh = v / (1 - b2 ** self.t)
            x -= self.lr * mh / (np.sqrt(vh) + ADAM_EPS)


class Fit:
    """The sub-arcs of one model run, ready to fit: its flows on the historical climate
    (``base``) and, for the climate-response fit, at the climate points.

    ``passes``: ``base``, and optionally names of ``TRAIN_POINTS`` / ``VALIDATION_POINTS``, ->
    frame ``arc, month`` (monthly Period), ``sim`` (TAF) of every sub-arc over the same months
    of the fit years. ``target``: frame ``arc, month, ref`` (TAF), the baseline's arc series."""

    def __init__(self, systems: pd.DataFrame, passes: dict[str, pd.DataFrame],
                 target: pd.DataFrame, holdout_wy=HOLDOUT_WY, fit_wy=FIT_WY):
        sub = systems[systems.kind == SUBARC]
        self.arcs, self.systems = sub.index.tolist(), sorted(sub.system.unique())
        self.n = sub.system.value_counts()
        self.points = list(passes)
        runs = {p: _frame(d, self.arcs, sub.system, fit_wy) for p, d in passes.items()}
        B = runs["base"].merge(target[["arc", "month", "ref"]], on=["arc", "month"], how="left")
        n_ref = B.groupby(["system", "month"]).ref.transform("count")
        keep = (n_ref == B.system.map(self.n)).to_numpy()
        keys = B[["arc", "month"]].to_numpy()
        for p, r in runs.items():
            if len(r) != len(keys) or not (r[["arc", "month"]].to_numpy() == keys).all():
                raise ValueError(f"pass {p}: its arc-months differ from the base pass")
            runs[p] = r[keep].reset_index(drop=True)
        self.B = B = B[keep].reset_index(drop=True)
        ho = holdout_wy or ()
        self.TR = ~((B.wy >= ho[0]) & (B.wy <= ho[1])).to_numpy() if ho else np.ones(len(B), bool)
        mean_tr = B[self.TR].groupby("arc").sim.mean()
        self.eps, self.floor_arc = mean_tr * 0.01, mean_tr * 1e-6
        self.floor = B.arc.map(self.floor_arc).to_numpy(float)
        self.Fx = {p: features(runs[p], self.eps, fit_wy) for p in self.points}
        self.rows = Rows(B, self.arcs, self.n)
        self.ref = B.ref.to_numpy(float)
        self.SIM = {p: runs[p].sim.to_numpy(float) for p in self.points}
        self.ANC = {p: system_flow(runs[p]) for p in self.points}
        self.arc_w = 1.0 / sub.system.map(self.n).reindex(self.arcs).to_numpy(float)
        self.train_points = [p for p in self.points if p in TRAIN_POINTS]
        self.validation_points = [p for p in self.points if p in VALIDATION_POINTS]

    def kvec(self, rows) -> pd.Series:
        """Per arc, the ratio of baseline to model volume over ``rows``, clipped to 0.1-10."""
        g = self.B[rows].groupby("arc")
        return (g.ref.sum() / g.sim.sum()).clip(0.1, 10)

    def kv(self, k: pd.Series) -> np.ndarray:
        return self.B.arc.map(k).to_numpy(float)

    def scaler(self, tr):
        return np.nanmean(self.Fx["base"][tr], 0), np.nanstd(self.Fx["base"][tr], 0) + 1e-9

    def xs(self, scaler) -> dict[str, np.ndarray]:
        mu_x, sd_x = scaler
        return {p: np.nan_to_num((self.Fx[p] - mu_x) / sd_x) for p in self.points}

    def forward(self, params, Xs, p, kv):
        """The refined flow of pass ``p`` (``params`` None: the model's own split, closed)."""
        r = self.rows
        if params is None:
            f, t = np.zeros(len(self.B)), None
        else:
            f, t = timing(*params, Xs[p], r.arc_i)
        Q, cache = r.close(f, self.SIM[p], self.ANC[p], kv, self.floor)
        return Q, (t, cache)

    def predict(self, params, Xs, p, kv) -> np.ndarray:
        return self.forward(params, Xs, p, kv)[0]

    def loss_grad(self, params, Xs, tr, kv, mu, sub, sst):
        """The loss and its gradient with respect to ``params`` = (a, w), with the penalty at
        the climate points ``sub``."""
        r, n = self.rows, self.rows.n_arcs
        m = tr.astype(float)
        a, w = params
        ga, gw = np.zeros_like(a), np.zeros_like(w)
        Qb, (tb_, cb_cache) = self.forward(params, Xs, "base", kv)
        c = (self.arc_w / sst)[r.arc_i] * m / len(self.systems)
        loss = float((c * (Qb - self.ref) ** 2).sum())
        gQb = 2 * c * (Qb - self.ref)
        if mu > 0 and sub:
            cb, cba = r.sums(Qb, m)
            tb, tba = r.sums(self.SIM["base"], m)
            cbc = np.maximum(cb, 1e-9)
            cb_live = cb >= 1e-9
            scale = mu / len(sub) / n
            g_cb, g_cba = np.zeros(n), np.zeros(n)
            for p in sub:
                Qp, (tp_, cp_cache) = self.forward(params, Xs, p, kv)
                cp, cpa = r.sums(Qp, m)
                tp, tpa = r.sums(self.SIM[p], m)
                cpc = np.maximum(cp, 1e-9)
                mV = 100 * (cp / cbc - tp / np.maximum(tb, 1e-9))
                mA = 100 * ((cpa / cpc - cba / cbc)
                            - (tpa / np.maximum(tp, 1e-9) - tba / np.maximum(tb, 1e-9)))
                loss += mu / len(sub) * float(((mV ** 2 + mA ** 2) / 2).mean())
                g_cp = scale * (mV * 100 / cbc - mA * 100 * cpa / cpc ** 2 * (cp >= 1e-9))
                g_cpa = scale * mA * 100 / cpc
                g_cb += scale * (-mV * 100 * cp / cbc ** 2 + mA * 100 * cba / cbc ** 2) * cb_live
                g_cba += scale * (-mA * 100 / cbc)
                gQp = (g_cp[r.arc_i] + g_cpa[r.arc_i] * r.aj) * m
                gap, gwp = timing_grad(r.back(gQp, cp_cache), tp_, Xs[p], r.arc_i, n)
                ga += gap
                gw += gwp
            gQb = gQb + (g_cb[r.arc_i] + g_cba[r.arc_i] * r.aj) * m
        gab, gwb = timing_grad(r.back(gQb, cb_cache), tb_, Xs["base"], r.arc_i, n)
        return loss, (ga + gab, gw + gwb)

    def sst(self, tr) -> np.ndarray:
        """Per arc, the sum of squares of the baseline about its mean over the rows ``tr``."""
        r, n, m = self.rows, self.rows.n_arcs, tr.astype(float)
        mref = _seg(self.ref * m, r.arc_i, n) / np.maximum(_seg(m, r.arc_i, n), 1)
        return np.maximum(_seg((self.ref - mref[r.arc_i]) ** 2 * m, r.arc_i, n), 1e-9)

    def fit(self, Xs, tr, kv, mu: float, rng: np.random.Generator, epochs: int = EPOCHS):
        """Adam from zero parameters; ``rng`` draws the penalty's climate points."""
        n = self.rows.n_arcs
        params = (np.zeros(n), np.zeros((n, len(FEATURES))))
        opt = Adam(list(params))
        sst = self.sst(tr)
        pts = self.train_points
        for _ in range(epochs):
            sub = []
            if mu > 0:
                sub = [pts[i] for i in rng.permutation(len(pts))[:PENALTY_POINTS]]
            _, grads = self.loss_grad(params, Xs, tr, kv, mu, sub, sst)
            opt.step(list(grads))
        return params

    def misses(self, Q: dict, pts, mask) -> pd.DataFrame:
        unit, aj = self.B.arc.to_numpy(), self.B.moy.isin(APR_JUL).to_numpy()
        return pd.concat([response_misses(self.SIM["base"][mask], self.SIM[p][mask],
                                          Q["base"][mask], Q[p][mask], unit[mask], aj[mask]
                                          ).assign(pt=p) for p in pts])


def _frame(d: pd.DataFrame, arcs, system: pd.Series, wy) -> pd.DataFrame:
    """A pass's sub-arcs over the water years ``wy``, sorted by arc and month, with ``wy``,
    ``moy`` and ``system``."""
    d = d[d.arc.isin(arcs)].copy()
    d["wy"] = d.month.dt.year + (d.month.dt.month >= 10)
    d["moy"] = d.month.dt.month
    d = d[(d.wy >= wy[0]) & (d.wy <= wy[1])]
    d["system"] = d.arc.map(system)
    return d.sort_values(["arc", "month"]).reset_index(drop=True)


def select(F: Fit, rng: np.random.Generator, mus=MUS, epochs: int = EPOCHS,
           n_blocks: int = N_BLOCKS, log=print):
    """Out-of-fold selection over ``n_blocks`` contiguous blocks of training water years.
    Returns ``(mu or None, candidates)``; None is the model's own split, closed.

    Without training climate points in ``F`` (the current-climate fit) the candidates are the
    model's split and the timing factor fitted without the penalty (``mu`` 0), which is taken
    if its median arc KGE is the higher.

    With them, the candidates are the model's split and each ``mu``, scored at the base and
    the training points. Among the ``mu`` whose misses meet the half gate on dAJ and the full
    gate on dV at every training point, the one with the highest median arc KGE (ties: the
    smaller ``mu``); else among those meeting the full gate on both; else None."""
    B, TR = F.B, F.TR
    blocks = np.array_split(sorted(B.wy[TR].unique()), n_blocks)
    if not F.train_points:
        return _select_current(F, rng, blocks, epochs, log)
    pts = ["base"] + F.train_points
    recs = []
    for mu in (None, *mus):
        Q = {p: np.zeros(len(B)) for p in pts}
        for b in blocks:
            te = B.wy.isin(b).to_numpy()
            tr = TR & ~te
            kv = F.kv(F.kvec(tr))
            Xs = params = None
            if mu is not None:
                Xs = F.xs(F.scaler(tr))
                params = F.fit(Xs, tr, kv, mu, rng, epochs)
            for p in pts:
                Q[p][te] = F.predict(params, Xs, p, kv)[te]
        ks = arc_kge(Q["base"], F.ref, B.arc.to_numpy(), TR)
        g = gate_table(F.misses(Q, F.train_points, TR))
        w = g[["medV", "p90V", "medAJ", "p90AJ"]].max()
        full = bool(g.V_full.all() and g.AJ_full.all())
        rec = dict(model="model split" if mu is None else "refinement", mu=mu,
                   kge_med=ks.median(), kge_p10=ks.quantile(.1), medV=w.medV, p90V=w.p90V,
                   medAJ=w.medAJ, p90AJ=w.p90AJ,
                   aj_half_v_full=bool(g.AJ_half.all() and full), full=full)
        recs.append(rec)
        log(f"  {rec['model']:11s} mu {'-' if mu is None else mu:>4}  out-of-fold KGE median "
            f"{rec['kge_med']:.3f} p10 {rec['kge_p10']:.3f} | dV {w.medV:.2f}/{w.p90V:.2f} "
            f"dAJ {w.medAJ:.2f}/{w.p90AJ:.2f}{' *' if rec['aj_half_v_full'] else ''}")
    cand = pd.DataFrame(recs)
    fitted = cand[cand.mu.notna()]
    for col in ("aj_half_v_full", "full"):
        ok = fitted[fitted[col]].sort_values(["kge_med", "mu"], ascending=[False, True])
        if len(ok):
            return float(ok.iloc[0].mu), cand.assign(rule=col)
    return None, cand.assign(rule="none passes: the model's split")


def _select_current(F: Fit, rng: np.random.Generator, blocks, epochs: int, log):
    """``select`` for the current-climate fit."""
    B, TR = F.B, F.TR
    recs = []
    for mu in (None, 0.0):
        Q = np.zeros(len(B))
        for b in blocks:
            te = B.wy.isin(b).to_numpy()
            tr = TR & ~te
            kv = F.kv(F.kvec(tr))
            Xs = params = None
            if mu is not None:
                Xs = F.xs(F.scaler(tr))
                params = F.fit(Xs, tr, kv, mu, rng, epochs)
            Q[te] = F.predict(params, Xs, "base", kv)[te]
        ks = arc_kge(Q, F.ref, B.arc.to_numpy(), TR)
        recs.append(dict(model="model split" if mu is None else "refinement", mu=mu,
                         kge_med=ks.median(), kge_p10=ks.quantile(.1)))
        log(f"  {recs[-1]['model']:11s} out-of-fold KGE median {ks.median():.3f} "
            f"p10 {ks.quantile(.1):.3f}")
    cand = pd.DataFrame(recs).assign(rule="higher out-of-fold median KGE")
    better = cand.kge_med[1] > cand.kge_med[0]
    return (0.0 if better else None), cand


def fit_parameters(F: Fit, mu, rng: np.random.Generator,
                   epochs: int = EPOCHS) -> tuple[dict, dict[str, np.ndarray]]:
    """The final fit on every training year: the parameters ``apply`` reads, and the refined
    flow of every pass of ``F``."""
    k = F.kvec(F.TR)
    scaler = F.scaler(F.TR)
    Xs, kv = F.xs(scaler), F.kv(k)
    params = None if mu is None else F.fit(Xs, F.TR, kv, mu, rng, epochs)
    Q = {p: F.predict(params, Xs, p, kv) for p in F.points}
    n = len(F.arcs)
    a, w = params if params is not None else (np.zeros(n), np.zeros((n, len(FEATURES))))
    par = {"arcs": F.arcs, "a": a, "w": w, "x_mean": scaler[0], "x_std": scaler[1],
           "k": k.reindex(F.arcs).to_numpy(), "eps": F.eps.reindex(F.arcs).to_numpy(),
           "floor": F.floor_arc.reindex(F.arcs).to_numpy(), "mu": mu}
    return par, Q


def apply(par: dict, flows: pd.DataFrame, systems: pd.DataFrame,
          center_wy=FIT_WY) -> pd.DataFrame:
    """Refine the sub-arcs of ``flows`` (``arc, month`` consecutive monthly Periods, ``wy``,
    ``sim``: every rim arc over complete water years) with the fitted parameters ``par``.
    Returns ``flows`` with ``taf`` (the refined flow on the sub-arcs, ``sim`` elsewhere) and
    ``kind``."""
    sub = systems[systems.kind == SUBARC]
    arcs = list(par["arcs"])
    if sorted(arcs) != sorted(sub.index):
        raise ValueError(f"the sub-arcs of {SYSTEMS_CSV.name} differ from the fitted ones")
    D = flows[flows.arc.isin(arcs)].copy()
    D["moy"] = D.month.dt.month
    D["system"] = D.arc.map(sub.system)
    D = D.sort_values(["arc", "month"]).reset_index(drop=True)

    def per_arc(v):
        return pd.Series(np.asarray(v, float), index=arcs)
    X = np.nan_to_num((features(D, per_arc(par["eps"]), center_wy) - par["x_mean"]) / par["x_std"])
    rows = Rows(D, arcs, sub.system.value_counts())
    f = timing(np.asarray(par["a"], float), np.asarray(par["w"], float), X, rows.arc_i)[0]
    Q = rows.close(f, D.sim.to_numpy(float), system_flow(D),
                   D.arc.map(per_arc(par["k"])).to_numpy(float),
                   D.arc.map(per_arc(par["floor"])).to_numpy(float))[0]
    if not np.isfinite(Q).all():
        raise ValueError(f"{int((~np.isfinite(Q)).sum())} sub-arc months have no refined flow")
    out = flows.merge(D.assign(taf=Q)[["arc", "month", "taf"]], on=["arc", "month"], how="left")
    out["kind"] = out.arc.map(systems.kind)
    out["taf"] = out.taf.where(out.kind == SUBARC, out.sim)
    return out


PARAMETERS_CSV = "parameters.csv"
FIT_JSON = "fit.json"
_PER_ARC = ["k", "eps", "floor"]


def write_parameters(par: dict, record: dict, folder: Path) -> None:
    """Write the fitted parameters: ``parameters.csv`` (per sub-arc ``a``, the weights
    ``w_<input>``, ``k``, ``eps``, ``floor``) and ``fit.json`` (the inputs, their scaling,
    ``mu`` and ``record``, what the fit was made from)."""
    folder.mkdir(parents=True, exist_ok=True)
    t = pd.DataFrame({"arc": par["arcs"], "a": par["a"]})
    for j, name in enumerate(FEATURES):
        t[f"w_{name}"] = np.asarray(par["w"])[:, j]
    for name in _PER_ARC:
        t[name] = par[name]
    t.to_csv(folder / PARAMETERS_CSV, index=False, float_format="%.17g", lineterminator="\n")
    fit = {"features": FEATURES, "x_mean": np.asarray(par["x_mean"]).tolist(),
           "x_std": np.asarray(par["x_std"]).tolist(), "mu": par["mu"], **record}
    (folder / FIT_JSON).write_text(json.dumps(fit, indent=1) + "\n")


def read_parameters(folder: Path) -> tuple[dict, dict]:
    """The parameters ``apply`` takes and the fit's record, from ``write_parameters``'s files."""
    t = pd.read_csv(folder / PARAMETERS_CSV, float_precision="round_trip")
    fit = json.loads((folder / FIT_JSON).read_text())
    if fit["features"] != FEATURES:
        raise ValueError(f"{folder / FIT_JSON}: inputs {fit['features']}, expected {FEATURES}")
    par = {"arcs": t.arc.tolist(), "a": t.a.to_numpy(float),
           "w": t[[f"w_{n}" for n in FEATURES]].to_numpy(float),
           "x_mean": np.asarray(fit["x_mean"], float), "x_std": np.asarray(fit["x_std"], float),
           "mu": fit["mu"], **{n: t[n].to_numpy(float) for n in _PER_ARC}}
    return par, fit


def closure_error(out: pd.DataFrame, systems: pd.DataFrame) -> float:
    """Largest relative difference, over systems and water years, between the refined and the
    model's water-year volume of a system's sub-arcs."""
    s = out[out.kind == SUBARC].assign(system=lambda d: d.arc.map(systems.system))
    v = s.groupby(["system", "wy"])[["taf", "sim"]].sum()
    return float(((v.taf - v.sim).abs() / v.sim.abs().clip(lower=1e-9)).max())
