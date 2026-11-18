# mod_hydrology/small_watersheds

```{admonition} Repository Module
:class: tip

**Module:** `mod_hydrology/small_watersheds/`  
Small tributary groundwater recharge processing
```


The Small Watersheds module generates groundwater recharge estimates for 210 small watershed areas throughout the Central Valley.

## Methodology

The Small Watersheds executable operates similarly to CalSimHydro water budget calculation. However, the module takes ET as a repeating 12-month seasonal pattern without interannual variation, meaning precipitation drives all year-to-year variability in results. Precipitation comes directly from WGEN data without bias correction or post-processing. With ET fixed, precipitation is the only input in which a set's run differs from the run on CalSim historical inputs.

`_1_compile_precip_sws.py` computes the monthly precipitation of each watershed from its grid cells, weighted by their area inside the watershed, and writes it into the model's `CVprecip` input file.

## Results

`_2_postprocess_single.py --product historical --skip-validate` compares the 210 groundwater inflow SVs of the Historical_Unsplit run with the CalSim 3 baseline SVs over WY 1922-2018. The run on CalSim historical inputs is part of the comparison too: it gives 330.0 TAF/yr in total, 7.0% above the baseline's 308.3 TAF/yr.

The Historical_Unsplit run gives 295.7 TAF/yr, 4.1% below the baseline and 10.4% below the run on CalSim historical inputs. Of the 118 SVs with a baseline volume, 78 fall, 34 rise and 6 do not change, with a median change of -7.3%; the other 92 are zero in the baseline and sum to 0.1 TAF/yr in the Historical_Unsplit run. Differences run from -1.58 to +2.08 TAF/yr per SV.

Percentages spread most where volumes are small. The seven SVs above 10 TAF/yr carry 163.3 TAF/yr of the baseline and change by -9.0% to +4.6%, 5.3 TAF/yr less in all. The 67 SVs below 1 TAF/yr range from -91.5% to +225%.

```{image} figures/small-watersheds_annual-difference-by-sv.png
:alt: Difference of the Small Watersheds SVs from the CalSim 3 baseline against the baseline volume
:width: 100%
:align: center
```

_Difference in mean annual volume of each Small Watersheds SV from the CalSim 3 baseline, WY 1922-2018, in TAF/yr (left) and percent (right), against the baseline volume on a log scale. The dashed line marks the median percent difference of the 118 SVs with a baseline volume. The figure labels Historical_Unsplit "Product A (non-det)"._
