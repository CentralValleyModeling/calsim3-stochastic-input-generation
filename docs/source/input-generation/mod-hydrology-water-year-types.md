# mod_hydrology/water_year_types

```{admonition} Repository Module
:class: tip

**Module:** `mod_hydrology/water_year_types/`  
Sacramento 40-30-30 and San Joaquin 60-20-20 index classification
```

Water year types (WYTs) are computed from the rim inflows of `mod_hydrology/rim_inflow/` and consumed by several downstream modules including Delta Channel Depletion, Reservoir Storage Curves, Tulare Groundwater Terms, Upper Watershed, and Other/Miscellaneous variables.

## Methodology

Two independent indices are calculated from the rim inflows:

**Sacramento Valley 40-30-30 Index** aggregates unimpaired flows from four rim watersheds (SRBB, OROV, YUBA, FOLS). The index is computed recursively, where each year's value depends on the prior year:

$$\text{SacIndex}_i = 0.4 \cdot \text{AprJul}_i + 0.3 \cdot \text{OctMar}_i + 0.3 \cdot \min(\text{SacIndex}_{i-1},\, 10.0)$$

**San Joaquin Valley 60-20-20 Index** aggregates unimpaired flows from four SJ tributaries (ST, TU, ME, SJ) with a heavier weight on the April--July snowmelt period:

$$\text{SJIndex}_i = 0.6 \cdot \text{AprJul}_i + 0.2 \cdot \text{OctMar}_i + 0.2 \cdot \min(\text{SJIndex}_{i-1},\, 4.5)$$

Each index value maps to one of five WYT classes (Wet (W), Above Normal (AN), Below Normal (BN), Dry (D), Critical (C)) using fixed thresholds (MAF):

| Index | Critical | Dry | Below Normal | Above Normal / Wet |
|-------|:--------:|:---:|:------------:|:------------------:|
| Sacramento | < 5.4 | < 6.5 | < 7.8 | < 9.2 / >= 9.2 |
| San Joaquin | < 2.1 | < 2.5 | < 3.1 | < 3.8 / >= 3.8 |

The recursion starts from CDEC's index for the water year before the first one computed. Historical_Unsplit and Product A cover every water year of the rim-inflow model run, WY1916-2018, and start from CDEC's WY1915 values. Each of the 10 Product B chunks is labelled from WY1922 and, like its CalSim 3 run, starts from the baseline's WY1921 state, so the recursion of every chunk starts from CDEC's WY1921 values (Sac 9.20, SJ 3.23). `_1_calc_WYTs.py` takes `--product historical|A|B`, and `_2_compare_wyts.py --product historical|A` draws the validation figures below.

## Results

`_2_compare_wyts.py --product historical` compares the Historical_Unsplit indices and year types with CDEC's over WY 1922-2018.

The Sacramento index averages 7.52 MAF against CDEC's 7.89 MAF. Most of the shortfall falls before 1950: the index runs 0.97 MAF below CDEC on average over WY 1922-1949 and 0.13 MAF below over WY 1950-2018. SAC-SMA's volume deficit at Bend Bridge and Shasta falls in the same early years ({doc}`mod-hydrology-rim-inflow`). The year type matches CDEC in 77 of 97 years, 14 of the 28 years before 1950 and 63 of the 69 after. Historical_Unsplit is the drier class in 19 of the 20 mismatches, and 18 of them are one class apart.

The San Joaquin index averages 3.11 MAF against CDEC's 3.19 MAF, 0.19 MAF higher than CDEC over WY 1922-1949 and 0.19 MAF lower over WY 1950-2018. Its year type matches in 78 of 97 years. Each of the 19 mismatches is one class apart, 14 drier and 5 wetter.

::::{tab-set}
:::{tab-item} Index time series
![WYT index time series of Historical_Unsplit and CDEC](figures/water-year-types_index-comparison.png)
*Sacramento 40-30-30 (top) and San Joaquin 60-20-20 (bottom) indices of Historical_Unsplit (orange) and CDEC (blue), WY 1922-2018. Dashed lines mark the class thresholds. The figure labels Historical_Unsplit "Product A (non-det)".*
:::
:::{tab-item} CDF comparison
![WYT index CDF of CDEC, Historical_Unsplit and Product B](figures/water-year-types_index-cdf.png)
*Cumulative distribution of the Sacramento (left) and San Joaquin (right) indices: CDEC over WY 1922-2021 (blue), Historical_Unsplit over WY 1922-2018 (orange) and the 10 Product B chunks (gray). The chunk means of the Sacramento index range from 7.73 to 8.91 MAF against CDEC's 7.86 MAF, and those of the San Joaquin index from 2.83 to 3.27 MAF against 3.18 MAF.*
:::
::::

