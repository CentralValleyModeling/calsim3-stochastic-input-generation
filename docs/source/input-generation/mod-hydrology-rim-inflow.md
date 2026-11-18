# mod_hydrology/rim_inflow

```{admonition} Repository Module
:class: tip

**Module:** `mod_hydrology/rim_inflow/`  
Rim-inflow SVs from the rim-inflow model's arc flows
```


Rim inflows are the streamflow entering the CalSim 3 model domain from surrounding mountain and foothill watersheds. They are major hydrologic drivers of reservoir inflows and downstream streamflows in the modeled river and tributary network, which makes their accurate reconstruction one of the more important components of the stochastic input generation effort. Of the 241 total rim inflow variables, 227 require stochastic generation (13 have missing historical data and 1 is unused).

The rim-inflow model ({doc}`mod-forcing-inflows`; SAC-SMA in the delivered sets) simulates monthly flow on the 199 rim arcs for each climate set. `_1_build_rim_inflow.py --product historical|A|B` builds the rim-inflow SVs from those arcs with no bias correction.

## Methodology

### From arcs to SVs

`reference/CalSim3_inflow_mapping.csv` gives each SV one method:

| Method | SVs | Series |
|--------|----:|--------|
| arc | 199 | The model's arc as it is. |
| sum | 23 | The 11 UNIMP anchors, each the sum of its arcs; their `_UHH` twins, equal to the anchor as in CalSim 3; and I422, a copy of I_LOSVQ. |
| qmap | 5 | The aliases FOLSM_INFLOW, FOLSOM_INFLOW, I_MLRTN_IMP, I_MELON_FCST and I_EBTML, quantile-mapped from a model series. |
| zero | 1 | I_RUB002, zero in CalSim 3. |
| wyt | 1 | I_JBP006, a San Joaquin year-type average that `mod_other/miscellaneous` builds once the year types exist. |
| none | 12 | No series. With I_RUB002 these are the 13 SVs the inventory marks Missing. |

An anchor is the sum of its arcs, so tributaries and anchor agree in every month. UNIMP_SRBB adds the Sacramento valley node I_SRBB_VAL, the valley floor between the tributaries and Bend Bridge, to its 8 tributary arcs.

SAC-SMA's arc flows already include its share model, which divides the flow of each multi-arc system among that system's arcs (139 of the 196).

### Quantile-mapped SVs

The five quantile-mapped SVs follow the framework in [Quantile Mapping](../methods.md#quantile-mapping). Each map is fitted per calendar month from the CalSim 3 source series to the CalSim 3 SV over WY 1950-2018 and applied to the model's source series, so the SV carries the model's error like the arcs it comes from. Product B is mapped once over all ten chunks.

### Outputs

Historical_Unsplit and Product A cover the whole model run, WY 1916-2018, and their delivery files keep WY 1922-2018. Product B has one file per SV and chunk, each labelled WY 1922-2021. The builder copies the manifest of the model run beside its outputs, and the absorb fits and both compilers stop unless that run comes from the configured model at its pin.
