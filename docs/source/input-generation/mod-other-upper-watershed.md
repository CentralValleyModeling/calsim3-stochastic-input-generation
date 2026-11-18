# mod_other/upper_watershed

```{admonition} Repository Module
:class: tip

**Module:** `mod_other/upper_watershed/`  
Upper watershed module preprocessing (Yuba, Don Pedro, etc.)
```
## Scope analysis

This module preprocesses inputs for seven CalSim 3 upper watershed cycles: Upper American, Upper Feather, Upper Yuba Bear, Lower Yuba, Upper Mokelumne, Upper Stanislaus, and Upper Tuolumne Watersheds, each with detailed, isolated operations for its river system.

Analysis of all seven module DSS files identified 104 total terms across the modules. Most of these terms already appear in the main CalSim inventory, generated through other input categories such as CalSimHydro demands, rim inflows, or external elements. After filtering for monthly repeating patterns, zero-value terms, and matches to existing inventory, only 13 terms from 5 modules require new generation: Lower Yuba, Upper Yuba Bear, Upper American, Upper Feather, and Upper Tuolumne Watersheds. The other two modules (Upper Stanislaus and Upper Mokelumne Watersheds) are fully covered by existing inventory.

The table below gives the method of each of the 13 remaining terms. Each script draws its validation figures on a `--product historical` run: the Historical_Unsplit series against the CalSim 3 baseline over WY 1922-2018, with the $R^2$, NSE and PBIAS of the monthly values. The figures label the baseline "Historical" and Historical_Unsplit "Product A (non-det)".

| Term - Part B | Term - Part C | Methodology | Source Watershed Module |
|---------------|:-------------:|:-----------:|:-----------------------:|
| S_PEDRO_SV | STORAGE | Water Year Type Averaging | Upper Tuolumne |
| E_PEDRO_SV | EVAPORATION | Storage-area polynomial (`_5_dnp_evaporation.py`) | Upper Tuolumne |
| UARPFORECASTRELEASE | STORAGE-FORECAST | Water Year Type Averaging | Upper American |
| D_NFA016_ABT002_SV | DIVERSION | Water Year Type Averaging | Upper American |
| MFPFORECASTRELEASE | STORAGE-FORECAST | Water Year Type Averaging | Upper American |
| P184FORECASTRELEASE | STORAGE-FORECAST | Water Year Type Averaging | Upper American |
| C_NFA048_SV | CHANNEL | Quantile Mapping | Upper American |
| C_STH007_SV | CHANNEL | Water Year Type Averaging | Upper Yuba Bear |
| PGE_WY_ALLOCATION_SV | RATIO | Threshold Optimization | Upper Yuba Bear |
| C_SFY007_SV | CHANNEL | Quantile Mapping | Upper Yuba Bear |
| C_MFY044_SV | CHANNEL | Hybrid (QM + WYT) | Upper Yuba Bear |
| D_SLT009_SCT000_SV | DIVERSION | Water Year Type Averaging | Upper Feather |
| C_DER001_SV | CHANNEL | Quantile Mapping | Lower Yuba |


## Methodology overview

Four different approaches are applied to reconstruct the studied upper watershed terms:

**1- Water Year Type Monthly Averaging (WYT):** Groups historical months by water year type (Wet, Above Normal, Below Normal, Dry, Critical) and assigns the corresponding monthly mean to each synthetic year. This approach captures seasonal demand and operational patterns that vary with overall water availability but not with year-to-year flow variability. It is the preferred fallback when correlation with the rim inflows is too weak for quantile mapping.

**2- Quantile Mapping (QM):** Each term has a matching term, a CalSim 3 rim inflow or a sum of rim inflows. The map is a pass fit (`utils/qmap_fit.py`): fitted from the CalSim 3 matching term to the CalSim 3 target over WY 1950-2018, and applied to the rim-inflow model's series of the matching term in every set.

**3- Hybrid (QM + WYT):** Averages the QM and WYT reconstructions to blend interannual variability with stable seasonal structure. This mitigates peak overshoot or noise that pure QM can introduce when predictor correlation is moderate. It is applied where QM alone is insufficient but the term still shows meaningful year-to-year signal.

**4- Threshold Optimization:** Defines a step-function mapping from an annual flow index to a discrete output value, with threshold boundaries optimized to maximize correlation with historical observations. The same technique applies to other CalSim inputs governed by threshold-triggered operational rules.

---

## 1. Water Year Type Averaging

Eight upper watershed terms are reconstructed using WYT monthly averaging, spanning the Upper Tuolumne, Upper American, Upper Yuba Bear, and Upper Feather watershed modules.

### S_PEDRO_SV (Storage, Upper Tuolumne)

Don Pedro storage is a pre-processed input to the Upper Tuolumne Watershed module and enters State and Federal Project (SFP) sharing account calculations. Direct quantile mapping of storage levels and quantile mapping of monthly change-in-storage (delta-S) were both evaluated but rejected: the former introduces abrupt discontinuities at water year boundaries when splicing sequences from different historical analogues, while the latter accumulates mapping errors across monthly integration steps causing trajectories to drift away from the plausible storage range over multi-year dry periods. 

San Joaquin Water Year Type (WYT) monthly averaging was adopted as the final methodology, taking the mean Don Pedro storage for each of the five WYT classes (Wet, Above Normal, Below Normal, Dry, Critical) and assigning the corresponding class mean to each synthetic month.

#### Validation

```{figure} figures/upper-watershed_S_PEDRO_SV.png
:name: fig-s-pedro-sv
:width: 100%
S_PEDRO_SV (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018: monthly time series (left) and non-exceedance CDF (right), from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.45$, NSE = 0.45 and PBIAS = -0.8%, with a mean storage of 1,438 TAF against the baseline's 1,450 TAF. It follows the seasonal fill and drawdown, but the class means never go below 882 TAF. The baseline falls below that level in 100 months of WY 1924-1925, 1931-1932, 1961-1963, 1977-1978, 1988-1993 and 2014-2016, down to 387 TAF in November 1977. The SFP sharing account calculations that read this storage depend mainly on the annual year type, which the reconstruction carries.

### E_PEDRO_SV (Evaporation, Upper Tuolumne)

`_5_dnp_evaporation.py` computes Don Pedro evaporation in CFS from the reconstructed storage S_PEDRO_SV and the Don Pedro evaporation rate ER_PEDRO (in/month) of {doc}`mod-reservoir-evaporation`. A degree-2 polynomial in storage, fitted to the surface area back-calculated from the CalSim 3 storage, rate and evaporation, gives the surface area. Over WY 1922-2018 the Historical_Unsplit series has $R^2 = 0.97$ and NSE = 0.96 against the baseline, and 53.5 TAF/yr against 55.7 TAF/yr (-4.0%).

### UARPFORECASTRELEASE (Storage-Forecast, Upper American)

Upper American River forecast release is a storage-forecast signal for the upstream reservoirs feeding Folsom Lake, expressed in TAF and oscillating between negative winter values (reservoir holding, reduced releases) and positive summer values (augmented releases). The term feeds into Folsom envelope calculations where Folsom full natural flow is adjusted by forecast release to set operating targets. 

Sacramento Valley Water Year Type monthly averaging assigns the mean monthly forecast release of each of the five WYT classes to each synthetic month.

#### Validation

```{figure} figures/upper-watershed_UARPFORECASTRELEASE.png
:name: fig-uarpforecastrelease
:width: 100%
UARPFORECASTRELEASE (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.77$ and NSE = 0.77; it reproduces the seasonal sign reversal and the larger releases of wet years. Its months span -79 to 52 TAF, inside the baseline's -127 to 79 TAF. The PBIAS of 836% carries no meaning for this signed term: its positive and negative months nearly cancel, and the baseline averages 0.01 TAF a month.

### MFPFORECASTRELEASE (Storage-Forecast, Upper American)

Middle Fork Pit forecast release is a storage-forecast signal for the Middle Fork American River reservoirs upstream of Folsom Lake, following the same seasonal regulation pattern as UARPFORECASTRELEASE, which is negative values in winter (reservoir holding) and positive values in summer (augmented releases). It uses Sacramento Valley WYT monthly averaging. 

#### Validation

```{figure} figures/upper-watershed_MFPFORECASTRELEASE.png
:name: fig-mfpforecastrelease
:width: 100%
MFPFORECASTRELEASE (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.73$ and NSE = 0.73. The class means smooth the deepest winter holds: the reconstruction reaches -76 TAF, the baseline -151 TAF. The PBIAS of -2,213% is an artifact of the near-zero denominator, since the baseline averages -0.01 TAF a month.

### P184FORECASTRELEASE (Storage-Forecast, Upper American)

P184 forecast release is the third American River storage forecast term exhibiting the same seasonal regulation pattern as UARPFORECASTRELEASE and MFPFORECASTRELEASE. The three forecast release terms collectively drive Folsom storage envelope management. Sacramento Valley Water Year Type monthly averaging assigns the mean monthly forecast release of each WYT class to each synthetic month.

#### Validation

```{figure} figures/upper-watershed_P184FORECASTRELEASE.png
:name: fig-p184forecastrelease
:width: 100%
P184FORECASTRELEASE (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.76$ and NSE = 0.76. Its months span -12.1 to 7.4 TAF, the baseline's -19.1 to 9.6 TAF. The baseline averages 0.003 TAF a month, so the PBIAS of 518% is again an artifact of the near-zero denominator.

### D_NFA016_ABT002_SV (Diversion, Upper American)

North Fork American River at Auburn Tunnel Pump Station diversion follows a highly consistent seasonal pattern, cycling between near-zero winter values and a near-constant ~2.1 TAF in active diversion months. It uses Sacramento Valley WYT monthly averaging. 

#### Validation

```{figure} figures/upper-watershed_D_NFA016_ABT002_SV.png
:name: fig-d-nfa016-abt002-sv
:width: 100%
D_NFA016_ABT002_SV (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.98$, NSE = 0.98 and PBIAS = 0.5%, with 9.20 TAF/yr against the baseline's 9.15 TAF/yr.

### C_STH007_SV (Channel Flow, Upper Yuba Bear)

Newcastle Powerplant near Newcastle channel flow exhibits a seasonal pattern governed by operational releases and inter-basin transfers that correlate more strongly with overall water year conditions than with individual monthly flows. It uses Sacramento Valley WYT monthly averaging. 

#### Validation

```{figure} figures/upper-watershed_C_STH007_SV.png
:name: fig-c-sth007-sv
:width: 100%
C_STH007_SV (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.86$, NSE = 0.86 and PBIAS = -1.9%, with 94.3 TAF/yr against the baseline's 96.1 TAF/yr. The class means peak at 13.8 TAF in a month; the baseline's peaks reach 18.3 TAF.

### D_SLT009_SCT000_SV (Diversion, Upper Feather)

Diversion at Slate Creek Tunnel in the Upper Feather watershed follows a consistent seasonal pattern, cycling between near-zero winter values and peaks of approximately 18-21 TAF in high-diversion months. It uses Sacramento Valley WYT monthly averaging. 

#### Validation

```{figure} figures/upper-watershed_D_SLT009_SCT000_SV.png
:name: fig-d-slt009-sct000-sv
:width: 100%
D_SLT009_SCT000_SV (TAF), Historical_Unsplit WYT reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_1_wyt_monthlyavg.py --product historical`.
```

The reconstruction has $R^2 = 0.86$, NSE = 0.86 and PBIAS = -4.1%, with 73.8 TAF/yr against the baseline's 77.0 TAF/yr. Its largest month is 17.9 TAF, the baseline's 20.5 TAF.

---

## 2. Quantile Mapping

Three upper watershed channel flow terms are quantile-mapped from rim inflows, covering the Upper American, Upper Yuba Bear, and Lower Yuba watershed modules.

### C_NFA048_SV (Channel Flow, Upper American)

North Fork American channel flow is quantile-mapped from `I_NFA054`, the CalSim 3 matching term (highest R-squared correlation to C_NFA048_SV across the full CS3 input DSS screening).

#### Validation

```{figure} figures/upper-watershed_C_NFA048_SV.png
:name: fig-c-nfa048-sv
:width: 100%
C_NFA048_SV (TAF), Historical_Unsplit quantile map against the CalSim 3 baseline, WY 1922-2018, from `_2_qmap.py --product historical`.
```

The quantile map has $R^2 = 0.88$, NSE = 0.88 and PBIAS = -2.0%, with 350.4 TAF/yr against the baseline's 357.7 TAF/yr. The largest months fall short: 200 TAF against the baseline's 286 TAF, and the CDF of Historical_Unsplit lies under the baseline's at the top of the range.

### C_SFY007_SV (Channel Flow, Upper Yuba Bear)

South Fork Yuba channel flow is quantile-mapped from the sum of 45 Folsom arcs (the arcs of UNIMP_FOLS less I_RUB002, which is zero). `FOLSOM_INFLOW` has the highest R-squared correlation to C_SFY007_SV across the full CS3 input DSS screening, but it is itself a quantile-mapped alias of UNIMP_FOLS, so the map reads the arcs instead.

#### Validation

```{figure} figures/upper-watershed_C_SFY007_SV.png
:name: fig-c-sfy007-sv
:width: 100%
C_SFY007_SV (TAF), Historical_Unsplit quantile map against the CalSim 3 baseline, WY 1922-2018, from `_2_qmap.py --product historical`.
```

South Fork Yuba flow comes out 5.7% low (PBIAS), at 282.0 TAF/yr against the baseline's 299.1 TAF/yr, with $R^2 = 0.84$ and NSE = 0.84. Its largest month is 226 TAF, the baseline's 290 TAF.

### C_DER001_SV (Channel Flow, Lower Yuba)

Lower Yuba channel flow is quantile-mapped from the sum of the four Deer Creek arcs: `I_DER001`, `I_DER004`, `I_SCOTF` and `I_SFD003`.

#### Validation

```{figure} figures/upper-watershed_C_DER001_SV.png
:name: fig-c-der001-sv
:width: 100%
C_DER001_SV (TAF), Historical_Unsplit quantile map against the CalSim 3 baseline, WY 1922-2018, from `_2_qmap.py --product historical`.
```

The quantile map has $R^2 = 0.89$, NSE = 0.89 and PBIAS = 1.8%, with 82.0 TAF/yr against the baseline's 80.6 TAF/yr. Its largest month is 77.8 TAF, the baseline's 92.5 TAF.

---

## 3. Hybrid (QM + WYT)

One upper watershed term employs the hybrid methodology, blending quantile mapping and WYT averaging to handle a term where neither approach alone performs adequately.

### C_MFY044_SV (Channel Flow, Upper Yuba Bear)

Middle Fork Yuba minimum channel flow shows unusual peak patterns that neither pure quantile mapping nor pure WYT averaging captures fully on its own. Pure QM tends to overfit to extreme years and can introduce peak overshoot, while WYT averaging smooths out year-to-year variability that is physically meaningful in the Middle Fork system. The hybrid approach averages the two reconstructions to blend interannual variability from QM with the stable seasonal structure from WYT, mitigating peak overshoot while preserving the year-to-year signal present in the historical record.

The QM component is a pass fit from the sum of the two Middle Yuba arcs, `I_JKSMD` and `I_MFY013`. For the WYT component, San Joaquin Water Year Type monthly averaging is used, computing the conditional monthly mean for each of the five WYT classes and assigning the corresponding class mean to each synthetic month. The final reconstruction is the arithmetic average of the two component series.

#### Validation

```{figure} figures/upper-watershed_C_MFY044_SV.png
:name: fig-c-mfy044-sv
:width: 100%
C_MFY044_SV (TAF), Historical_Unsplit hybrid against the CalSim 3 baseline, WY 1922-2018, from `_3_hybrid.py --product historical`.
```

The hybrid has $R^2 = 0.69$, NSE = 0.69 and PBIAS = -2.6%, with 22.1 TAF/yr against the baseline's 22.7 TAF/yr. The wet-season peaks come out lower: the largest month is 37.1 TAF, the baseline's 56.5 TAF.

---

## 4. Threshold Optimization

One upper watershed term employs threshold optimization, where discrete output values are determined by optimized annual flow index thresholds.

### PGE_WY_ALLOCATION_SV (Ratio, Upper Yuba Bear)

PG&E Water Year Allocation ratio determines contractual water allocation as a function of annual water availability, with values ranging from 0.40 (severe shortage) to 1.00 (full allocation). All allocation changes occur in May each year, with the ratio transitioning from 1.0 to a restricted level and persisting through the following April before resetting. The term appears in the Upper Yuba Bear module as it affects Stanislaus River system operations through PG&E facilities.

The baseline holds 26 distinct ratios over WY 1922-2018, from 0.39 to 1.00, and the reconstruction uses five levels: 1.00, 0.90, 0.80, 0.60 and 0.40. The fit takes the annual Folsom unimpaired flow of CalSim 3 (UNIMP_FOLS) as its index, with optimized boundaries separating the five levels. Initial trial-and-error threshold selection achieved $R^2 = 0.75$. Excel Solver's GRG Nonlinear algorithm then refined the four boundaries simultaneously to maximize $R^2$, improving to $R^2 = 0.90$ on UNIMP_FOLS:

| Annual Folsom Unimpaired Flow (TAF) | Allocation Ratio |
|-------------------------------------|:----------------:|
| $\leq$ 488 | 0.40 |
| 489 -- 801 | 0.60 |
| 802 -- 957 | 0.80 |
| 958 -- 1,146 | 0.90 |
| $>$ 1,146 | 1.00 |

The exact Solver-optimized threshold boundaries are 488.24, 800.72, 957.08, and 1,146.02 TAF. The Solver optimization approach applies to other threshold-based CalSim inputs: by parameterizing threshold boundaries and using a nonlinear solver to maximize correlation with historical values, the workflow avoids subjective manual threshold selection. The logic applies from May of the triggering water year through the following April and has been implemented in Python (`_4_pge_wy_allocation.py`) for production runs.

`_4_pge_wy_allocation.py` applies the thresholds to the water-year total of the rim-inflow SV FOLSM_INFLOW in every set (`reference/PGE_WY_ALLOCATION_config.json`). Applied to the CalSim 3 inputs over WY 1922-2018, the thresholds match the baseline ratio with $R^2 = 0.90$ from UNIMP_FOLS and $R^2 = 0.75$ from FOLSM_INFLOW. Reading FOLSM_INFLOW is an error: the thresholds belong to UNIMP_FOLS, the index of the fit. The delivered PGE_WY_ALLOCATION_SV of all three sets reads FOLSM_INFLOW until the code changes and `_4_pge_wy_allocation.py` reruns.

#### Validation

```{figure} figures/upper-watershed_PGE_WY_ALLOCATION_SV.png
:name: fig-pge-wy-allocation-sv
:width: 100%
PGE_WY_ALLOCATION_SV, Historical_Unsplit threshold reconstruction against the CalSim 3 baseline, WY 1922-2018, from `_4_pge_wy_allocation.py --product historical`.
```

The Historical_Unsplit ratio has $R^2 = 0.78$, NSE = 0.74 and PBIAS = 2.1%. It falls below 1.0 in 13 of the 97 water years, the baseline in 25, and the baseline's ratios between the five levels show in the CDF as steps the reconstruction does not have.
