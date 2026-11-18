# mod_reservoir/storage_curves

```{admonition} Repository Module
:class: tip

**Module:** `mod_reservoir/storage_curves/`  
Reservoir storage reconstruction and rule curves
```
## Methodology overview

Reservoir storage curves define operational "level" targets, flood control
reservation space, top of conservation, and minimum pool thresholds for
major California reservoirs in CalSim 3.

The validation below compares the Historical_Unsplit series with the CalSim 3 baseline SVs (DCR 2023) over WY 1922-2018. `_1_wyt_index_curves.py`, `_2_qmap.py` and `_4_oroville_level5.py` draw the figures with `--product historical`, and the figures label Historical_Unsplit "Product A (non-det)".

Seven series are reconstructed and grouped by how they are generated:

1. **Quantile Mapping**: reconstructs the target series from a strongly
   correlated hydrologic basis series by mapping between their monthly
   empirical distributions, fitted once on WY 1950-2018 and applied to
   every set; used for Mammoth Pool storage
   (`MAMMOTH_STORAGE`) with Millerton inflow as the basis
2. **Wetness Index Rule Curve**: implements the USACE flood
   control rule curve for Lake Oroville, in which daily Feather River
   basin precipitation drives an antecedent wetness index that sets the
   required flood reservation space and the daily top of conservation
   target; end of month values are extracted from the daily values for
   the CalSim input series (`S_OROVLLEVEL5`)
3. **WYT Target Assignment**: assigns the fixed storage target defined
   for each Sacramento Valley water year type (W/AN/BN/D/C) in the
   DCR 2023 CalSim 3 benchmark to the synthetic WYT classification,
   applied on a calendar year basis so October-December retain the
   prior water year's classification; used for Shasta Level 2, Trinity
   Levels 2 and 3, and Folsom Level 2 (`S_SHSTALEVEL2`, `S_TRNTYLEVEL2`,
   `S_TRNTYLEVEL3`, `S_FOLSMLEVEL2`)
4. **Fixed Monthly Schedule**: repeats a constant 12-month storage
   schedule throughout the sequence; used for Don Pedro Level 4
   (`S_PEDROLEVEL4`), whose historical input follows the fixed schedule
   except for a few short departures

---

### 1. Quantile mapping

Mammoth Pool storage (`MAMMOTH_STORAGE`) is the only storage curve series
reconstructed with quantile mapping. The reconstruction uses Millerton inflow as the hydrologic basis variable because it provides a
representative runoff signal with similar seasonal timing and a monthly
historical correlation of $R = 0.76$ with the Mammoth Pool storage target
over WY 1922-2021.

In DSS terms, the pair is `MAMMOTH_STORAGE / STORAGE` as the target and
`I_MLRTN / INFLOW` as the basis, with reconstructed values bounded
between 0 and 123 TAF. The procedure follows the same quantile mapping
implementation used elsewhere in the pipeline
(`utils/quantile_mapping.py`), stratified by month to preserve seasonal
distributions.
The map is a pass fit (`utils/qmap_fit.py`): fitted from CalSim 3's
Millerton inflow to CalSim 3's Mammoth Pool storage over WY 1950-2018
(`CalSim3/__calsim_sv_default__.dss`) and applied to the rim-inflow
model's Millerton inflow of each set.

#### Validation

The Historical_Unsplit series reaches $R^2 = 0.82$ (NSE = 0.82,
PBIAS = -1.8%) and follows the seasonal cycle of the baseline: its May
and June means are 101.3 and 108.7 TAF against the baseline's 103.9 and
110.1 TAF. The largest departure is the 2012-2015 drought. Over
WY 2012-2015 the baseline averages 44.9 TAF and reaches 121.2 TAF, while
Historical_Unsplit averages 34.5 TAF and peaks at 87.0 TAF.

![Mammoth Pool QM Validation](figures/storage-curves_mammoth-storage.png)

*Mammoth Pool storage (MAMMOTH_STORAGE), WY 1922-2018: the
Historical_Unsplit series quantile-mapped from the rim-inflow model's
Millerton inflow against the CalSim 3 baseline, as monthly time series and non-exceedance
CDF ($R^2 = 0.82$).*

---

### 2. Wetness index rule curve

Oroville Level 5 represents the reservoir top of conservation storage used
for flood-control operations. The rule curve follows the U.S. Army Corps of
Engineers Water Control Manual for Oroville Dam (USACE, 1970), in
which the allowable conservation storage varies seasonally and depends on
antecedent watershed wetness.

Daily precipitation is first converted to a Feather River basin
wetness index. The wetness index is then translated into a flood reservation
requirement and, finally, into a daily top of conservation storage target.
End of month values are written as the CalSim 3 input series
`S_OROVLLEVEL5`.

```{mermaid}
flowchart TD
    PRECIP["Daily Feather River<br/>Basin Precipitation"] --> WET["Wetness Index<br/>x(t) = 0.97 x(t-1) + p(t)"]
    WET --> RES["Required Flood Reservation R(x)<br/>368.2 - 737.3 TAF"]
    RES --> SMIN["Flood Season Storage Target<br/>S_min = S_max - R(x)"]

    SMIN --> SEASON
    subgraph SEASON["Seasonal Rule Curve"]
        direction LR
        RAMP["Sep 15 - Oct 15<br/>Linear Drawdown to S_min"] --> HOLD["Oct 15 - Mar 31<br/>Target Follows S_min"] --> REFILL["Mar 31 - Sep 15<br/>Refill to S_max"]
    end
    SEASON --> EOM["End of Month Values"]

    EOM --> OUT["CalSim Input Series<br/>S_OROVLLEVEL5"]

    style PRECIP fill:#264653,color:#fff
    style OUT fill:#2d6a4f,color:#fff
```

_Oroville Level 5 reconstruction workflow, from daily Feather River basin precipitation through the wetness index and seasonal rule curve to the monthly CalSim input series._

#### Storage capacity adjustment

The USACE Oroville flood-control rule curve was originally based on a gross
pool capacity of approximately 3,538 TAF at elevation 900 feet, with
750 TAF allocated to flood-control storage. Recent DWR bathymetric mapping
using 2021 LiDAR and 2022 multibeam-sonar data revised Lake Oroville's
capacity to approximately 3,424.8 TAF (DWR, 2024). This is about
113 TAF less than the original 1968 estimate.

The USACE Water Control Manual defines the flood-control requirement in terms of reservoir elevation and required flood-reservation space, and its listed storage volumes are tied to the manual's historical area-capacity curve. Because CalSim `S_OROVLLEVEL5` input is expressed as a storage volume, the revised bathymetry means the elevation that historically corresponded to 3,538 TAF of gross pool capacity now corresponds to 3,424.8 TAF.

#### Wetness index method
The Oroville wetness-index method implements the Lake Oroville flood-control
rule-curve logic summarized by Knowles and Cronkite-Ratcliff (2018).

The wetness index is computed recursively from daily Feather River basin
precipitation:

$$
x_t = 0.97\, x_{t-1} + p_t
$$

where $x_t$ is the wetness index for day $t$, $x_{t-1}$ is the previous
day's wetness index, and $p_t$ is the basin-averaged daily precipitation.
The wetness index is bounded between 3.5 and 11.0. Lower wetness values
represent drier antecedent conditions and require less flood reservation
space; higher wetness values represent wetter antecedent conditions and
require more flood reservation space.

The flood reservation volume is interpolated between the adjusted endpoint
values:

$$
R(x_t) = \text{interp}(x_t;\ [3.5, 11.0],\ [368.2, 737.3])
$$

where $R(x_t)$ is the required flood reservation in TAF. The corresponding
minimum flood-season top-of-conservation storage is:

$$
S_{\min}(x_t) = S_{\max} - R(x_t)
$$

where $S_{\max}$ is the adjusted maximum storage capacity.

#### Seasonal rule curve translation

The daily top-of-conservation target follows the seasonal structure of the
Lake Oroville flood-control rule curve:

- From September 15 to October 15, storage ramps down from the summer
  maximum storage to the wetness dependent flood season target.
- From October 15 through March 31, the target remains at the
  wetness dependent flood season storage level.
- After March 31, the target refills toward the summer maximum at the
  prescribed refill rate, capped at $S_{\max}$.

Following Knowles and Cronkite-Ratcliff (2018), the daily target storage
is calculated as a function of date $t$ and wetness index $x_t$:

$$
S(x_t, t) =
\begin{cases}
S_{\max} + \dfrac{t - \text{Sep 15}}{\text{Oct 15} - \text{Sep 15}}
\left( S_{\min}(x_t) - S_{\max} \right)
& \text{Sep 15} \le t < \text{Oct 15} \\[8pt]
S_{\min}(x_t)
& \text{Oct 15} \le t < \text{Mar 31} \\[8pt]
\min\left( S_{\max},\ S_{\min}(x_t) + b \, (t - \text{Mar 31}) \right)
& \text{Mar 31} \le t < \text{Sep 15}
\end{cases}
$$

where $b$ is the refill rate of 10 TAF per day. For synthetic sequences, the same calculation is applied to WGEN-derived daily Oroville basin precipitation, and the resulting daily storage targets are aggregated to monthly end of month values compatible with CalSim 3 monthly input.

#### Validation

On the Historical_Unsplit precipitation the wetness index reproduces the
baseline with $R^2 = 0.98$ and NSE = 0.98, and the mean differs by less
than 0.05% (PBIAS = -0.0%). Both series draw down from the
sedimentation-corrected maximum of 3,425.2 TAF to November-February levels
between 2,687 and 3,057 TAF, and refill in the spring.

The two series differ by more than 0.5 TAF in 480 of the 1,164 months,
all between September and April, by a median of 17.1 TAF. In those months
the wetness of the Historical_Unsplit basin precipitation sets a different
flood reservation than the baseline carries.

![Oroville Level 5 Validation](figures/storage-curves_orovl-level5.png)

*Oroville Level 5 storage target (S_OROVLLEVEL5), WY 1922-2018: the
Historical_Unsplit reconstruction against the CalSim 3 baseline, as
monthly time series and non-exceedance CDF ($R^2 = 0.98$).*

---

### 3. WYT target assignment

For Shasta Level 2, Trinity Level 2, Trinity Level 3, and Folsom Level 2, the synthetic time series were generated by applying the fixed WYT dependent storage level targets from the DCR 2023 CalSim 3 benchmark to the synthetic Sacramento Valley WYT classifications. In DCR 2023, these four series are represented as fixed target storage schedules: each Sacramento Valley water year type (W/AN/BN/D/C) is assigned a constant target value.

Each series is mapped to the Sacramento Valley WYT classification on a calendar year basis, following the CalSim 3 convention for these series: January-September values use the current water year's classification, while October-December values retain the prior water year's. This avoids applying a water year's final Sacramento Valley classification at the October 1 boundary, before it would be known in real time operations.

The four WYT based series and their fixed target storage values (TAF) are:

| Series | W | AN | BN | D | C | WYT index |
|--------|--:|---:|---:|--:|--:|-------|
| S_SHSTALEVEL2 | 2,000 | 2,000 | 2,000 | 1,700 | 650 | Sacramento Valley |
| S_TRNTYLEVEL2 | 1,100 | 1,100 | 1,100 | 700 | 500 | Sacramento Valley |
| S_TRNTYLEVEL3 | 1,600 | 1,600 | 1,500 | 1,300 | 1,000 | Sacramento Valley |
| S_FOLSMLEVEL2 | 350 | 350 | 350 | 300 | 300 | Sacramento Valley |

Because the synthetic series begins in October, the initial October-December period may require the prior water year's WYT classification before that classification is available in the synthetic WYT sequence. For this initial three-month window only, the storage-level values are borrowed directly from the corresponding October-December entries in the DCR 2023 CalSim 3 SV file (`CalSim3/__calsim_sv_default__.dss`). All subsequent months are populated from the synthetic WYT classifications.

#### Validation

Two comparisons separate the target assignment logic from the year types it is given.

The first drives the target assignment with CalSim 3's own Sacramento Valley year types, so the remaining differences come from the fixed target mapping alone (`storage_curves_actual_vs_reconstructed.csv`). Over WY 1922-2018, Trinity Level 2 and Trinity Level 3 match the DCR 2023 CalSim 3 inputs exactly ($R^2 = 1.00$). Folsom Level 2 reaches $R^2 = 0.99$; the baseline leaves its fixed target in 7 months of WY 1951, 1982, 1984 and 1997. Shasta Level 2 reaches $R^2 = 0.75$, and all of its departures fall in WY 1995-1996 and WY 2010-2016, visible in the Shasta Level 2 figure below. These departures appear to reflect operational adjustments outside the WYT target mapping: during WY 2010-2016, Shasta operations were influenced by drought conditions and Sacramento River temperature management requirements, including cold water pool and carryover storage considerations (USBR and DWR, 2014; SRTTG, 2016). The synthetic workflow does not recreate those operational judgments.

The second drives the target assignment with the Historical_Unsplit year types, computed from its rim inflows as described in [Water Year Types](mod-hydrology-water-year-types.md). Of the 97 water years, 20 classify differently from CalSim 3's Sacramento Valley year types, 13 of them into a class with another Shasta Level 2 target and 8 into a class with another Folsom Level 2 target. In those years the Historical_Unsplit series steps to a different level than the baseline, which brings the scores to $R^2 = 0.70$ for Folsom Level 2, 0.58 for Shasta Level 2, 0.79 for Trinity Level 2 and 0.85 for Trinity Level 3. The figures below show this second comparison.

::::{tab-set}
:::{tab-item} Folsom Level 2
![Folsom Level 2 Validation](figures/storage-curves_folsm-level2.png)

*Folsom Level 2 (minimum pool) on the Historical_Unsplit year types, WY 1922-2018 ($R^2 = 0.70$, NSE = 0.65, PBIAS = -0.9%). Both series alternate between the 300 and 350 TAF targets; departures mainly reflect years whose Historical_Unsplit year type differs from CalSim 3's.*
:::
:::{tab-item} Shasta Level 2
![Shasta Level 2 Validation](figures/storage-curves_shsta-level2.png)

*Shasta Level 2 on the Historical_Unsplit year types, WY 1922-2018 ($R^2 = 0.58$, NSE = 0.46, PBIAS = -3.2%). Departures reflect year type differences and the operational exceptions in the baseline of WY 1995-1996 and WY 2010-2016.*
:::
::::

---

### 4. Fixed monthly schedule

Three series follow a fixed 12-month storage schedule: Folsom Level 4, Folsom Level 5, and Don Pedro Level 4. Folsom Levels 4 and 5 repeat the same 12-month sequence throughout the historical record, so their CalSim 3 input time series are used directly.

Don Pedro Level 4 generally follows a repeated annual schedule, but departs from that pattern in a few short periods. It is therefore regenerated for the stochastic sequences using the standard 12-month schedule.

The monthly schedule series and their fixed monthly storage values (TAF) are:

| Series | Oct | Nov | Dec | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep |
|--------|----:|----:|----:|----:|----:|----:|----:|----:|----:|----:|----:|----:|
| S_PEDROLEVEL4 | 1,660 | 1,690 | 1,690 | 1,690 | 1,690 | 1,690 | 1,713 | 2,002 | 2,030 | 1,910 | 1,790 | 1,700 |
| S_FOLSMLEVEL4 | 592 | 567 | 567 | 567 | 567 | 756 | 900 | 967 | 592 | 592 | 592 | 592 |
| S_FOLSMLEVEL5 | 712 | 567 | 567 | 567 | 567 | 756 | 900 | 967 | 967 | 942 | 792 | 752 |

#### Validation

Don Pedro Level 4 reaches $R^2 = 0.88$ (NSE = 0.87, PBIAS = 0.2%) against the DCR 2023 CalSim 3 input over WY 1922-2018. The schedule does not depend on the climate, so every set carries the same series. The baseline departs from the schedule by more than 0.5 TAF in 91 of the 1,164 months. In 39 of them, all in May, it stays below the schedule's 2,002 TAF, and in March-May 1983 it falls as low as 1,264 TAF; in July and August of 1999-2003 it holds 2,030 TAF, above the schedule's 1,910 and 1,790 TAF. These departures are why the series is regenerated from the standard schedule rather than taken from the DCR 2023 CalSim 3 input.

::::{tab-set}
:::{tab-item} Don Pedro Level 4
![Don Pedro Level 4 Validation](figures/storage-curves_pedro-level4.png)

*Don Pedro Level 4 (S_PEDROLEVEL4), WY 1922-2018: the fixed 12-month schedule (1,660-2,030 TAF) against the CalSim 3 baseline ($R^2 = 0.88$).*
:::
::::

---

### References
California Department of Water Resources (DWR). 2024. "Climate Readiness:
Using Advanced Lasers and Sonar to Determine if Lake Oroville Has Lost
Capacity." Published June 26, 2024. California Department of Water Resources. <https://water.ca.gov/News/Blog/2024/Jun-24/Climate-Readiness---Using-Advanced-Lasers-and-Sonar-to-Determine-if-Lake-Oroville-Has-Lost-Capacity>

Knowles, N., and Cronkite-Ratcliff, C., 2018. *Modeling Managed Flows in
the Sacramento/San Joaquin Watershed, California, Under Scenarios of
Future Change for CASCaDE2*. U.S. Geological Survey Open-File Report
2018-1101. <https://doi.org/10.3133/ofr20181101>

Sacramento River Temperature Task Group (SRTTG). 2016. *Sacramento River
Temperature Task Group Annual Report of Activities: October 1, 2015
through September 30, 2016*. <https://cawaterlibrary.net/wp-content/uploads/2020/07/Final_SRTTG_2016_Annual_Report.pdf>

U.S. Army Corps of Engineers (USACE). 1970. *Oroville Dam and Reservoir,
Feather River, California: Report on Reservoir Regulation for Flood Control,
Appendix IV to Master Manual of Reservoir Regulation, Sacramento River Basin,
California*. Sacramento District, Corps of Engineers, Sacramento, California.

U.S. Bureau of Reclamation and California Department of Water Resources
(USBR and DWR). 2014. *CVP and SWP Drought Contingency Plan:
October 15, 2014 through January 15, 2015*. <https://www.waterboards.ca.gov/drought/docs/tucp/dcp_2014_2015.pdf>

