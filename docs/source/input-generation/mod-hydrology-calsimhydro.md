# mod_hydrology/calsimhydro

```{admonition} Repository Module
:class: tip

**Module:** `mod_hydrology/calsimhydro/`  
Sacramento Valley water budget model processing
```

CalSimHydro is a water budget model that calculates agricultural and urban water demands, groundwater interactions, and return flows for 58 Water Budget Areas (WBAs) across California's Central Valley. It provides inputs for CalSim 3 including applied water demands, deep percolation, surface runoff, and actual evapotranspiration. By variable count, it is the largest single input category in the CalSim 3 stochastic inventory.

## Methodology

CalSimHydro reads precipitation, reference ETo, crop ET and pan evaporation, all built from the climate of the set. `_1_compile_precip.py` averages precipitation over the grid cells of each WBA, weighted by their area inside it. `mod_forcing/climate/_4_refet_product_et.py` writes the reference ETo and the crop ET ({doc}`mod-forcing-climate`). For pan evaporation at Gerber (WBA 02), `_2b_compile_pan_evap.py` computes Hargreaves-Samani reference ET from temperature at the eight Gerber grid cells and quantile-maps it onto the CalSim 3 pan record, with the map fit on Historical_Unsplit climate over WY 1921-2018.

The external CalSimHydro and Rebalance runs of Historical_Unsplit and Product A cover 1921-2018, and `_3_postprocess_single.py` delivers their SVs over WY 1922-2018.

An important model version issue arose during processing: CalSimHydro 2015 is required for DCR 2023 compatibility, as the 2020 version is missing WBAs 50 and 91. During initial runs, a DSS file writing issue was traced to mixed string/numeric WBA identifiers (WBA 73 appeared as both text and integer), requiring explicit type handling in the output scripts.

The version incompatibility first surfaced when the Rebalance model produced errors using L2020A CalSimHydro output, reporting that initial time series for areas "50" and "91" were missing. The Rebalance package ran successfully with the older L2015A output, but the L2020A output lacked these demand areas. Changing the PART F identifier from L2020A to L2015A in the DSS file did not resolve it. The root cause was missing demand units in the L2020A configuration: units 50_PA1, 91_PA, and 91_PR had to be added. An updated "Existing CSHydro" package with the corrected configuration defined the required demand areas and let the Rebalance module run.

WBA 90 is a stand-in for WBA 91's precipitation. No WBA 91 polygon is available (`calsim3.gpkg` has none), so `reference/WBA_Grid_Info.txt` lists WBA 90's 113 grid cells under WBA_91, and WBA 91 gets WBA 90's precipitation in every set. CalSim 3's historical input gives WBA 91 a separate series, 15% wetter than WBA 90's over WY1922-2018 (8.90 against 7.77 in/yr). Historical_Unsplit and Product A give both areas the same 7.55 in/yr, 15% below WBA 91's historical mean.

## Results

`_3_postprocess_single.py --product historical --skip-validate` compares the 746 CalSimHydro SVs of the Historical_Unsplit run with the CalSim 3 baseline SVs over WY 1922-2018. The SJR Rebalance writes 97 of them, for the San Joaquin WBAs. The run takes the set's precipitation, reference ETo, crop ET and pan evaporation together, so its differences from the baseline combine all four inputs.

| Part C | CalSim 3 (TAF/yr) | Historical_Unsplit (TAF/yr) | Difference (TAF/yr) | Difference (%) |
|--------|------:|------:|------:|------:|
| Applied water | 15,465 | 16,265 | +801 | +5.2 |
| Deep percolation | 4,118 | 4,644 | +526 | +12.8 |
| Surface runoff | 2,440 | 2,207 | -233 | -9.5 |
| Tailwater | 3,005 | 3,075 | +69 | +2.3 |
| Return flow (rice) | 351 | 348 | -3 | -0.9 |
| Urban demand | 1,003 | 1,003 | 0 | 0.0 |
| Wastewater | 503 | 503 | 0 | 0.0 |

_Mean annual volume of the CalSimHydro SVs summed by Part C, WY 1922-2018 (`baseline/annual_difference_by_partc.csv`)._

Applied water rises 801 TAF/yr, and crops other than rice account for 778 TAF/yr of it, 6.9% above the baseline; the applied water of rice and of wetlands changes by less than 1%. Deep percolation rises 12.8% while surface runoff falls 9.5%. Urban demand and wastewater are the same as in the baseline.

```{image} figures/calsimhydro_annual-difference-by-partc.png
:alt: Difference of the CalSimHydro SVs from the CalSim 3 baseline by Part C
:width: 90%
:align: center
```

_Difference in mean annual volume (TAF/yr) of the CalSimHydro SVs, Historical_Unsplit minus the CalSim 3 baseline, summed by Part C over WY 1922-2018, with applied water split by crop type from its Part B prefix. The labels give the total and its percent of the baseline. The figure labels Historical_Unsplit "Product A (non-det)"._

Swap runs separate the four inputs. Each reruns the Historical_Unsplit CalSimHydro model over 1921-2018 with some of CalSim 3's input files (`BASE/CalSim3/CSHydro_Existing/inputDSS`) in place of the set's. Land use and the other files are the same in both, and the rerun without a swap reproduces the stored run exactly. The table sums the SVs that CalSimHydro writes itself and leaves out the rice and Rebalance SVs; the 6 deep percolation SVs of the Rebalance carry 13 of the 526 TAF/yr rise.

| CalSim 3 inputs in the run | Applied water (TAF/yr) | Deep percolation (TAF/yr) | Surface runoff (TAF/yr) |
|--------|------:|------:|------:|
| None (Historical_Unsplit) | 13,320 | 3,924 | 2,207 |
| `CS3_ET.dss` | 12,568 | 3,322 | 2,170 |
| Native-vegetation records of `CS3_ET.dss` | 13,320 | 3,680 | 2,178 |
| Daily precipitation | 13,324 | 4,084 | 2,528 |
| Precipitation, `CS3_ET.dss`, reference ETo and pan evaporation | 12,539 | 3,446 | 2,489 |
| CalSim 3 baseline SVs | 12,515 | 3,411 | 2,440 |

_Mean annual volume of the 278 applied water, 36 deep percolation and 42 surface runoff SVs of `CS3L2015V0Hydro_SV.dss` that have a baseline, WY 1922-2018._

With all four CalSim 3 inputs the model comes within 1.0% of the baseline applied water and deep percolation, and within 2.0% of its surface runoff. CalSim 3's `CS3_ET.dss` removes 752 of the 805 TAF/yr by which these applied water SVs exceed the baseline, and it lowers deep percolation by 603 TAF/yr, to 2.6% below the baseline. Its native-vegetation records alone lower deep percolation by 245 TAF/yr, 242 of it from October to April, and leave applied water unchanged; the native-vegetation ET of CUP+ raises CalSimHydroEE deep percolation the same way ({doc}`mod-hydrology-calsimhydro-ee`). The crop records account for the applied water and for the other 358 TAF/yr of deep percolation. In the root-zone budget (`IDC_BUDGET.DSS`), Historical_Unsplit crop ET runs 2,305 TAF/yr (32%) above CalSim 3's from May to September, and its native-vegetation ET 756 TAF/yr (26%) below from October to April. Precipitation works the other way: CalSim 3's raises deep percolation by 160 TAF/yr and surface runoff by 321 TAF/yr, so the Historical_Unsplit precipitation accounts for the fall in surface runoff.