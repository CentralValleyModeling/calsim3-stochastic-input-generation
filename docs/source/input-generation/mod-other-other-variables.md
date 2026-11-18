# mod_other/miscellaneous

```{admonition} Repository Module
:class: tip

**Module:** `mod_other/miscellaneous/`  
Miscellaneous operational variables
```


Miscellaneous CalSim study variables span flow terms, return flows, allocations, and indices that do not fit the established categories. They use a range of reconstruction approaches for cases where standard quantile mapping is unsuitable or where a variable has its own governing logic. The inventory also files the B120 forecasts (Goodyear and Smartville, February to May) and WYT_SAC_VA_ under this category, and the DCR 2023 baseline uses none of them.

## Scope analysis

| Term - Part B | Term - Part C | Methodology |
|---------------|:-------------:|:-----------:|
| TULE_WET_INDX | FRIANT-INDX | Quantile Mapping |
| DELTAACCRETIONFORNDOI | FLOW | Direct Calculation |
| C_CBD001HIST | FLOW | Hybrid (QM + WYT) |
| C_KLR005HIST | FLOW | Hybrid (QM + WYT) |
| R_60N_NA4_SJR022_SV | RETURN-FLOW | Water Year Type Averaging |
| R_RFS71A_OMR039_SV | RETURN-FLOW | Water Year Type Averaging |
| EBTML_LOSS | LOSS | Water Year Type Averaging |
| CAP_C_CAA238_CVC_F, CAP_C_CAA238_CVC_R | CAPACITY | Repeating Time Series |

## Methodology overview

The module reconstructs the miscellaneous terms by five approaches. Each script draws its validation figures on a `--product historical` run: the Historical_Unsplit series against the CalSim 3 baseline over WY 1922-2018, with the $R^2$, NSE and PBIAS of the monthly values. The figures label the baseline "Historical" and Historical_Unsplit "Product A (non-det)".

1. Water year type monthly averaging (WYT) groups historical months by water year type (Wet, Above Normal, Below Normal, Dry, Critical) and assigns the corresponding monthly mean to each synthetic year. This approach captures seasonal demand and operational patterns that vary with overall water availability but not with year-to-year flow variability. It is the preferred fallback when correlation with the rim inflows is too weak for quantile mapping. Here it builds the SJR return flows and the EBMUD terminal reservoir loss.

2. Quantile mapping (QM) maps the empirical CDF of a rim-inflow predictor onto the empirical CDF of the target CalSim term. The Tule Wetlands Index is mapped from Don Pedro inflow (I_PEDRO) with an absorb fit (`utils/qmap_fit.py`): fitted from the rim-inflow model's Historical_Unsplit predictor to the CalSim 3 target over WY 1950-2018, so the term keeps CalSim 3's level.

3. The hybrid (QM + WYT) averages the QM and WYT reconstructions to blend interannual variability with stable seasonal structure. This mitigates peak overshoot or noise that pure QM can introduce when predictor correlation is moderate, while avoiding the overly smooth patterns of pure WYT averaging. It builds Colusa Basin Drain and Knights Landing Ridge Cut, where QM alone produced physically unrealistic peak overshoots up to 900 TAF against a baseline maximum of 592 TAF.

4. Direct calculation applies a physical formula derived from the governing source data rather than statistical mapping. It builds the NDOI precipitation accretion, whose monthly volume comes from the set's precipitation at the grid cell nearest the Stockton gauge and the Delta and watershed areas. This preserves the physical relationship between precipitation and accretion volume that statistical approaches failed to reproduce.

5. A repeating time series repeats a recent period of stable, infrastructure-constrained values across the full synthetic sequence. It builds the Cross Valley Canal capacity terms, whose post-2009 values reflect fixed operational limits rather than hydrology-driven variability, making statistical reconstruction unnecessary.

---

## 1. Water Year Type Averaging

Three miscellaneous terms are reconstructed using WYT monthly averaging: two San Joaquin River return flow channels and the EBMUD terminal reservoir loss. The same script builds the rim-inflow SV I_JBP006 (below).

### R_60N_NA4_SJR022_SV (Return Flow, San Joaquin River)

SJR return flow at Woodbridge Irrigation District is agricultural drainage returning to the San Joaquin River system, cycling seasonally between near-zero winter values and peak return flows of approximately 0.7 TAF in active irrigation months. San Joaquin Valley Water Year Type monthly averaging assigns the mean monthly return flow of each of the five WYT classes to each synthetic month.

#### Validation

```{figure} figures/miscellaneous_R_60N_NA4_SJR022_SV.png
:name: fig-r60n-na4-sjr022-sv
:width: 100%
R_60N_NA4_SJR022_SV (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018: monthly time series (left) and non-exceedance CDF (right), from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.97$, NSE = 0.97 and PBIAS = -0.8%, and it delivers 2.68 TAF/yr against the baseline's 2.70 TAF/yr. Its largest month is 0.67 TAF, where the baseline peaks at 0.82 TAF, so the class means trim the upper tail of the CDF.

### R_RFS71A_OMR039_SV (Return Flow, San Joaquin River)

Westside SJR return flow at Byron Bethany Irrigation District is a second category of agricultural and municipal return flows to the San Joaquin River, with historical values reaching approximately 0.20 TAF. The same San Joaquin Valley Water Year Type monthly averaging is applied, identical in structure to the R_60N approach above.

#### Validation

```{figure} figures/miscellaneous_R_RFS71A_OMR039_SV.png
:name: fig-r-rfs71a-omr039-sv
:width: 100%
R_RFS71A_OMR039_SV (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_1_wyt_monthlyavg.py --product historical`.
```

With $R^2 = 0.53$, NSE = 0.53 and PBIAS = -2.8%, this term has the lowest scores of the three miscellaneous WYT terms; it delivers 0.67 TAF/yr against the baseline's 0.69 TAF/yr. The class means follow the seasonal timing of the return flow but not its month-to-month peaks, which come from storm runoff and irrigation scheduling. The correlation screening found no stronger predictor, and the volume is small, so the term keeps the WYT reconstruction.

### EBTML_LOSS (Loss, EBMUD Terminal Reservoir Loss)

East Bay Municipal Utility District terminal reservoir loss is the operational evaporation and seepage loss from EBMUD terminal storage facilities, with a consistent seasonal pattern between approximately 11 CFS in winter and 35 CFS in summer. Water year type averaging was selected for consistency with the broader project framework, though a repeating time series approach would also have been viable given the stable post-2009 behavior.

#### Validation

```{figure} figures/miscellaneous_EBTML_LOSS.png
:name: fig-ebtml-loss
:width: 100%
EBTML_LOSS (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.99$, NSE = 0.99 and PBIAS = -0.4%: 16.79 TAF/yr against the baseline's 16.86 TAF/yr. Its months range from 0.70 to 2.18 TAF, the baseline's from 0.58 to 2.25 TAF. Season and infrastructure capacity govern the terminal reservoir loss more than the hydrology of the year does, so monthly means by year type reproduce it closely.

### I_JBP006 (Inflow, James Bypass)

The rim-inflow model has no arc for the James Bypass inflow, so `_1_wyt_monthlyavg.py` builds I_JBP006 from the San Joaquin water year types: each synthetic month takes the baseline's mean for that month and year type over WY 1922-2021. The inventory counts it under Rim Inflow ({doc}`mod-hydrology-rim-inflow`). Part of the Historical_Unsplit run's Mendota Pool and Vernalis differences from the baseline comes from this term ({doc}`../calsim-run/historical_unsplit_diagnosis`).

---

## 2. Quantile Mapping

Quantile mapping from a rim inflow reconstructs one miscellaneous term.

### TULE_WET_INDX (Flow, Tulare Basin Wetlands Index)

The Tule Wetlands Index tracks wetland conditions in the Tulare Basin, reconstructed through quantile mapping with Don Pedro inflow (I_PEDRO) as the predictor. While the predictor correlation of $R^2 = 0.71$ sits at the lower threshold for effective quantile mapping, the approach preserves the statistical relationship between Don Pedro inflows and wetland conditions that WYT averaging alone cannot capture.

#### Validation

```{figure} figures/miscellaneous_TULE_WET_INDX.png
:name: fig-tule-wet-indx
:width: 100%
TULE_WET_INDX (TAF), Historical_Unsplit quantile map against the CalSim 3 baseline, WY 1922-2018, from `_4_qmap.py --product historical`.
```

The quantile map has $R^2 = 0.74$, NSE = 0.73 and PBIAS = -1.0%, with 134.0 TAF/yr against the baseline's 135.3 TAF/yr. The CDFs overlap over the whole range. The misses are in the timing and size of single wet-season peaks: some years carry a peak the baseline does not have, others lack one, and the largest month reaches 149 TAF against the baseline's 167 TAF. The absorb fit uses WY 1950-2018, which lies inside the comparison window.

---

## 3. Hybrid (QM + WYT)

Two miscellaneous flow terms employ the hybrid methodology, combining quantile mapping and WYT averaging to handle cases where neither approach alone performs adequately without producing physically unrealistic peak overshoots. Both terms are approximately 95% correlated with each other and share one predictor, `I_BRC003`, with an absorb fit.

### C_CBD001HIST (Flow, Colusa Basin Drain)

Colusa Basin Drain is combined USGS gauge flow through a drainage channel that returns agricultural and flood waters to the Sacramento River system, with annual peaks sometimes reaching 500 TAF. Correlation testing across approximately 200 flow locations identified `I_BRC003` as the best predictor, achieving $R^2 = 0.70$. While this approaches the 0.7 threshold for standard quantile mapping, QM alone produced extreme peak overshoots up to 900 TAF, physically unrealistic values that would cause CalSim to simulate impossible drainage flows. The hybrid approach averages the QM and WYT reconstructions to eliminate overshoots while preserving more realistic inter-annual variability than pure WYT averaging:

$$V_{hybrid} = \frac{V_{QM} + V_{WYT}}{2}$$

#### Validation

```{figure} figures/miscellaneous_C_CBD001HIST.png
:name: fig-c-cbd001hist
:width: 100%
C_CBD001HIST (TAF), Historical_Unsplit hybrid against the CalSim 3 baseline, WY 1922-2018, from `_3_hybrid.py --product historical`.
```

The hybrid has $R^2 = 0.66$, NSE = 0.64 and PBIAS = -0.5%, with 496.0 TAF/yr against the baseline's 498.3 TAF/yr. Its largest month is 364 TAF, where the baseline reaches 592 TAF, and its smallest is 5.5 TAF, where the baseline reaches zero. The CDFs agree through the moderate flows that make up most months.

### C_KLR005HIST (Flow, Knights Landing Ridge Cut)

Knights Landing Ridge Cut represents a second Sacramento Valley drainage channel with approximately 95% correlation to Colusa Basin Drain. The same `I_BRC003` predictor achieves $R^2 = 0.52$ for this term (well below the quantile mapping threshold), and QM alone produced the same category of extreme peak overshoots as for C_CBD001HIST. The hybrid methodology is applied identically, averaging QM and WYT reconstructions to constrain values within historical ranges while maintaining appropriate variability.

#### Validation

```{figure} figures/miscellaneous_C_KLR005HIST.png
:name: fig-c-klr005hist
:width: 100%
C_KLR005HIST (TAF), Historical_Unsplit hybrid against the CalSim 3 baseline, WY 1922-2018, from `_3_hybrid.py --product historical`.
```

The hybrid has $R^2 = 0.74$, NSE = 0.71 and PBIAS = -4.8%, with 240.3 TAF/yr against the baseline's 252.4 TAF/yr. As for Colusa Basin Drain, its largest month (364 TAF) stays well below the baseline's (592 TAF).

---

## 4. Direct Calculation

One miscellaneous term is reconstructed through a direct physical formula derived from the governing source data, rather than through statistical mapping.

### DELTAACCRETIONFORNDOI (Flow, NDOI Precipitation Accretion)

NDOI precipitation accretion represents direct precipitation onto Delta water surfaces used in Dayflow calculations. Multiple statistical approaches were evaluated and rejected before the direct calculation method was adopted. The formula computes monthly accretion volume as precipitation depth converted to volume with time-varying area adjustments:

$$V_{precip} = \frac{P_{Stockton}}{12} \times A_{Delta} \times C_{ratio}$$

where $P_{Stockton}$ is the set's monthly precipitation in inches at the grid cell nearest Stockton Fire Station 4, $A_{Delta}$ is the Delta service area of 679,699 acres, and $C_{ratio}$ is $A_{Delta}$ over a watershed area of 682,230 acres to WY 1955, 738,000 acres in WY 1956-1980 and 682,230 acres from WY 1981. Product B uses 682,230 acres throughout.

#### Validation

```{figure} figures/miscellaneous_DELTAACCRETIONFORNDOI.png
:name: fig-ndoi-precip-accretion
:width: 100%
DELTAACCRETIONFORNDOI (TAF), Historical_Unsplit direct calculation against the CalSim 3 baseline, WY 1922-2018, from `_2_DeltaAccretionForNDOI.py --product historical`.
```

The direct calculation has $R^2 = 0.92$, NSE = 0.91 and PBIAS = -9.4%. It gives 754.8 TAF/yr against the baseline's 832.8 TAF/yr, and its largest month is 503 TAF against the baseline's 501 TAF. The shortfall comes from the precipitation of the grid cell. The Historical_Unsplit cell nearest Stockton (37.97 N, 121.34 W) averages 13.6 in/yr, where the baseline implies 15.1 in/yr. Historical_Climate_LTO gives 15.0 in/yr at the same cell, and the formula on it reproduces the baseline's volume within 0.1%.

---

## 5. Repeating Time Series

Two Cross Valley Canal capacity terms employ a repeating time series, using the stable post-2009 period as the representative pattern repeated across the full synthetic sequence.

### CAP_C_CAA238_CVC_F and CAP_C_CAA238_CVC_R (Capacity, Cross Valley Canal)

Forward and reverse conveyance capacity constraints on the Cross Valley Canal do not vary with hydrology in the historical record, reflecting fixed infrastructure limits rather than dynamic allocation. Post-2009 values exhibit consistent behavior indicative of operational capacity limits set by physical canal infrastructure. The repeating time series methodology uses this stable recent period as the representative pattern, applied to Historical_Unsplit, Product A and every Product B chunk.


