# Results / Product B

Product B is ten 100-water-year chunks (`_n01` to `_n10`) of stochastic climate and the CalSim 3
inputs built from them. Every chunk is labelled WY1922-2021, the period of the CalSim 3 baseline
(DCR 2023), but follows no historical chronology, so this page compares distributions: each
chunk's mean and extremes against the baseline's. WGEN resamples the climate of calendar years
1948-2018, whose complete water years are WY1949-2018, so the CalSim 3 runs are compared with
that part of the baseline as well as with all of it.

`postprocessing/sv_compile/product_b_compilation.py` compares the inputs with the baseline SVs,
and `postprocessing/calsim_runs/_productB_postproc.py` the runs with the baseline run, over
WY1922-2021 and, with `--benchmark-period 1949 2018`, over WY1949-2018.

## Summary

Averaged over the ten chunks, the rim inflows run 5.9% above the baseline's WY1922-2021 mean,
from 1.5% below in n09 to 15.3% above in n08. Most other input categories stay within 4%.

The mean of the ten chunk means of Delta inflow in the CalSim 3 runs is 8.6% above the baseline's
WY1922-2021 mean and 1.3% above its WY1949-2018 mean. Against WY1949-2018, CVP and SWP deliveries
and both exports fall within 2%. At the end of September Shasta storage runs 3.8% low and Oroville
storage 2.8% low, and every chunk holds San Luis CVP storage 32-46% below the baseline. The driest
chunk years fall below the baseline's driest year in deliveries and exports, and over WY1922-2021
a chunk's worst 10-year mean falls below the baseline's in 40 of 130 chunk-metric pairs. All ten
chunks run to September 2021 with Fixes 1, 2 and 11 in the CalSim 3 study.

## Inputs against the baseline

### By input category

For each SV, the mean of the ten chunks' annual totals against the baseline's WY1922-2021 annual
total, as (chunk mean - baseline) / abs(baseline), the compiler's convention; 7 of the 13 closure
terms have a negative baseline. The median column takes the median of that difference over the
category's SVs. The weighted column divides the summed difference by the summed abs(baseline), so
large terms dominate it.

| Input category | SVs | Median SV difference, (chunk mean - baseline) / abs(baseline) | Weighted difference, sum(chunk mean - baseline) / sum(abs(baseline)) |
|---|---|---|---|
| CalSimHydro | 655 | +0.0% | +3.9% |
| CalSimHydroEE | 16 | +83.9% | +88.9% |
| Climate | 56 | +3.0% | +2.8% |
| Closure Terms | 13 | +9.3% | +17.8% |
| Day-Volume Fraction | 31 | 0.0% | 0.0% |
| Delta Channel Depletion | 28 | -1.1% | -1.3% |
| Instream Flows | 3 | -5.2% | -1.0% |
| Other | 7 | +0.6% | +2.1% |
| Reservoir Evaporation | 95 | -1.4% | -0.7% |
| Reservoir Storage Curves | 7 | +3.0% | +1.9% |
| Rim Inflow | 228 | +5.4% | +5.9% |
| Small Watersheds | 118 | +0.1% | -0.5% |
| Tulare Groundwater Terms | 14 | +0.3% | +0.1% |
| Upper Watershed Modules | 13 | +2.3% | +0.1% |

CalSimHydroEE deep percolation averages about 20 TAF/yr in the baseline, and Historical_Unsplit runs
79% above it as well ({doc}`Results / Historical validation </source/results_historical_validation>`).
The closure terms are built for Product B only. The weighted rim-inflow difference ranges over the
chunks from -1.5% (n09) to +15.3% (n08).

![Weighted annual percent difference by input category](figures/results-product-b/input-distribution/weighted_annual_pctdiff_by_category.png)
*Annual percent difference of each SV and chunk from the baseline, by input category, weighted by
the SV's baseline magnitude. Boxes span the interquartile range over all SVs and chunks.*

### Water-year exceedance

The exceedance figures place each chunk's water years on the baseline's exceedance curve and show
the percent difference at each exceedance level and how far each year's rank moves.

![Water-year exceedance rank-shift concept](figures/results-product-b/input-distribution/wy_exceedance_rank_shift_concept.png)
*Rank shift: each Product B water year is placed on the baseline exceedance curve, and its
displacement from the matching baseline percentile is measured.*

::::{tab-set}
:::{tab-item} Rim inflow (unimpaired)
![Rim unimpaired exceedance percent difference](figures/results-product-b/input-distribution/summary_term_exceedance/RimUNIMP_pct_diff.png)
![Rim unimpaired rank shift](figures/results-product-b/input-distribution/summary_term_exceedance/RimUNIMP_rank_shift.png)
:::
:::{tab-item} Rim inflow (total)
![Rim total exceedance percent difference](figures/results-product-b/input-distribution/summary_term_exceedance/RimTotal_pct_diff.png)
![Rim total rank shift](figures/results-product-b/input-distribution/summary_term_exceedance/RimTotal_rank_shift.png)
:::
:::{tab-item} CalSimHydro
![CalSimHydro exceedance percent difference](figures/results-product-b/input-distribution/summary_term_exceedance/CalSimHydro_pct_diff.png)
![CalSimHydro rank shift](figures/results-product-b/input-distribution/summary_term_exceedance/CalSimHydro_rank_shift.png)
:::
:::{tab-item} Delta channel depletion
![DCD exceedance percent difference](figures/results-product-b/input-distribution/summary_term_exceedance/DCD_pct_diff.png)
![DCD rank shift](figures/results-product-b/input-distribution/summary_term_exceedance/DCD_rank_shift.png)
:::
:::{tab-item} Reservoir evaporation
![Reservoir evaporation exceedance percent difference](figures/results-product-b/input-distribution/summary_term_exceedance/ResEvap_pct_diff.png)
![Reservoir evaporation rank shift](figures/results-product-b/input-distribution/summary_term_exceedance/ResEvap_rank_shift.png)
:::
:::{tab-item} Small watersheds
![Small watersheds exceedance percent difference](figures/results-product-b/input-distribution/summary_term_exceedance/SWS_pct_diff.png)
![Small watersheds rank shift](figures/results-product-b/input-distribution/summary_term_exceedance/SWS_rank_shift.png)
:::
::::

### Chunk-to-chunk spread

Per category, the percent and absolute difference of each SV's chunk mean from the baseline, chunk
by chunk.

::::{tab-set}
:::{tab-item} Rim inflow
![Rim inflow chunk spread](figures/results-product-b/input-distribution/chunk_spread_by_category/Rim_Inflow.png)
:::
:::{tab-item} CalSimHydro
![CalSimHydro chunk spread](figures/results-product-b/input-distribution/chunk_spread_by_category/CalSimHydro.png)
:::
:::{tab-item} Reservoir evaporation
![Reservoir evaporation chunk spread](figures/results-product-b/input-distribution/chunk_spread_by_category/Reservoir_Evaporation.png)
:::
:::{tab-item} Small watersheds
![Small watersheds chunk spread](figures/results-product-b/input-distribution/chunk_spread_by_category/Small_Watersheds.png)
:::
::::

## CalSim 3 runs

Each chunk runs as its own 100-year CalSim 3 study from the baseline's starting state of
October 1921 ({doc}`CalSim Runs overview </source/calsim-run/overview>`).

### Solver feasibility

The v1.1 study carries Fixes 1 and 2 and Fix 11, which floors the Lyons water available at zero
and carries chunk n10 through June 2006. Chunk n10 takes its first month of SVs from the baseline.
All ten chunks run to September 2021. Millerton inflow peaks at 1,191 TAF in a month (n01, June
1980), and Millerton storage falls to 73.5 TAF (n07, April 2001); the San Joaquin restoration rules
stay feasible in both
({doc}`infeasibility report </source/calsim-run/sjr_infeasibility_report>`).

### Chunk means against the baseline, WY1922-2021

Mean water-year values in TAF, storage at the end of September. The driest years are single water
years.

| Metric | Baseline, WY1922-2021 | Chunk means | Chunk means against the baseline | Baseline driest year | Driest chunk year |
|---|---|---|---|---|---|
| Delta inflow | 21,372 | 20,909 to 26,404 | -2.2% to +23.5% | 7,364 | 5,964 |
| Sacramento River at Freeport | 15,407 | 15,601 to 18,292 | +1.3% to +18.7% | 6,243 | 4,815 |
| Cache Slough | 2,475 | 2,313 to 4,051 | -6.5% to +63.7% | -43 | -25 |
| San Joaquin River at Vernalis | 2,607 | 2,227 to 3,096 | -14.6% to +18.8% | 831 | 635 |
| Delta outflow (NDOI) | 15,310 | 14,908 to 19,788 | -2.6% to +29.2% | 3,932 | 3,299 |
| Banks exports | 2,484 | 2,374 to 2,869 | -4.4% to +15.5% | 666 | 280 |
| Jones exports | 2,468 | 2,448 to 2,639 | -0.8% to +6.9% | 1,335 | 716 |
| CVP deliveries | 4,631 | 4,590 to 4,950 | -0.9% to +6.9% | 2,967 | 1,917 |
| CVP deliveries north of Delta | 2,050 | 2,062 to 2,136 | +0.6% to +4.2% | 1,624 | 1,257 |
| CVP deliveries south of Delta | 2,581 | 2,528 to 2,816 | -2.1% to +9.1% | 1,336 | 660 |
| SWP deliveries | 2,393 | 2,292 to 2,796 | -4.2% to +16.9% | 419 | 205 |
| Shasta storage | 2,877 | 2,706 to 3,049 | -5.9% to +6.0% | 550 | 550 |
| Oroville storage | 1,896 | 1,791 to 2,113 | -5.5% to +11.5% | 171 | 26 |
| San Luis storage | 639 | 496 to 639 | -22.4% to +0.1% | 97 | 80 |
| San Luis CVP storage | 215 | 121 to 153 | -43.5% to -28.8% | 38 | 38 |
| San Luis SWP storage | 424 | 371 to 486 | -12.5% to +14.8% | 42 | 42 |

Nine of the ten chunks carry more Delta inflow than the baseline. The driest chunk year falls below
the baseline's driest year in every delivery and export metric: CVP deliveries reach 1,917 TAF
against 2,967 TAF and SWP deliveries 205 TAF against 419 TAF.

### Chunk means against the baseline's WY1949-2018

The baseline's WY1949-2018 mean of Delta inflow is 7.3% above its WY1922-2021 mean. Against those
70 years:

| Metric | Mean of the chunk means | Baseline, WY1922-2021 | Difference | Baseline, WY1949-2018 | Difference | Chunk means against WY1949-2018 | Chunks above WY1949-2018 |
|---|---|---|---|---|---|---|---|
| Delta inflow | 23,214 | 21,372 | +8.6% | 22,923 | +1.3% | -8.8% to +15.2% | 4 |
| Sacramento River at Freeport | 16,706 | 15,407 | +8.4% | 16,270 | +2.7% | -4.1% to +12.4% | 6 |
| Cache Slough | 3,016 | 2,475 | +21.8% | 2,910 | +3.6% | -20.5% to +39.2% | 4 |
| San Joaquin River at Vernalis | 2,607 | 2,607 | 0.0% | 2,813 | -7.3% | -20.8% to +10.1% | 3 |
| Delta outflow (NDOI) | 16,959 | 15,310 | +10.8% | 16,695 | +1.6% | -10.7% to +18.5% | 4 |
| Banks exports | 2,564 | 2,484 | +3.2% | 2,609 | -1.7% | -9.0% to +10.0% | 4 |
| Jones exports | 2,540 | 2,468 | +2.9% | 2,527 | +0.5% | -3.1% to +4.4% | 5 |
| CVP deliveries | 4,756 | 4,631 | +2.7% | 4,729 | +0.6% | -2.9% to +4.7% | 6 |
| CVP deliveries north of Delta | 2,096 | 2,050 | +2.2% | 2,072 | +1.1% | -0.5% to +3.1% | 7 |
| CVP deliveries south of Delta | 2,660 | 2,581 | +3.1% | 2,657 | +0.1% | -4.9% to +6.0% | 6 |
| SWP deliveries | 2,484 | 2,393 | +3.8% | 2,524 | -1.6% | -9.2% to +10.8% | 4 |
| Shasta storage | 2,886 | 2,877 | +0.3% | 2,998 | -3.8% | -9.7% to +1.7% | 1 |
| Oroville storage | 1,923 | 1,896 | +1.4% | 1,978 | -2.8% | -9.4% to +6.9% | 3 |
| San Luis storage | 567 | 639 | -11.2% | 670 | -15.3% | -26.0% to -4.6% | 0 |
| San Luis CVP storage | 137 | 215 | -36.1% | 225 | -38.9% | -46.0% to -31.9% | 0 |
| San Luis SWP storage | 430 | 424 | +1.4% | 445 | -3.4% | -16.7% to +9.3% | 4 |

Against WY1949-2018 the chunk means bracket the baseline: deliveries and exports fall within 2%,
four chunks carry more Delta inflow and six less, and Shasta storage runs 3.8% low and Oroville
storage 2.8% low.
San Luis CVP storage stays 32-46% low in every chunk. The single-series runs show a smaller drop
(-25.8% for Historical_Unsplit and -29.0% for Product A over WY1922-2018). In the Historical_Unsplit
run the {doc}`diagnosis </source/calsim-run/historical_unsplit_diagnosis>` traces it to the
CalSimHydro records of the CVP south-of-Delta units.

::::{tab-set}
:::{tab-item} Range of chunk means
![Range of 100-year chunk means against the baseline's WY1949-2018](figures/results-product-b/calsim-run/benchmark-wy1949-2018/range_100yr_block_means_vs_historical.png)
:::
:::{tab-item} Mean annual by chunk
![Mean annual percent difference from the baseline's WY1949-2018](figures/results-product-b/calsim-run/benchmark-wy1949-2018/heatmap_mean_annual.png)
:::
::::

*Percent difference of each chunk's mean from the baseline's WY1949-2018 mean.*

### Worst rolling means

For 13 metrics (Cache Slough and the CVP and San Luis totals left out), the postprocessor finds
each chunk's lowest 2-, 5- and 10-year rolling mean and compares it with the baseline's. Over
WY1922-2021, where chunk and baseline both span 100 years, a chunk's worst 10-year mean falls below
the baseline's in 40 of the 130 chunk-metric pairs, all 13 metrics in n02. Against WY1949-2018 the
count is 98, but a 100-year chunk has 91 ten-year windows against the benchmark's 61, so its minimum
tends to run lower whatever the climate.

### Figures, against WY1922-2021

::::{tab-set}
:::{tab-item} Range of chunk means
![Range of 100-year chunk means against the baseline](figures/results-product-b/calsim-run/range/range_100yr_block_means_vs_historical.png)
:::
:::{tab-item} Mean annual by chunk
![Mean annual percent difference from the baseline](figures/results-product-b/calsim-run/range/heatmap_mean_annual.png)
:::
::::

Annual non-exceedance CDFs of the ten chunks and the baseline:

::::{tab-set}
:::{tab-item} Delta inflow
![Delta inflow annual CDF](figures/results-product-b/calsim-run/annual_cdf/DELTAINFLOWFORNDOI.png)
:::
:::{tab-item} Freeport
![Sacramento River at Freeport annual CDF](figures/results-product-b/calsim-run/annual_cdf/C_SAC048.png)
:::
:::{tab-item} Cache Slough
![Cache Slough annual CDF](figures/results-product-b/calsim-run/annual_cdf/C_CSL004A.png)
:::
:::{tab-item} Vernalis
![San Joaquin River at Vernalis annual CDF](figures/results-product-b/calsim-run/annual_cdf/C_SJR070.png)
:::
:::{tab-item} Delta outflow
![Delta outflow annual CDF](figures/results-product-b/calsim-run/annual_cdf/NDOI.png)
:::
:::{tab-item} Banks
![Banks exports annual CDF](figures/results-product-b/calsim-run/annual_cdf/C_CAA003.png)
:::
:::{tab-item} Jones
![Jones exports annual CDF](figures/results-product-b/calsim-run/annual_cdf/C_DMC000.png)
:::
:::{tab-item} CVP
![CVP deliveries annual CDF](figures/results-product-b/calsim-run/annual_cdf/DEL_CVP_TOTAL.png)
:::
:::{tab-item} SWP
![SWP deliveries annual CDF](figures/results-product-b/calsim-run/annual_cdf/DEL_SWP_TOTAL.png)
:::
:::{tab-item} Shasta
![Shasta storage annual CDF](figures/results-product-b/calsim-run/annual_cdf/S_SHSTA.png)
:::
:::{tab-item} Oroville
![Oroville storage annual CDF](figures/results-product-b/calsim-run/annual_cdf/S_OROVL.png)
:::
:::{tab-item} San Luis
![San Luis storage annual CDF](figures/results-product-b/calsim-run/annual_cdf/S_SLUIS_TOTAL.png)
:::
:::{tab-item} San Luis CVP
![San Luis CVP storage annual CDF](figures/results-product-b/calsim-run/annual_cdf/S_SLUIS_CVP.png)
:::
::::

Annual values of each chunk and the baseline as box plots:

::::{tab-set}
:::{tab-item} Delta inflow
![Delta inflow box plots](figures/results-product-b/calsim-run/block_boxplots/DELTAINFLOWFORNDOI.png)
:::
:::{tab-item} Freeport
![Sacramento River at Freeport box plots](figures/results-product-b/calsim-run/block_boxplots/C_SAC048.png)
:::
:::{tab-item} Cache Slough
![Cache Slough box plots](figures/results-product-b/calsim-run/block_boxplots/C_CSL004A.png)
:::
:::{tab-item} Vernalis
![San Joaquin River at Vernalis box plots](figures/results-product-b/calsim-run/block_boxplots/C_SJR070.png)
:::
:::{tab-item} Delta outflow
![Delta outflow box plots](figures/results-product-b/calsim-run/block_boxplots/NDOI.png)
:::
:::{tab-item} Banks
![Banks exports box plots](figures/results-product-b/calsim-run/block_boxplots/C_CAA003.png)
:::
:::{tab-item} Jones
![Jones exports box plots](figures/results-product-b/calsim-run/block_boxplots/C_DMC000.png)
:::
:::{tab-item} CVP
![CVP deliveries box plots](figures/results-product-b/calsim-run/block_boxplots/DEL_CVP_TOTAL.png)
:::
:::{tab-item} SWP
![SWP deliveries box plots](figures/results-product-b/calsim-run/block_boxplots/DEL_SWP_TOTAL.png)
:::
:::{tab-item} Shasta
![Shasta storage box plots](figures/results-product-b/calsim-run/block_boxplots/S_SHSTA.png)
:::
:::{tab-item} Oroville
![Oroville storage box plots](figures/results-product-b/calsim-run/block_boxplots/S_OROVL.png)
:::
:::{tab-item} San Luis
![San Luis storage box plots](figures/results-product-b/calsim-run/block_boxplots/S_SLUIS_TOTAL.png)
:::
:::{tab-item} San Luis CVP
![San Luis CVP storage box plots](figures/results-product-b/calsim-run/block_boxplots/S_SLUIS_CVP.png)
:::
::::

The ten chunks end to end after the baseline, with the Product A run's 10-year rolling mean over
WY1922-2018:

::::{tab-set}
:::{tab-item} Delta inflow
![Delta inflow 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/DELTAINFLOWFORNDOI.png)
:::
:::{tab-item} Freeport
![Sacramento River at Freeport 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/C_SAC048.png)
:::
:::{tab-item} Cache Slough
![Cache Slough 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/C_CSL004A.png)
:::
:::{tab-item} Vernalis
![San Joaquin River at Vernalis 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/C_SJR070.png)
:::
:::{tab-item} Delta outflow
![Delta outflow 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/NDOI.png)
:::
:::{tab-item} Banks
![Banks exports 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/C_CAA003.png)
:::
:::{tab-item} Jones
![Jones exports 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/C_DMC000.png)
:::
:::{tab-item} CVP
![CVP deliveries 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/DEL_CVP_TOTAL.png)
:::
:::{tab-item} SWP
![SWP deliveries 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/DEL_SWP_TOTAL.png)
:::
:::{tab-item} Shasta
![Shasta storage 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/S_SHSTA.png)
:::
:::{tab-item} Oroville
![Oroville storage 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/S_OROVL.png)
:::
:::{tab-item} San Luis
![San Luis storage 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/S_SLUIS_TOTAL.png)
:::
:::{tab-item} San Luis CVP
![San Luis CVP storage 1,000-year series](figures/results-product-b/calsim-run/timeseries_1000yr/S_SLUIS_CVP.png)
:::
::::

The worst 2-year and 5-year windows of each chunk (grey) over the baseline's (black), with the
driest chunk highlighted:

::::{tab-set}
:::{tab-item} Delta inflow
![Delta inflow worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/DELTAINFLOWFORNDOI_worst_2yr.png)
![Delta inflow worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/DELTAINFLOWFORNDOI_worst_5yr.png)
:::
:::{tab-item} Freeport
![Sacramento River at Freeport worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/C_SAC048_worst_2yr.png)
![Sacramento River at Freeport worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/C_SAC048_worst_5yr.png)
:::
:::{tab-item} Cache Slough
![Cache Slough worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/C_CSL004A_worst_2yr.png)
![Cache Slough worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/C_CSL004A_worst_5yr.png)
:::
:::{tab-item} Vernalis
![San Joaquin River at Vernalis worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/C_SJR070_worst_2yr.png)
![San Joaquin River at Vernalis worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/C_SJR070_worst_5yr.png)
:::
:::{tab-item} Delta outflow
![Delta outflow worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/NDOI_worst_2yr.png)
![Delta outflow worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/NDOI_worst_5yr.png)
:::
:::{tab-item} Banks
![Banks exports worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/C_CAA003_worst_2yr.png)
![Banks exports worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/C_CAA003_worst_5yr.png)
:::
:::{tab-item} Jones
![Jones exports worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/C_DMC000_worst_2yr.png)
![Jones exports worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/C_DMC000_worst_5yr.png)
:::
:::{tab-item} CVP
![CVP deliveries worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/DEL_CVP_TOTAL_worst_2yr.png)
![CVP deliveries worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/DEL_CVP_TOTAL_worst_5yr.png)
:::
:::{tab-item} SWP
![SWP deliveries worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/DEL_SWP_TOTAL_worst_2yr.png)
![SWP deliveries worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/DEL_SWP_TOTAL_worst_5yr.png)
:::
:::{tab-item} Shasta
![Shasta storage worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/S_SHSTA_worst_2yr.png)
![Shasta storage worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/S_SHSTA_worst_5yr.png)
:::
:::{tab-item} Oroville
![Oroville storage worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/S_OROVL_worst_2yr.png)
![Oroville storage worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/S_OROVL_worst_5yr.png)
:::
:::{tab-item} San Luis
![San Luis storage worst 2-year window](figures/results-product-b/calsim-run/worst_window_sequences/2yr/S_SLUIS_TOTAL_worst_2yr.png)
![San Luis storage worst 5-year window](figures/results-product-b/calsim-run/worst_window_sequences/5yr/S_SLUIS_TOTAL_worst_5yr.png)
:::
::::
