# mod_hydrology/calsimhydro_ee

```{admonition} Repository Module
:class: tip

**Module:** `mod_hydrology/calsimhydro_ee/`  
External Elements boundary condition processing
```


**External Elements**

The External Elements (EE) module generates deep percolation outputs for boundary areas outside the main CalSimHydro domain. These provide groundwater recharge boundary conditions for the integrated groundwater-surface water modeling framework.

## Methodology

The External Elements module uses precipitation averaged over the grid cells of each area (`_1_compile_precip_EE.py`) and the evapotranspiration inputs of CalSimHydro ({doc}`mod-hydrology-calsimhydro`). The EE model generates exactly 17 deep percolation variables, each corresponding to an external element recharge zone. The EE model scripts required modification of hard-coded paths for the project directory structure.

## Results

`_2_postprocess_single.py --product historical --skip-validate` compares the 17 deep percolation SVs of the Historical_Unsplit run with the CalSim 3 baseline SVs over WY 1922-2018. Beside them it sets the run of the same model on CalSim 3's historical climate, which reproduces the baseline within 3.4% in total: 20.8 TAF/yr against 20.1 TAF/yr.

The Historical_Unsplit run gives 36.0 TAF/yr of deep percolation, 79% above the baseline. Every SV with a baseline volume rises, by 52% to 432%, with a median of 81% over those 16 SVs (DP_EA_50 is zero in both). DP_EA_06, DP_EA_02, DP_EA_73 and DP_EA_03 carry 11.1 of the 15.9 TAF/yr increase. The largest percentages fall on the smallest volumes: DP_EA_NBAY rises from 0.22 to 1.20 TAF/yr (+432%) and DP_EA_90 from 0.06 to 0.30 TAF/yr (+382%).

Precipitation does not account for the rise. Over the 144 element series of `MonthlyPrecipEE.dss`, the Historical_Unsplit run averages 17.4 in/yr against 17.7 in/yr in the historical-climate run, and the median element is 1.5% drier. The ET input carries the rise. All 142 elements carry native vegetation, whose ET in the Historical_Unsplit `CS3_ET.dss` averages 7.0 in from October to April against 10.3 in for the historical-climate run, while May-September stays near 28.9 in in both. Rerun with the historical-climate run's `CS3_ET.dss`, the Historical_Unsplit model gives 21.0 TAF/yr of deep percolation, and rerun with the historical-climate precipitation it gives 35.5 TAF/yr, so the ET input accounts for 15.0 of the 15.2 TAF/yr rise. In the root-zone budget of the elements (`IDC_BUDGET_EE.DSS`), October-April ET falls from 308 to 230 TAF/yr and May-September ET rises from 247 to 313 TAF/yr, and deep percolation, almost all of it in October-April, rises by 15.2 TAF/yr while precipitation falls by 20 TAF/yr and runoff by 23 TAF/yr.

DWR's 2025 PyCUP historical run (`BASE/PyCUP/assets`) gives WBA 02 native vegetation 8.7 in of ET from October to April and 0.6 in in September, close to the 8.5 in and 0.5 in of v1.1 on Historical_Unsplit, while CalSim 3's `CS3_ET.dss` (`BASE/CalSim3/CSHydro_Existing`), which the historical-climate run reads, gives 11.9 in and 1.8 in. The difference lies between the CUP+ of v1.1 and the ET behind CalSim 3's file, and it reaches every set. The same native-vegetation ET adds 245 TAF/yr to CalSimHydro's deep percolation ({doc}`mod-hydrology-calsimhydro`).

```{image} figures/calsimhydro-ee_annual-difference-by-sv.png
:alt: Difference of the CalSimHydroEE deep percolation SVs from the CalSim 3 baseline
:width: 100%
:align: center
```

_Difference in mean annual deep percolation of the 17 External Element SVs from the CalSim 3 baseline, WY 1922-2018, in TAF/yr (top) and percent (bottom). Bars give the Historical_Unsplit run, dots the run on CalSim 3 historical climate. The figure labels Historical_Unsplit "Product A (non-det)"._

