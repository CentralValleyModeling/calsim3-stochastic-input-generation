"""
Empirical Quantile Mapping
==========================
``qmap_single`` maps a simulated series onto a target distribution, calendar month by calendar
month: a value's non-exceedance probability in the historical basis (Weibull plotting position,
linear interpolation) is read off the target's empirical distribution. Beyond the range of
either distribution the map extends with a two-parameter gamma fit (method of moments) of that
month. A month whose target holds a single value maps to it.

- ``qmap_single(basis_sim, basis_hist, target, allow_negative=False)``: frames with ``year``,
  ``month`` and ``value``; the map is fitted on ``basis_hist`` against ``target`` and applied to
  ``basis_sim``. Returns ``year``, ``month``, ``quantile_mapped_value``, negatives set to 0 unless
  ``allow_negative``.
- ``ser_to_df(series)``: the ``year``, ``month``, ``value`` frame of a month-end Series.
- ``QMAP_SEED``: seed of the tie-break among equal basis values (42, or the environment variable
  ``CSSTOCHASTIC_QMAP_SEED``). Each call seeds its own Generator, so a result does not depend on
  the calls before it.

Usage
-----
    from utils.quantile_mapping import qmap_single
    out = qmap_single(model_sim, model_train, calsim3_train)   # year, month, quantile_mapped_value
"""
import os

import numpy as np
import pandas as pd
from scipy.stats import gamma
from scipy.interpolate import interp1d

QMAP_SEED = int(os.environ.get("CSSTOCHASTIC_QMAP_SEED", "42"))


def ser_to_df(series):
    """The ``year``, ``month``, ``value`` frame qmap_single takes, from a month-end Series."""
    return pd.DataFrame({
        "year": series.index.year.astype(int),
        "month": series.index.month.astype(int),
        "value": pd.to_numeric(series.values, errors="coerce"),
    })


def std(x):
    # Sample standard deviation (ddof=1 to match R's sd)
    return np.std(x, ddof=1)

def qmap_single(basis_sim, basis_hist, target, allow_negative=False):
    """Map ``basis_sim`` onto ``target`` with the map fitted on ``basis_hist`` (module
    docstring)."""
    quantile_mapped = np.zeros(len(basis_sim))

    rng = np.random.default_rng(QMAP_SEED)

    # Monthly distributions and gamma parameters
    parhat_basis = np.full((12, 2), np.nan)
    parhat_target = np.full((12, 2), np.nan)
    basis_mondata_mon = [None] * 12
    eprob_basis_mon = [None] * 12
    tprob_basis_mon = [None] * 12
    target_mondata_mon = [None] * 12
    eprob_target_mon = [None] * 12
    tprob_target_mon = [None] * 12

    for imon in range(12):
        month = imon + 1
        basis_mondata = basis_hist.loc[basis_hist['month'] == month, 'value'].values
        target_mondata = target.loc[target['month'] == month, 'value'].values

        # Empirical probabilities (Weibull plotting position)
        eprob_basis = np.arange(1, len(basis_mondata) + 1) / (1 + len(basis_mondata))
        eprob_target = np.arange(1, len(target_mondata) + 1) / (1 + len(target_mondata))

        # Gamma shape and scale of basis and target
        if len(basis_mondata) > 1 and np.mean(basis_mondata) > 0:
            parhat1_basis = (np.mean(basis_mondata) / std(basis_mondata)) ** 2
            parhat2_basis = np.var(basis_mondata, ddof=1) / np.mean(basis_mondata)
        else:
            parhat1_basis = np.nan
            parhat2_basis = np.nan
        if len(target_mondata) > 1 and np.mean(target_mondata) > 0:
            parhat1_target = (np.mean(target_mondata) / std(target_mondata)) ** 2
            parhat2_target = np.var(target_mondata, ddof=1) / np.mean(target_mondata)
        else:
            parhat1_target = np.nan
            parhat2_target = np.nan

        # Gamma CDF at the unique values
        try:
            tprob_basis = gamma.cdf(np.sort(np.unique(basis_mondata)), parhat1_basis, scale=parhat2_basis)
        except Exception:
            tprob_basis = np.full_like(np.sort(np.unique(basis_mondata)), np.nan)
        try:
            tprob_target = gamma.cdf(np.sort(np.unique(target_mondata)), parhat1_target, scale=parhat2_target)
        except Exception:
            tprob_target = np.full_like(np.sort(np.unique(target_mondata)), np.nan)

        parhat_basis[imon, :] = [parhat1_basis, parhat2_basis]
        parhat_target[imon, :] = [parhat1_target, parhat2_target]
        basis_mondata_mon[imon] = basis_mondata
        eprob_basis_mon[imon] = eprob_basis
        tprob_basis_mon[imon] = tprob_basis
        target_mondata_mon[imon] = target_mondata
        eprob_target_mon[imon] = eprob_target
        tprob_target_mon[imon] = tprob_target

    for j in range(len(basis_sim)):
        selmon = int(basis_sim.iloc[j]['month']) - 1  # 0-based
        selval = basis_sim.iloc[j]['value']

        basis_mondata_selmon = basis_mondata_mon[selmon]
        target_mondata_selmon = target_mondata_mon[selmon]
        eprob_basis_selmon = eprob_basis_mon[selmon]
        tprob_basis_selmon = tprob_basis_mon[selmon]
        eprob_target_selmon = eprob_target_mon[selmon]

        # A target month holding a single value maps to it
        if len(np.unique(target_mondata_selmon)) == 1:
            quantile_val = np.unique(target_mondata_selmon)[0]
        else:
            # Non-exceedance probability in the basis: empirical within its range, a random
            # pick among tied basis values, the gamma tails beyond it
            if len(basis_mondata_selmon) == 0:
                quantile_val = np.nan
            elif selval <= np.max(basis_mondata_selmon) and selval >= np.min(basis_mondata_selmon):
                sortdata = np.sort(basis_mondata_selmon)
                mvalind = np.where(sortdata == selval)[0]
                if len(mvalind) > 1:
                    randind = rng.choice(mvalind)
                    nonexprob_basis = eprob_basis_selmon[randind]
                else:
                    try:
                        f = interp1d(sortdata, eprob_basis_selmon, kind='linear', fill_value="extrapolate")
                        nonexprob_basis = float(f(selval))
                    except Exception:
                        nonexprob_basis = np.nan
            elif selval > np.max(basis_mondata_selmon):
                cdf_selval = gamma.cdf(selval, parhat_basis[selmon, 0], scale=parhat_basis[selmon, 1])
                cdf_maxval = tprob_basis_selmon[-1] if len(tprob_basis_selmon) > 0 else 0
                cdf_delta = cdf_selval - cdf_maxval
                nonexprob_basis = min(eprob_basis_selmon[-1] + cdf_delta, 0.9999)
            elif selval < np.min(basis_mondata_selmon):
                cdf_selval = gamma.cdf(selval, parhat_basis[selmon, 0], scale=parhat_basis[selmon, 1])
                cdf_minval = tprob_basis_selmon[0] if len(tprob_basis_selmon) > 0 else 0
                cdf_delta = cdf_minval - cdf_selval
                nonexprob_basis = max(eprob_basis_selmon[0] - cdf_delta, 0.0001)
            else:
                nonexprob_basis = np.nan

            # Target value at that probability: empirical within the target's range
            if nonexprob_basis <= np.max(eprob_target_selmon) and nonexprob_basis >= np.min(eprob_target_selmon):
                sortdata = np.sort(target_mondata_selmon)
                try:
                    f = interp1d(eprob_target_selmon, sortdata, kind='linear', fill_value="extrapolate")
                    quantile_val = float(f(nonexprob_basis))
                except Exception:
                    quantile_val = np.nan
            else:
                # Beyond it, the target's gamma quantiles offset from its extreme value
                if not np.isnan(parhat_target[selmon, 0]):
                    if nonexprob_basis > np.max(eprob_target_selmon):
                        extval1 = gamma.ppf(nonexprob_basis, parhat_target[selmon, 0], scale=parhat_target[selmon, 1])
                        extval2 = gamma.ppf(eprob_target_selmon[-1], parhat_target[selmon, 0], scale=parhat_target[selmon, 1])
                        val_delta = extval1 - extval2
                        quantile_val = np.max(target_mondata_selmon) + val_delta
                    elif nonexprob_basis < np.min(eprob_target_selmon):
                        extval1 = gamma.ppf(nonexprob_basis, parhat_target[selmon, 0], scale=parhat_target[selmon, 1])
                        extval2 = gamma.ppf(eprob_target_selmon[0], parhat_target[selmon, 0], scale=parhat_target[selmon, 1])
                        val_delta = extval2 - extval1
                        quantile_val = np.min(target_mondata_selmon) - val_delta
                    else:
                        quantile_val = np.nan
                else:
                    # Without target gamma parameters, the basis gamma offset, scaled to the
                    # target's extreme value
                    if nonexprob_basis > np.max(eprob_target_selmon):
                        extval1 = gamma.ppf(nonexprob_basis, parhat_basis[selmon, 0], scale=parhat_basis[selmon, 1])
                        extval2 = gamma.ppf(eprob_target_selmon[-1], parhat_basis[selmon, 0], scale=parhat_basis[selmon, 1])
                        val_delta = extval1 - extval2
                        quantile_val = (1 + val_delta / np.max(basis_mondata_selmon)) * np.max(target_mondata_selmon)
                    elif nonexprob_basis < np.min(eprob_target_selmon):
                        extval1 = gamma.ppf(nonexprob_basis, parhat_basis[selmon, 0], scale=parhat_basis[selmon, 1])
                        extval2 = gamma.ppf(eprob_target_selmon[0], parhat_basis[selmon, 0], scale=parhat_basis[selmon, 1])
                        val_delta = extval2 - extval1
                        if np.min(target_mondata_selmon) >= 0:
                            quantile_val = (1 - val_delta / np.min(basis_mondata_selmon)) * np.min(target_mondata_selmon)
                        else:
                            quantile_val = (1 + val_delta / np.min(basis_mondata_selmon)) * np.min(target_mondata_selmon)
                    else:
                        quantile_val = np.nan

        quantile_mapped[j] = quantile_val

    out = basis_sim[['year', 'month']].copy()

    if not allow_negative:
        quantile_mapped = np.maximum(0, quantile_mapped)
    
    out['quantile_mapped_value'] = quantile_mapped
    return out