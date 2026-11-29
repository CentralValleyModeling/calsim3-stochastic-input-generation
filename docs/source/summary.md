# Wrap-up

This page collects the v1.1 results, the findings behind them and the items still open
({doc}`changelog`). The numbers come from
{doc}`Results / Historical validation </source/results_historical_validation>`,
{doc}`Results / Product B </source/results_product_b>` and the
{doc}`Historical_Unsplit diagnosis </source/calsim-run/historical_unsplit_diagnosis>`.

## Key results

### Historical_Unsplit

Over WY1922-2018 the 1,240 time-varying generated SVs reach a median monthly R2 of 0.966 against
the CalSim 3 baseline (DCR 2023), 0.971 over WY1922-1971 and 0.969 over WY1972-2018. Over
WY1972-2018, the primary comparison, the CalSim 3 run on these inputs carries 1.9% less Delta
inflow than the baseline and delivers 4.9% less SWP water, while CVP deliveries rise 0.6%.
Vernalis flow runs 15.1% low and San Luis CVP storage at the end of September 35.5% low. Over
WY1922-1971 Delta inflow falls 7.2% short.

### Product A

Against Historical_Unsplit, Product A's temperature SVs run 1.6 F warmer over WY1922-1971 and
0.5 F warmer over WY1972-2018. Its detrending raises the rim inflows by up to 2.6% before 1972. In
the CalSim 3 run, Delta outflow rises 4.7% over WY1922-1971, and exports and deliveries move by
less than 2% in every period.

### Product B

Averaged over the ten chunks, the rim inflows run 5.9% above the baseline. In the CalSim 3 runs
the mean of the chunk means of Delta inflow is 8.6% above the baseline's WY1922-2021 mean and 1.3%
above its mean over WY1949-2018, the complete water years of the 1948-2018 climate record that WGEN
resamples. Against WY1949-2018, deliveries and exports
fall within 2%, and every chunk holds San Luis CVP storage 32-46% below the baseline. The driest
chunk years fall below the baseline's driest year in every delivery and export metric. With Fixes
1, 2 and 11 in the CalSim 3 study, all ten chunks run to September 2021
({doc}`infeasibility report </source/calsim-run/sjr_infeasibility_report>`).

## Key findings

### Rim inflows before 1972

SAC-SMA's rim inflows carry no bias correction. The Bend Bridge anchor is 14.7% below the baseline
over WY1922-1971 and 1.6% below over WY1972-2018.

The swap runs place most of the pre-1972 Delta inflow loss with the inputs other than CalSimHydro,
among which the rim inflows dominate. In WY1922-1949 the Shasta basin is drier: its
Historical_Unsplit precipitation SV is 15.7% below the baseline. In WY1950-1971 the shortfall sits
in the Oroville unimpaired flow and the Millerton inflow. San Joaquin precipitation is 3.5% low
there while its unimpaired flow is 13.3% low, so the rim-inflow model's response carries that part.

### CalSimHydro demand and San Luis CVP storage

In every period CalSimHydro applied water runs about 5% above the baseline and deep percolation
12-13% above. Over WY1922-2018, reruns with CalSim 3's `CS3_ET.dss` bring both within 3% of the
baseline and CalSimHydroEE deep percolation to 21.0 TAF/yr, against the baseline's 20.1
({doc}`CalSimHydro </source/input-generation/mod-hydrology-calsimhydro>`,
{doc}`CalSimHydroEE </source/input-generation/mod-hydrology-calsimhydro-ee>`).
In the CVP south-of-Delta ag and exchange contractor units the applied-water demand
falls 246 TAF from February to June and rises 256 TAF from July to September. San Luis CVP supplies
the summer increase and ends September lower. Setting those units' records back to the baseline
removes 65 of the 72 TAF that the CalSimHydro records take from San Luis CVP storage over
WY1972-2018, when the run's whole drop is 81 TAF (35.5%). The Product B chunks hold San Luis
CVP storage 36% below the baseline over WY1922-2021, against 25.8% for Historical_Unsplit and 29.0%
for Product A over WY1922-2018.

### The years behind Product B

WGEN resamples the climate of calendar years 1948-2018, the years with atmospheric circulation
data, so its draws reach from WY1948 to WY2019 and WY1949-2018 are the complete water years among
them. The baseline's mean Delta inflow over WY1949-2018 is 7.3% above its WY1922-2021 mean. Product B's chunk
means of Delta inflow run 8.6% above the baseline over WY1922-2021 and 1.3% above it over
WY1949-2018, with four of the ten chunks above the WY1949-2018 mean and six below.

### Trinity precipitation

The baseline's Trinity precipitation SV is about 40% below PRISM (issue #78). Historical_Unsplit's
Trinity unimpaired flow runs 40.6% above the baseline over WY1922-1971 and 5.2% above over
WY1972-2018.

## Open items and recommendations

- The SAC-SMA response in the Oroville and San Joaquin basins from WY1950 to WY1985 and the
  year-type method of I_JBP006 remain open for the pre-1972 Delta inflow and for the Vernalis and
  Mendota Pool flows ({doc}`Historical_Unsplit diagnosis </source/calsim-run/historical_unsplit_diagnosis>`).
- Historical_Unsplit's tenfold precipitation values are corrected only within SAC-SMA's 4,410
  cells. Elsewhere `utils/wgen.py` has no table yet and warns about each summer spike it finds.
- SH_UHH averages the climate over `CS3_I_SHSTA_GridInfo.txt`, which counts 1,084 sq mi outside the
  Shasta drainage, most of it the endorheic Goose Lake basin. Pointing it at
  `CS3_I_SHSTA_no_gooselake_GridInfo.txt` needs a rerun of `_2_uhh_basin_averages.py` for all three
  sets and new compiles.
- The reservoir database gives ALDER the coordinates of Caples Lake, so its evaporation in every set
  runs 33% below the baseline; the cell near Alder Creek gives 3.4% below. The fix needs a rerun of
  `_2_run_reservoir_evap.py` for all three sets and new compiles
  ({doc}`Reservoir evaporation </source/input-generation/mod-reservoir-evaporation>`).
- `_4_pge_wy_allocation.py` applies the PGE_WY_ALLOCATION_SV thresholds to FOLSM_INFLOW, though they
  were fitted on UNIMP_FOLS, the index they belong to: on the CalSim 3 inputs they give $R^2$ 0.75
  from FOLSM_INFLOW and 0.90 from UNIMP_FOLS. The fix needs a rerun for all three sets and new compiles
  ({doc}`Upper watershed </source/input-generation/mod-other-upper-watershed>`).
- The CUP+ ET of v1.1 departs from CalSim 3's `CS3_ET.dss`. On Historical_Unsplit its crop ET runs
  32% higher from May to September and its native-vegetation ET 26% lower from October to April.
  DWR's 2025 PyCUP historical run gives the same native-vegetation ET as v1.1, and the PyCUP
  README cites an ET bug study of the Excel CUP+. Which
  ET CalSim 3 should read remains open
  ({doc}`CalSimHydro </source/input-generation/mod-hydrology-calsimhydro>`).
- The WGEN pool holds no climate data before 1948, so Product B cannot resample the droughts of the
  1920s and 1930s. Paleo conditioning or a longer weather-regime record would add them.
- DCR 2027 retires several closure terms and may update reservoir sedimentation and operating
  rules. The modules that run external models (CalSimHydro, CalSimHydroEE, Small Watersheds,
  Delta Channel Depletion and the Delta Salinity Model) must match its baseline, and its
  integration tests should run the stochastic inputs.