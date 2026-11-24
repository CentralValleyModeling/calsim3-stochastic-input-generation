# Results / Historical validation

This page compares the v1.1 single-series sets with the CalSim 3 baseline (DCR 2023), first the
Historical_Unsplit inputs and the CalSim 3 run on them, then Product A. Historical_Unsplit's
climate is the historical record, like the baseline's, so we validate on it. Product A is the same record with its
temperature detrended; we compare it with Historical_Unsplit and show its differences from the
baseline for reference only ({doc}`methods`). Both sets cover WY1922-2018. Figures and tables
label Historical_Unsplit as Product A (non-det).

The input statistics come from `postprocessing/sv_compile/single_series_compilation.py`, whose
`--stats-period` option gives the two sub-periods, and the run tables and figures from
`postprocessing/calsim_runs/_single_postproc.py`. WY1972-2018 is the primary comparison of the
runs. The {doc}`Historical_Unsplit diagnosis </source/calsim-run/historical_unsplit_diagnosis>`
traces the run's differences from the baseline to their inputs.

## Summary

Over the 1,240 time-varying SVs that the pipeline generates, the Historical_Unsplit inputs reach a
median monthly R2 of 0.966 against the baseline over WY1922-2018, and 85% of them reach 0.8. The
two sub-periods score about the same (0.971 over WY1922-1971, 0.969 over WY1972-2018). The volumes
differ more before 1972: the unimpaired flow of the Sacramento River above Bend Bridge is 14.7%
below the baseline over WY1922-1971 and 1.6% below over WY1972-2018. In every period CalSimHydro
applied water runs about 5% above the baseline and deep percolation 12-13% above.

Over WY1972-2018 the Historical_Unsplit run's Delta inflow is 1.9% below the baseline's and its
SWP deliveries 4.9% below, while CVP deliveries rise 0.6%. Vernalis flow is 15.1% low, and
San Luis CVP storage at the end of September 81 TAF (35.5%) low. Over WY1922-1971 Delta inflow is
7.2% below the baseline.

Product A's inputs raise the rim inflows by up to 2.6% before 1972 and by less than 1% after it.
Its run departs from the Historical_Unsplit run by less than 2% in every delivery and export
metric in every period, and its Delta outflow is 4.7% higher over WY1922-1971.

## Historical_Unsplit inputs against the baseline

### Scored SVs

The compiler compares the 1,553 SVs that the delivery replaces with their baseline records, month
by month. The scored set leaves out the 219 SVs that the inventory flags Constant/Rept and 94
others whose series is constant or zero, which have no R2. That leaves 1,240 SVs. R2 and NSE are
computed on the monthly values of each period.

| Water years | SVs scored | Median R2 | Mean R2 | Median NSE | R2 >= 0.9 | R2 >= 0.8 | SVs with R2 < 0.5 |
|---|---|---|---|---|---|---|---|
| WY1922-2018 | 1,240 | 0.966 | 0.908 | 0.940 | 69% | 85% | 37 |
| WY1922-1971 | 1,240 | 0.971 | 0.905 | 0.936 | 69% | 85% | 41 |
| WY1972-2018 | 1,240 | 0.969 | 0.909 | 0.946 | 72% | 87% | 37 |

### By input category

Medians over the scored SVs of each category. Closure terms and salinity have no scored SVs.

| Input category | SVs scored | Median R2, WY1922-2018 | Median NSE, WY1922-2018 | Median R2, WY1922-1971 | Median R2, WY1972-2018 |
|---|---|---|---|---|---|
| CalSimHydro | 655 | 0.995 | 0.991 | 0.996 | 0.994 |
| CalSimHydroEE | 16 | 0.760 | 0.433 | 0.682 | 0.794 |
| Climate | 56 | 0.977 | 0.975 | 0.981 | 0.977 |
| Delta Channel Depletion | 28 | 0.992 | 0.992 | 0.992 | 0.992 |
| Instream Flows | 3 | 0.925 | 0.924 | 0.905 | 0.908 |
| Other | 7 | 0.741 | 0.734 | 0.635 | 0.853 |
| Reservoir Evaporation | 95 | 1.000 | 1.000 | 1.000 | 1.000 |
| Reservoir Storage Curves | 7 | 0.824 | 0.808 | 0.762 | 0.910 |
| Rim Inflow | 228 | 0.848 | 0.828 | 0.845 | 0.864 |
| Small Watersheds | 118 | 0.770 | 0.453 | 0.809 | 0.761 |
| Tulare Groundwater Terms | 14 | 0.668 | 0.668 | 0.647 | 0.696 |
| Upper Watershed Modules | 13 | 0.839 | 0.836 | 0.833 | 0.843 |

Rim Inflow scores 228 SVs against the 227 that the inventory counts as generated
({doc}`input-generation/overview`): the delivery also carries FOLSOM_INFLOW, which the DCR does not
use, and the zero series I_RUB002, flagged Missing, which has no R2.

The median R2 exceeds 0.99 in CalSimHydro, Delta channel depletion and reservoir evaporation. The
rim inflows, which SAC-SMA simulates without bias correction, reach 0.848. The Tulare groundwater
terms score lowest (0.668), and the small watersheds' median NSE falls to 0.139 over WY1922-1971.

::::{tab-set}
:::{tab-item} R2, WY1922-2018
![Monthly R2 by input category, WY1922-2018](figures/results-historical-validation/inputs/r2_monthly_by_category.png)
:::
:::{tab-item} NSE, WY1922-2018
![Monthly NSE by input category, WY1922-2018](figures/results-historical-validation/inputs/nnse_monthly_by_category.png)
:::
:::{tab-item} R2, WY1922-1971
![Monthly R2 by input category, WY1922-1971](figures/results-historical-validation/inputs/r2_monthly_by_category_WY1922_1971.png)
:::
:::{tab-item} NSE, WY1922-1971
![Monthly NSE by input category, WY1922-1971](figures/results-historical-validation/inputs/nnse_monthly_by_category_WY1922_1971.png)
:::
:::{tab-item} R2, WY1972-2018
![Monthly R2 by input category, WY1972-2018](figures/results-historical-validation/inputs/r2_monthly_by_category_WY1972_2018.png)
:::
:::{tab-item} NSE, WY1972-2018
![Monthly NSE by input category, WY1972-2018](figures/results-historical-validation/inputs/nnse_monthly_by_category_WY1972_2018.png)
:::
:::{tab-item} Change by month
![Median monthly percent change by input category, WY1922-2018](figures/results-historical-validation/inputs/pctchange_monthly_by_category.png)
:::
::::

*Monthly R2 and NSE of the scored SVs by input category, Historical_Unsplit against the baseline.
NSE is drawn as 1 / (2 - NSE) on a 0-1 axis, with NSE marked on the right axis. The last tab
shows, per category and month, the median over SVs of the percent change of the monthly value.*

### Water budget terms

Mean water-year totals in TAF, summed over the SVs of each row that are not Constant/Rept. The
last three columns give Historical_Unsplit minus the baseline.

| SVs | Count | Baseline, WY1922-2018 | WY1922-2018 | WY1922-1971 | WY1972-2018 |
|---|---|---|---|---|---|
| CalSimHydro applied water | 259 | 15,465 | +801 (+5.2%) | +814 (+5.2%) | +786 (+5.2%) |
| CalSimHydro deep percolation | 42 | 4,118 | +526 (+12.8%) | +488 (+12.4%) | +567 (+13.2%) |
| CalSimHydro surface runoff | 42 | 2,440 | -233 (-9.5%) | -317 (-13.8%) | -142 (-5.5%) |
| CalSimHydro tailwater | 153 | 3,005 | +69 (+2.3%) | +69 (+2.3%) | +70 (+2.3%) |
| CalSimHydro return flow | 4 | 351 | -3 (-0.9%) | -3 (-0.9%) | -3 (-0.8%) |
| CalSimHydroEE deep percolation | 17 | 20 | +16 (+79.0%) | +15 (+92.6%) | +17 (+69.7%) |
| Delta channel depletion | 28 | 3,456 | -18 (-0.5%) | -34 (-1.0%) | 0 (0.0%) |
| Small watershed inflow | 210 | 308 | -13 (-4.1%) | -15 (-5.4%) | -10 (-3.0%) |
| Tulare deep percolation | 7 | 5,646 | -43 (-0.8%) | +32 (+0.6%) | -123 (-2.2%) |
| Tulare pumping | 7 | 7,373 | +49 (+0.7%) | -64 (-0.9%) | +170 (+2.3%) |

The applied water and deep percolation differences hold in both sub-periods. Surface runoff falls
by 13.8% before 1972 and by 5.5% after it. Of the 786 TAF/yr of extra applied water over
WY1972-2018, 545 TAF/yr lies in WBAs 60N-64 on the San Joaquin valley floor
({doc}`Historical_Unsplit diagnosis </source/calsim-run/historical_unsplit_diagnosis>`).

### Rim inflow anchors

The UNIMP anchors sum the rim-inflow arcs of each basin. `UNIMP_SHAS` equals the Shasta inflow
`I_SHSTA` in Historical_Unsplit and lies within 2 TAF/yr of it in the baseline (5,608 against
5,610 TAF/yr). Monthly R2 over WY1922-2018, the baseline's mean water-year flow in TAF, and
Historical_Unsplit minus the baseline by period:

| Anchor | R2, WY1922-2018 | Baseline, WY1922-2018 | WY1922-2018 | WY1922-1971 | WY1972-2018 |
|---|---|---|---|---|---|
| Sacramento River above Bend Bridge (`UNIMP_SRBB`) | 0.94 | 8,179 | -8.1% | -14.7% | -1.6% |
| Shasta (`UNIMP_SHAS`) | 0.93 | 5,608 | -6.1% | -11.5% | -0.5% |
| Trinity (`UNIMP_TRIN`) | 0.79 | 1,240 | +22.7% | +40.6% | +5.2% |
| Whiskeytown (`UNIMP_WH`) | 0.85 | 284 | +10.2% | +8.7% | +11.4% |
| Feather River at Oroville (`UNIMP_OROV`) | 0.94 | 4,338 | -3.6% | -8.9% | +1.8% |
| Yuba River (`UNIMP_YUBA`) | 0.95 | 2,278 | -1.4% | -6.5% | +3.9% |
| American River at Folsom (`UNIMP_FOLS`) | 0.96 | 2,625 | +0.2% | +0.3% | +0.1% |
| San Joaquin River at Millerton (`UNIMP_SJ`) | 0.94 | 1,723 | -6.6% | -3.1% | -10.1% |
| Merced River (`UNIMP_ME`) | 0.95 | 957 | +5.5% | +11.8% | -0.6% |
| Tuolumne River (`UNIMP_TU`) | 0.94 | 1,854 | -2.8% | +0.6% | -6.1% |
| Stanislaus River (`UNIMP_ST`) | 0.93 | 1,122 | +2.9% | +5.0% | +0.8% |

After 1971 the Sacramento basin anchors stay within 4% of the baseline except Trinity and
Whiskeytown, and the San Joaquin and Tuolumne fall 10.1% and 6.1% short. Before 1972 Bend Bridge
and Shasta run 11-15% low and Trinity 41% high.

### Climate and reservoir evaporation

Means over the SVs of each row; temperature as a difference in degrees F, the others in percent.

| Term | SVs | Baseline mean, WY1922-2018 | WY1922-2018 | WY1922-1971 | WY1972-2018 |
|---|---|---|---|---|---|
| Precipitation | 36 | 40.63 in/yr | -0.5% | -1.8% | +0.8% |
| Temperature | 10 | 50.49 F | -1.09 F | -1.10 F | -1.07 F |
| Vapor pressure deficit | 10 | 9.54 kPa | 0.0% | -1.8% | +1.9% |
| Reservoir evaporation | 95 | 51.25 in/yr | +0.5% | +0.6% | +0.5% |

Two basins drive the temperature mean. Eight of the ten basin temperatures lie within 0.7 F of the
baseline's (mean -0.18 F), while Trinity runs 3.6 F and Whiskeytown 5.9 F below; those two make up
0.95 F of the -1.09 F. Each sub-period shows the same pattern. The precipitation mean of -0.5% hides
a similar spread: Trinity's basin precipitation runs 83% above the baseline and Shasta's and
Whiskeytown's 9-10% below, while the other seven basins stay within 3.2% and the 26 station SVs
range from -48% to +27%. The {doc}`climate page </source/input-generation/mod-forcing-climate>`
gives the basins in detail.

## Historical_Unsplit CalSim 3 run against the baseline

CalSim 3 ran on the compiled Historical_Unsplit SVs from October 1921. Mean water-year values in
TAF, storage at the end of September:

| Metric | Baseline, WY1972-2018 | Historical_Unsplit minus baseline, WY1972-2018 | WY1922-2018 | WY1922-1971 |
|---|---|---|---|---|
| Delta inflow | 23,067 | -428 (-1.9%) | -4.4% | -7.2% |
| Sacramento River at Freeport | 16,014 | +208 (+1.3%) | -2.5% | -6.4% |
| Cache Slough | 3,169 | -100 (-3.1%) | -10.0% | -20.8% |
| San Joaquin River at Vernalis | 2,983 | -452 (-15.1%) | -9.0% | -1.5% |
| Delta outflow (NDOI) | 16,960 | -387 (-2.3%) | -5.4% | -9.1% |
| Banks exports | 2,565 | -123 (-4.8%) | -5.3% | -5.7% |
| Jones exports | 2,463 | +13 (+0.5%) | -3.1% | -6.5% |
| CVP deliveries | 4,640 | +26 (+0.6%) | -1.8% | -4.0% |
| CVP deliveries north of Delta | 2,035 | +39 (+1.9%) | -0.1% | -1.9% |
| CVP deliveries south of Delta | 2,605 | -12 (-0.5%) | -3.1% | -5.7% |
| SWP deliveries | 2,477 | -120 (-4.9%) | -5.4% | -6.0% |
| Shasta storage | 2,931 | -131 (-4.5%) | -7.2% | -9.9% |
| Oroville storage | 1,930 | -52 (-2.7%) | -5.3% | -7.8% |
| San Luis storage | 675 | -108 (-16.0%) | -10.3% | -4.4% |
| San Luis CVP storage | 228 | -81 (-35.5%) | -25.8% | -15.4% |
| San Luis SWP storage | 447 | -27 (-6.0%) | -2.5% | +1.2% |

Over WY1972-2018 Delta inflow and outflow run about 2% below the baseline, and Banks exports and
SWP deliveries about 5% below. CVP deliveries rise 0.6%, 1.9% north of the Delta, and the largest
differences are at
Vernalis (-15.1%) and in San Luis CVP storage (-35.5%). Before 1972 the shortfall grows to 7.2% of
Delta inflow and 9.9% of Shasta storage. Four CalSim 3 swap runs split these differences between
the CalSimHydro records and the other inputs: the CalSimHydro records cause 72 of the 81 TAF
drop in San Luis CVP storage over WY1972-2018, and the other inputs, led by the rim inflows, 74% of
the Delta inflow loss over WY1922-1971
({doc}`Historical_Unsplit diagnosis </source/calsim-run/historical_unsplit_diagnosis>`).

### Drought, WY1987-1992

| Metric | Baseline | Historical_Unsplit | Difference |
|---|---|---|---|
| Delta inflow | 10,559 | 10,994 | +435 (+4.1%) |
| Sacramento River at Freeport | 8,943 | 9,484 | +540 (+6.0%) |
| Cache Slough | 213 | 232 | +19 (+8.9%) |
| San Joaquin River at Vernalis | 1,057 | 1,001 | -57 (-5.4%) |
| Delta outflow (NDOI) | 6,350 | 6,623 | +273 (+4.3%) |
| Banks exports | 1,246 | 1,309 | +63 (+5.0%) |
| Jones exports | 1,826 | 1,811 | -15 (-0.8%) |
| CVP deliveries | 3,686 | 3,660 | -26 (-0.7%) |
| CVP deliveries north of Delta | 1,876 | 1,891 | +15 (+0.8%) |
| CVP deliveries south of Delta | 1,810 | 1,769 | -41 (-2.3%) |
| SWP deliveries | 1,101 | 1,177 | +76 (+6.9%) |
| Shasta storage | 2,517 | 2,105 | -412 (-16.4%) |
| Oroville storage | 1,266 | 1,228 | -38 (-3.0%) |
| San Luis storage | 446 | 380 | -66 (-14.8%) |
| San Luis CVP storage | 144 | 140 | -4 (-2.5%) |
| San Luis SWP storage | 302 | 240 | -62 (-20.6%) |

In the drought the run carries 4-6% more water into and out of the Delta than the baseline and
ends September with 412 TAF less in Shasta on average.

### Figures, WY1922-2018

Each figure shows the monthly series of the baseline and the run with the run's R2, NSE and PBIAS,
the non-exceedance CDF, and under the series the run's PBIAS of water-year values over the 10
water years ending in each year.

::::{tab-set}
:::{tab-item} Delta inflow
![Delta inflow](figures/results-historical-validation/historical-unsplit/full/DELTAINFLOWFORNDOI.png)
:::
:::{tab-item} Freeport
![Sacramento River at Freeport](figures/results-historical-validation/historical-unsplit/full/C_SAC048.png)
:::
:::{tab-item} Cache Slough
![Cache Slough](figures/results-historical-validation/historical-unsplit/full/C_CSL004A.png)
:::
:::{tab-item} Vernalis
![San Joaquin River at Vernalis](figures/results-historical-validation/historical-unsplit/full/C_SJR070.png)
:::
:::{tab-item} Delta outflow
![Delta outflow](figures/results-historical-validation/historical-unsplit/full/NDOI.png)
:::
:::{tab-item} Banks
![Banks exports](figures/results-historical-validation/historical-unsplit/full/C_CAA003.png)
:::
:::{tab-item} Jones
![Jones exports](figures/results-historical-validation/historical-unsplit/full/C_DMC000.png)
:::
:::{tab-item} CVP
![CVP deliveries](figures/results-historical-validation/historical-unsplit/full/DEL_CVP_TOTAL.png)
:::
:::{tab-item} CVP north
![CVP deliveries north of Delta](figures/results-historical-validation/historical-unsplit/full/DEL_CVP_TOTAL_N.png)
:::
:::{tab-item} CVP south
![CVP deliveries south of Delta](figures/results-historical-validation/historical-unsplit/full/DEL_CVP_TOTAL_S.png)
:::
:::{tab-item} SWP
![SWP deliveries](figures/results-historical-validation/historical-unsplit/full/DEL_SWP_TOTAL.png)
:::
:::{tab-item} Shasta
![Shasta storage](figures/results-historical-validation/historical-unsplit/full/S_SHSTA.png)
:::
:::{tab-item} Oroville
![Oroville storage](figures/results-historical-validation/historical-unsplit/full/S_OROVL.png)
:::
:::{tab-item} San Luis
![San Luis storage](figures/results-historical-validation/historical-unsplit/full/S_SLUIS_TOTAL.png)
:::
:::{tab-item} San Luis CVP
![San Luis CVP storage](figures/results-historical-validation/historical-unsplit/full/S_SLUIS_CVP.png)
:::
:::{tab-item} San Luis SWP
![San Luis SWP storage](figures/results-historical-validation/historical-unsplit/full/S_SLUIS_SWP.png)
:::
::::

### Figures, WY1987-1992

::::{tab-set}
:::{tab-item} Delta inflow
![Delta inflow](figures/results-historical-validation/historical-unsplit/drought/DELTAINFLOWFORNDOI.png)
:::
:::{tab-item} Freeport
![Sacramento River at Freeport](figures/results-historical-validation/historical-unsplit/drought/C_SAC048.png)
:::
:::{tab-item} Cache Slough
![Cache Slough](figures/results-historical-validation/historical-unsplit/drought/C_CSL004A.png)
:::
:::{tab-item} Vernalis
![San Joaquin River at Vernalis](figures/results-historical-validation/historical-unsplit/drought/C_SJR070.png)
:::
:::{tab-item} Delta outflow
![Delta outflow](figures/results-historical-validation/historical-unsplit/drought/NDOI.png)
:::
:::{tab-item} Banks
![Banks exports](figures/results-historical-validation/historical-unsplit/drought/C_CAA003.png)
:::
:::{tab-item} Jones
![Jones exports](figures/results-historical-validation/historical-unsplit/drought/C_DMC000.png)
:::
:::{tab-item} CVP
![CVP deliveries](figures/results-historical-validation/historical-unsplit/drought/DEL_CVP_TOTAL.png)
:::
:::{tab-item} CVP north
![CVP deliveries north of Delta](figures/results-historical-validation/historical-unsplit/drought/DEL_CVP_TOTAL_N.png)
:::
:::{tab-item} CVP south
![CVP deliveries south of Delta](figures/results-historical-validation/historical-unsplit/drought/DEL_CVP_TOTAL_S.png)
:::
:::{tab-item} SWP
![SWP deliveries](figures/results-historical-validation/historical-unsplit/drought/DEL_SWP_TOTAL.png)
:::
:::{tab-item} Shasta
![Shasta storage](figures/results-historical-validation/historical-unsplit/drought/S_SHSTA.png)
:::
:::{tab-item} Oroville
![Oroville storage](figures/results-historical-validation/historical-unsplit/drought/S_OROVL.png)
:::
:::{tab-item} San Luis
![San Luis storage](figures/results-historical-validation/historical-unsplit/drought/S_SLUIS_TOTAL.png)
:::
:::{tab-item} San Luis CVP
![San Luis CVP storage](figures/results-historical-validation/historical-unsplit/drought/S_SLUIS_CVP.png)
:::
:::{tab-item} San Luis SWP
![San Luis SWP storage](figures/results-historical-validation/historical-unsplit/drought/S_SLUIS_SWP.png)
:::
::::

## Product A against Historical_Unsplit

Product A's climate is the Historical_Unsplit record with its temperature trend removed, so its
early years are warmer and its precipitation is the same. Its difference from Historical_Unsplit
isolates the response to the detrending; its difference from the baseline adds that response to
the reconstruction error measured above.

### Inputs

The same rows as the Historical_Unsplit tables, Product A minus Historical_Unsplit:

| SVs | WY1922-2018 | WY1922-1971 | WY1972-2018 |
|---|---|---|---|
| CalSimHydro applied water | -237 (-1.5%) | -374 (-2.3%) | -91 (-0.6%) |
| CalSimHydro deep percolation | -41 (-0.9%) | -64 (-1.5%) | -17 (-0.3%) |
| CalSimHydro surface runoff | -1 (0.0%) | -2 (-0.1%) | 0 (0.0%) |
| CalSimHydro tailwater | -18 (-0.6%) | -29 (-0.9%) | -7 (-0.2%) |
| Delta channel depletion | -22 (-0.6%) | -25 (-0.7%) | -18 (-0.5%) |
| Tulare deep percolation | -20 (-0.4%) | -24 (-0.4%) | -15 (-0.3%) |
| Tulare pumping | +28 (+0.4%) | +36 (+0.5%) | +20 (+0.3%) |
| Temperature (10 SVs) | +1.06 F | +1.61 F | +0.48 F |
| Vapor pressure deficit (10 SVs) | +7.5% | +11.7% | +3.2% |
| Reservoir evaporation (95 SVs) | -0.9% | -1.6% | -0.3% |

| Anchor | WY1922-2018 | WY1922-1971 | WY1972-2018 |
|---|---|---|---|
| Sacramento River above Bend Bridge (`UNIMP_SRBB`) | +0.7% | +1.2% | +0.3% |
| Shasta (`UNIMP_SHAS`) | +0.8% | +1.3% | +0.3% |
| Trinity (`UNIMP_TRIN`) | +0.4% | +0.8% | 0.0% |
| Whiskeytown (`UNIMP_WH`) | +0.3% | +0.8% | 0.0% |
| Feather River at Oroville (`UNIMP_OROV`) | +1.7% | +2.6% | +0.9% |
| Yuba River (`UNIMP_YUBA`) | +0.9% | +1.4% | +0.4% |
| American River at Folsom (`UNIMP_FOLS`) | +1.1% | +1.7% | +0.5% |
| San Joaquin River at Millerton (`UNIMP_SJ`) | -0.1% | 0.0% | -0.1% |
| Merced River (`UNIMP_ME`) | +0.3% | +0.7% | -0.2% |
| Tuolumne River (`UNIMP_TU`) | +0.3% | +0.6% | 0.0% |
| Stanislaus River (`UNIMP_ST`) | +0.6% | +1.1% | +0.1% |

Precipitation and the small watershed inflows do not change.

The detrending warms the nights more than the days. Over WY1922-1971 the 41 valley cells' minimum
temperature rises 1.17 C and their maximum 0.15 C, so the daily range narrows 6.8%, and the
Hargreaves-Samani term (Tmean + 17.8) x sqrt(Tmax - Tmin) falls 1.6% although the mean is 0.66 C
warmer. With the same precipitation in both sets, reference ET drops 2.26% over WY1922-1971 (1.43%
over WY1922-2018, 0.53% over WY1972-2018), crop ET 2.39% and applied water 2.3%. Reservoir
evaporation, also computed by Hargreaves-Samani, falls 1.6% over WY1922-1971, likely by the same
mechanism.

### CalSim 3 run

Mean water-year values: Product A minus the baseline over WY1972-2018, then Product A minus
Historical_Unsplit in TAF by period.

| Metric | Product A minus baseline, WY1972-2018 | Product A minus Historical_Unsplit, WY1972-2018 | WY1922-2018 | WY1922-1971 | WY1987-1992 |
|---|---|---|---|---|---|
| Delta inflow | -1.0% | +198 (+0.9%) | +404 (+2.0%) | +599 (+3.2%) | +53 (+0.5%) |
| Sacramento River at Freeport | +1.2% | -19 (-0.1%) | +78 (+0.5%) | +170 (+1.2%) | +33 (+0.3%) |
| Cache Slough | +2.1% | +165 (+5.4%) | +230 (+10.2%) | +291 (+19.5%) | +7 (+3.0%) |
| San Joaquin River at Vernalis | -13.7% | +45 (+1.8%) | +84 (+3.5%) | +121 (+5.4%) | +8 (+0.8%) |
| Delta outflow (NDOI) | -1.0% | +223 (+1.3%) | +418 (+2.9%) | +601 (+4.7%) | +70 (+1.1%) |
| Banks exports | -5.3% | -12 (-0.5%) | -2 (-0.1%) | +8 (+0.4%) | +6 (+0.5%) |
| Jones exports | -0.1% | -15 (-0.6%) | -12 (-0.5%) | -9 (-0.4%) | -23 (-1.3%) |
| CVP deliveries | 0.0% | -28 (-0.6%) | -31 (-0.7%) | -34 (-0.8%) | -36 (-1.0%) |
| CVP deliveries north of Delta | +1.4% | -11 (-0.5%) | -22 (-1.1%) | -33 (-1.6%) | -11 (-0.6%) |
| CVP deliveries south of Delta | -1.1% | -16 (-0.6%) | -9 (-0.3%) | -1 (-0.1%) | -25 (-1.4%) |
| SWP deliveries | -5.3% | -12 (-0.5%) | -4 (-0.2%) | +2 (+0.1%) | -5 (-0.4%) |
| Shasta storage | -5.1% | -18 (-0.6%) | -37 (-1.4%) | -55 (-2.1%) | -24 (-1.1%) |
| Oroville storage | -3.8% | -21 (-1.1%) | -37 (-2.1%) | -53 (-3.1%) | +31 (+2.5%) |
| San Luis storage | -18.7% | -18 (-3.2%) | -27 (-4.6%) | -35 (-6.0%) | +24 (+6.3%) |
| San Luis CVP storage | -38.6% | -7 (-4.8%) | -7 (-4.4%) | -7 (-4.1%) | +1 (+0.4%) |
| San Luis SWP storage | -8.5% | -11 (-2.6%) | -20 (-4.7%) | -28 (-6.8%) | +23 (+9.7%) |

Over WY1922-1971, where the detrending warms the record most, Product A's run carries 599 TAF/yr
more Delta inflow and 601 TAF/yr more Delta outflow than the Historical_Unsplit run, and ends
September with 55 TAF less in Shasta and 53 TAF less in Oroville. Exports and deliveries change by
less than 2% in every period. `postprocessing/calsim_runs/_single_postproc.py` writes Product A's
own tables and figures against the baseline beside these.

### Figures, WY1922-2018

Both runs on the same axes, with the R2, NSE and PBIAS of each against the baseline and their
trailing 10-year PBIAS of water-year values.

::::{tab-set}
:::{tab-item} Delta inflow
![Delta inflow](figures/results-historical-validation/product-a/full/DELTAINFLOWFORNDOI.png)
:::
:::{tab-item} Freeport
![Sacramento River at Freeport](figures/results-historical-validation/product-a/full/C_SAC048.png)
:::
:::{tab-item} Cache Slough
![Cache Slough](figures/results-historical-validation/product-a/full/C_CSL004A.png)
:::
:::{tab-item} Vernalis
![San Joaquin River at Vernalis](figures/results-historical-validation/product-a/full/C_SJR070.png)
:::
:::{tab-item} Delta outflow
![Delta outflow](figures/results-historical-validation/product-a/full/NDOI.png)
:::
:::{tab-item} Banks
![Banks exports](figures/results-historical-validation/product-a/full/C_CAA003.png)
:::
:::{tab-item} Jones
![Jones exports](figures/results-historical-validation/product-a/full/C_DMC000.png)
:::
:::{tab-item} CVP
![CVP deliveries](figures/results-historical-validation/product-a/full/DEL_CVP_TOTAL.png)
:::
:::{tab-item} CVP north
![CVP deliveries north of Delta](figures/results-historical-validation/product-a/full/DEL_CVP_TOTAL_N.png)
:::
:::{tab-item} CVP south
![CVP deliveries south of Delta](figures/results-historical-validation/product-a/full/DEL_CVP_TOTAL_S.png)
:::
:::{tab-item} SWP
![SWP deliveries](figures/results-historical-validation/product-a/full/DEL_SWP_TOTAL.png)
:::
:::{tab-item} Shasta
![Shasta storage](figures/results-historical-validation/product-a/full/S_SHSTA.png)
:::
:::{tab-item} Oroville
![Oroville storage](figures/results-historical-validation/product-a/full/S_OROVL.png)
:::
:::{tab-item} San Luis
![San Luis storage](figures/results-historical-validation/product-a/full/S_SLUIS_TOTAL.png)
:::
:::{tab-item} San Luis CVP
![San Luis CVP storage](figures/results-historical-validation/product-a/full/S_SLUIS_CVP.png)
:::
:::{tab-item} San Luis SWP
![San Luis SWP storage](figures/results-historical-validation/product-a/full/S_SLUIS_SWP.png)
:::
::::
