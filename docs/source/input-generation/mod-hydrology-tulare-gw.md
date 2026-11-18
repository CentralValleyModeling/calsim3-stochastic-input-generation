# mod_hydrology/tulare_gw_terms

```{admonition} Repository Module
:class: tip

**Module:** `mod_hydrology/tulare_gw_terms/`  
Tulare Basin groundwater terms via WYT averaging
```


Groundwater pumping (`GP_GWR15` through `GP_GWR21`) and deep percolation (`DP_GWR15` through `DP_GWR21`) are 14 Tulare Basin groundwater stress terms: seven pumping terms and seven deep percolation terms. CalSim 3 documentation describes Tulare region groundwater pumping and deep percolation as region indexed inputs passed to the groundwater DLL, and identifies seven Tulare Basin subregions in the groundwater DLL configuration ([CalSim 3 Hydrology Report (DCR 2023)](https://data.cnra.ca.gov/dataset/a3bb1ddd-624b-4c3d-95e7-2aa6b3bf2b5b/resource/6ba59600-d562-44da-a267-a6a50dff3f0d/download/final_cs3_hydrologyreport_v2.pdf), Fig. 15-9, p. 15-21). These terms are reconstructed using WYT based monthly averaging rather than a full Tulare Basin C2VSim simulation.

## Methodology

The Tulare groundwater terms are reconstructed using San Joaquin Water Year Type (WYT) monthly averaging. For each calendar month and San Joaquin WYT category (Wet, Above Normal, Below Normal, Dry, Critical), historical values are averaged to produce representative monthly patterns. These WYT month patterns are then applied to the synthetic sequences using their reconstructed San Joaquin WYT classification.

Quantile mapping was evaluated but not adopted for this term group. Screening against candidate rim inflow predictors produced weak to moderate relationships, with correlations below 0.8 for all 14 terms. WYT averaging was therefore selected as the more stable approach.

This approach does not attempt to simulate Tulare Basin groundwater conditions. Running C2VSim for 1,000 years would require land use projections, agricultural demand assumptions, and computational resources beyond Phase I scope. These terms act as placeholders that keep groundwater within a reasonable range rather than simulated quantities. The current CalSim 3 model domain covers the Sacramento River and San Joaquin River Hydrologic Regions and the Delta, but only a northwest part of the Tulare Lake Hydrologic Region, where a complete Tulare Lake module is still under development [CalSim 3 Hydrology Report (DCR 2023)](https://data.cnra.ca.gov/dataset/a3bb1ddd-624b-4c3d-95e7-2aa6b3bf2b5b/resource/6ba59600-d562-44da-a267-a6a50dff3f0d/download/final_cs3_hydrologyreport_v2.pdf).

## Results

`_1_wyt_monthlyavg.py --product historical` applies the monthly averages to the San Joaquin year types of Historical_Unsplit and compares the 14 terms with the CalSim 3 baseline SVs over WY 1922-2018. Each figure sets the two monthly series side by side (left) and their non-exceedance distributions (right), and labels Historical_Unsplit "Product A (non-det)".

Historical_Unsplit's San Joaquin year type differs from CalSim 3's in 19 of the 97 years ({doc}`mod-hydrology-water-year-types`), and the scores hardly depend on it. The same averages applied to CalSim 3's own year types give an NSE within 0.02 of each value below (`monthly_avg_historical/tulare_gw_terms_actual_vs_reconstructed.csv`), so the averaging, more than the year types, limits the fit.

### Groundwater pumping terms

NSE ranges from 0.71 at `GP_GWR19` to 0.96 at `GP_GWR15`, and PBIAS from +0.3% to +1.3%. The averages flatten the peaks: the highest month of `GP_GWR19` is 117.0 TAF against the baseline's 173.5 TAF.

::::{tab-set}
:::{tab-item} GP_GWR15
![GP_GWR15 groundwater pumping](figures/tulare-gw_gp-gwr15.png)
*`GP_GWR15` groundwater pumping, WY 1922-2018, the pumping term with the highest agreement. NSE = 0.96, PBIAS = 0.6%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} GP_GWR16
![GP_GWR16 groundwater pumping](figures/tulare-gw_gp-gwr16.png)
*`GP_GWR16` groundwater pumping, WY 1922-2018. NSE = 0.79, PBIAS = 0.9%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} GP_GWR17
![GP_GWR17 groundwater pumping](figures/tulare-gw_gp-gwr17.png)
*`GP_GWR17` groundwater pumping, WY 1922-2018. NSE = 0.87, PBIAS = 1.3%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} GP_GWR18
![GP_GWR18 groundwater pumping](figures/tulare-gw_gp-gwr18.png)
*`GP_GWR18` groundwater pumping, WY 1922-2018. NSE = 0.94, PBIAS = 0.7%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} GP_GWR19
![GP_GWR19 groundwater pumping](figures/tulare-gw_gp-gwr19.png)
*`GP_GWR19` groundwater pumping, WY 1922-2018, the pumping term with the lowest agreement. NSE = 0.71, PBIAS = 0.8%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} GP_GWR20
![GP_GWR20 groundwater pumping](figures/tulare-gw_gp-gwr20.png)
*`GP_GWR20` groundwater pumping, WY 1922-2018. NSE = 0.87, PBIAS = 0.3%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} GP_GWR21
![GP_GWR21 groundwater pumping](figures/tulare-gw_gp-gwr21.png)
*`GP_GWR21` groundwater pumping, WY 1922-2018. NSE = 0.91, PBIAS = 0.4%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
::::

### Deep percolation terms

Deep percolation follows its year types less closely than pumping does. NSE ranges from 0.32 at `DP_GWR21` to 0.63 at `DP_GWR17`, and every term runs slightly low, with PBIAS from -0.4% to -1.0%. The averages miss the peaks and lift the lows: `DP_GWR18` peaks at 228.0 TAF in a month against the baseline's 531.6 TAF, and `DP_GWR21` never falls below 38.8 TAF, where the baseline reaches 26.0 TAF.

::::{tab-set}
:::{tab-item} DP_GWR15
![DP_GWR15 deep percolation](figures/tulare-gw_dp-gwr15.png)
*`DP_GWR15` deep percolation, WY 1922-2018. NSE = 0.59, PBIAS = -0.8%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} DP_GWR16
![DP_GWR16 deep percolation](figures/tulare-gw_dp-gwr16.png)
*`DP_GWR16` deep percolation, WY 1922-2018. NSE = 0.52, PBIAS = -0.4%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} DP_GWR17
![DP_GWR17 deep percolation](figures/tulare-gw_dp-gwr17.png)
*`DP_GWR17` deep percolation, WY 1922-2018, the deep percolation term with the highest agreement. NSE = 0.63, PBIAS = -0.8%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} DP_GWR18
![DP_GWR18 deep percolation](figures/tulare-gw_dp-gwr18.png)
*`DP_GWR18` deep percolation, WY 1922-2018. NSE = 0.61, PBIAS = -1.0%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} DP_GWR19
![DP_GWR19 deep percolation](figures/tulare-gw_dp-gwr19.png)
*`DP_GWR19` deep percolation, WY 1922-2018. NSE = 0.46, PBIAS = -0.4%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} DP_GWR20
![DP_GWR20 deep percolation](figures/tulare-gw_dp-gwr20.png)
*`DP_GWR20` deep percolation, WY 1922-2018. NSE = 0.43, PBIAS = -0.8%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
:::{tab-item} DP_GWR21
![DP_GWR21 deep percolation](figures/tulare-gw_dp-gwr21.png)
*`DP_GWR21` deep percolation, WY 1922-2018, the term with the lowest agreement. NSE = 0.32, PBIAS = -0.7%; Historical_Unsplit (red) against the CalSim 3 baseline (blue).*
:::
::::

## References

California Department of Water Resources (DWR). 2023. *Final CalSim 3 Hydrology Report*. Companion technical document to the *Final State Water Project Delivery Capability Report 2023* (DCR 2023). <https://data.cnra.ca.gov/dataset/a3bb1ddd-624b-4c3d-95e7-2aa6b3bf2b5b/resource/6ba59600-d562-44da-a267-a6a50dff3f0d/download/final_cs3_hydrologyreport_v2.pdf>
