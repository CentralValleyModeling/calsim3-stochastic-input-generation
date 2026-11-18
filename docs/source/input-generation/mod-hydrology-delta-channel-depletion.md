# mod_hydrology/delta_channel_depletion

```{admonition} Repository Module
:class: tip

**Module:** `mod_hydrology/delta_channel_depletion/`  
Delta consumptive use and seepage (DCD/DETAW)
```


Delta Channel Depletion (DCD) represents consumptive use and seepage in the Sacramento-San Joaquin Delta. The model operates on a "planning study" configuration (as opposed to "historical study") to align with CalSim 3 DCR 2023. The two configurations differ in their assumptions. The planning study configuration assumes equilibrium groundwater and land use conditions appropriate for long-term planning, matching the DCR 2023 baseline. Using the historical configuration would inject year-specific calibration adjustments that are not reproducible from synthetic climate alone.

## Methodology

Temperature and precipitation data come directly from WGEN without additional processing. The DETAW component computes crop water demands from temperature and precipitation, which then feed into the DCD model to simulate agricultural water use, seepage, and return flows across Delta islands. The DCD version 2.1 was downloaded for this project, with key inputs including groundwater contribution rate (held constant at 0.4 for the planning study configuration), irrigation efficiency parameters, and land use classifications.

For each climate set, `_1_compile_precip_DETAW.py` compiles the station climate data and `_1b_prepare_dcd_run.py` writes it, with the set's Sacramento Valley water year types, into a copy of the planning study run. DCD.py then runs DETAW and DCD, and `_1c_build_cs3sv_dss.py` writes the DSS file the postprocessors read. DCD.py goes on when DETAW fails and reruns its kernel on the DETAW output already in the folder, so `_1b_prepare_dcd_run.py` empties `DETAW/Output` and `DCD/Output/CALSIM3` before each run, and `_1c_build_cs3sv_dss.py` checks that DETAW's precipitation output matches the run's climate data and calendar and that the node and island records end at the calendar's last month. The planning study repeats the historical 2015 land use in every year, and every set runs on it with its own water year types. A Product B chunk runs through WY2021, so its run folder needs rows 2019-2021 added to the planning study's groundwater rate file, `GW_RATES_CALSIM3.TXT`.

The master inventory requires 28 DCD variables, and the model writes 24 of them: irrigation, seepage and drainage at eight CalSim nodes. `_1c_build_cs3sv_dss.py` adds the deep percolation (DP_DELTA_DCD, DP_WBA50_DCD) and groundwater flow (GW_DELTA_DCD, GW_WBA50_DCD) of the Delta and of WBA 50. Each is the sum over the 168 islands of the island's flow times its share of that area. Mohammad Hasan of DWR's Modeling Support Office provided the shares (`reference/WeightedRatiosForDCD.csv`); each island's Delta and WBA 50 shares add to 1.


## Results

`_2_postprocess_single.py --product historical --skip-validate` compares the 28 DCD SVs of the Historical_Unsplit run with the planning study run over WY 1922-2018. The planning study reproduces the mean annual volumes of the CalSim 3 baseline SVs within 0.05%. The DSS files hold monthly flows in CFS, and the comparison converts each month to a volume in TAF before summing the water year.

The largest differences are in drainage and deep percolation. Drainage at Sacramento South (DRN_SAC_SOUTH) falls 9.0 TAF/yr (3.1%) and the Delta's deep percolation (DP_DELTA_DCD) 5.9 TAF/yr (7.9%); six more drainage SVs fall by 0.4 to 3.6 TAF/yr. DRN_50_PA2 and DP_WBA50_DCD rise by 0.5 and 0.2 TAF/yr, which is 12.7% and 5.7% of their small volumes. Irrigation changes by at most 2.0 TAF/yr (1.5%) and groundwater flow by at most 1.2 TAF/yr (0.7%). Seepage changes by less than 0.25 TAF/yr.

```{figure} figures/dcd_annual-difference-by-sv.png
:name: fig-dcd-differences
:width: 100%
Difference in mean annual volume of the 28 DCD SVs, Historical_Unsplit minus the planning study run, WY 1922-2018, in TAF/yr (top) and percent (bottom), colored by Part C. The figure labels Historical_Unsplit "Product A (non-det)".
```

A 1921-2018 run of DETAW and DCD takes about 25 minutes. Each Product B chunk runs in its own folder.
