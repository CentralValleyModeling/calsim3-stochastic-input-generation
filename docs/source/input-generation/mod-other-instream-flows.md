# mod_other/instream_flows

```{admonition} Repository Module
:class: tip

**Module:** `mod_other/instream_flows/`  
Instream flow and restoration release requirements
```


Instream flow and restoration release requirements for regulated rivers based on biological opinions, settlement agreements, and operational constraints. The two primary reconstructions cover San Joaquin River Restoration flows below Friant Dam and Feather River minimum flows below Oroville. Both implementations turn original agreement methodologies into algorithms applicable to synthetic unimpaired flow sequences.

## San Joaquin River restoration flows

### Methodology

The San Joaquin River restoration release requirements are determined from annual unimpaired runoff into Millerton Lake, which classifies each year into one of six restoration year types and establishes the corresponding release schedule. Wetter year types generally require larger releases. This framework was established by the 2006 San Joaquin River Restoration Settlement and documented in the 2017 Restoration Flows Guidelines, Version 2.0 (SJRRP 2017). The implementation is based on the original Excel workbook used to develop the CalSim 3 input series. CalSim 3 represents the requirements using two inputs: REST_REQ_NP, which contains the non-pulse requirements, and REST_REQ_P, which contains the requirement applied during the April pulse period. 

The workbook encodes the release schedules in conditional lookup tables covering the six principal restoration year types, from Critical-Low to Wet, together with transitional schedules between them. Because the relationship includes discontinuities at selected runoff thresholds, relatively small runoff differences near these thresholds can produce substantial changes in the resulting release schedule.

San Joaquin River unimpaired runoff into Millerton Lake is the sole hydrologic input to the reconstruction, the method maps the October to September water-year runoff total to monthly release requirements in two stages. First, the water year (October through September) runoff total sets an annual release allocation by restoration year type:


| Water year runoff (TAF) | Restoration year type | Annual release allocation (TAF) |
|---|---|---|
| below 400 | Critical-Low | 116.9 |
| 400 to 670 | Critical-High | 187.8 |
| 670 to 930 | Dry | 272.3 to 330.3, interpolated |
| 930 to 1,450 | Normal-Dry | 330.3 to 400.3, interpolated |
| 1,450 to 2,500 | Normal-Wet | 400.3 to 547.4, interpolated |
| 2,500 and above | Wet | 673.5 |

The allocation is discontinuous at the 400 TAF, 670 TAF, and 2.5 MAF thresholds, so small runoff differences near these values can shift the schedule between year types.

Second, the annual allocation is converted into a release schedule. The workbook defines twelve reference schedules, matching the Friant Dam default restoration flow schedules. Each carries a fixed annual release total and prescribes a release rate for each of twelve sub-annual blocks (Mar 1-15, Mar 16-31, Apr 1-15, Apr 16-30, May-Jun, Jul-Aug, Sep, Oct, Nov 1-6, Nov 7-10, Nov 11-Dec 31, Jan-Feb):

| Reference schedule (driest to wettest) | Schedule annual total (TAF) |
|---|---|
| Critical-Low | 116.9 |
| Critical-High | 187.8 |
| Critical-High to Dry 1 | 196.7 |
| Critical-High to Dry 2 | 218.1 |
| Critical-High to Dry 3 | 238.8 |
| Critical-High to Dry 4 | 266.9 |
| Critical-High to Dry 5 | 294.9 |
| Dry | 301.3 |
| Normal-Dry | 365.3 |
| Normal-Wet | 473.9 |
| Normal-Wet (+) | 563.0 |
| Wet | 673.5 |

For a given year, the two reference schedules whose annual totals bracket the year's allocation are selected, and each sub-annual block rate is linearly interpolated according to the allocation's position between them. Because the allocation steps from 187.8 to 272.3 TAF at the 670 TAF threshold, no allocation falls between these values, so the first three transitional schedules are never selected; they are listed to document the full set from the source workbook.

The resulting schedule applies over a restoration year running from March through February, keyed to the corresponding water year runoff total. Monthly CalSim inputs are obtained by weighting the block release rates by their number of days in each month and rounding to whole CFS. In April, the pulse rate is applied over the final 16 days and the non-pulse series receives the remaining volume, a convention adopted from the source workbook.


### Results

Two comparisons separate the workbook logic from the hydrology. The first drives the reconstruction with the CalSim 3 UNIMP_SJ, the series behind the DCR 2023 reference inputs, so the remaining differences come from the algorithm alone (`_2_sjr_rest_req.py --product validation`). Over WY 1922-2021 it achieves NSE = 0.99 against the reference inputs for both the monthly non-pulse series and the April pulse values.

The second drives it with the Historical_Unsplit UNIMP_SJ of the rim-inflow model ({doc}`mod-hydrology-rim-inflow`) and compares the result with the same reference inputs over WY 1922-2018 (`_2_sjr_rest_req.py --product historical`). The monthly non-pulse series has $R^2$ = 0.93, NSE = 0.92 and PBIAS = -2.8%, the April pulse values $R^2$ = 0.84, NSE = 0.82 and PBIAS = -9.2%. The Historical_Unsplit UNIMP_SJ averages 1,610 TAF/yr against CalSim 3's 1,723 TAF/yr, and the two runoff series fall in different restoration year types in 21 of the 97 water years, 13 of them with the Historical_Unsplit type the drier. A small runoff difference near the 400 TAF, 670 TAF or 2.5 MAF threshold can change the schedule. The pulse requirement is the most sensitive, since its April 16-30 rate rises from 350 CFS in the Normal-Dry schedule to 4,000 CFS in the Normal-Wet schedule.

::::{tab-set}
:::{tab-item} REST_REQ_NP
![REST_REQ_NP reconstruction](figures/instream-flows_REST_REQ_NP.png)
*`REST_REQ_NP` non-pulse restoration requirement (TAF), Historical_Unsplit against the CalSim 3 baseline ("Historical"), WY 1922-2018, monthly values. The figure labels Historical_Unsplit "Product A (non-det)".*
:::
:::{tab-item} REST_REQ_P
![REST_REQ_P reconstruction](figures/instream-flows_REST_REQ_P.png)
*`REST_REQ_P` pulse restoration requirement (TAF), April values, Historical_Unsplit against the CalSim 3 baseline ("Historical"), WY 1922-2018. Pulse flows apply only in April.*
:::
::::


## Feather River minimum flows

### Methodology

Feather River minimum instream flows implement the 1983 agreement between DWR and the Department of Fish and Game. The agreement specifies four conditions with criteria determining minimum required flows ranging from 750 to 2,500 CFS depending on water availability indicators. The reconstruction implements Conditions 1 through 3 (750--1,700 CFS); Condition 4 (2,500 CFS) was excluded as it was never triggered in the historical record. The reconstruction turns this reference table structure into algorithmic threshold logic using Oroville unimpaired runoff as the primary predictor.

![Feather River MIF Requirements Table](figures/s3-inputs_feather-mif-table.png)
*Minimum flow requirements for the Feather River from the 1983 DWR--DFG agreement. Conditions 1--3 are implemented in the reconstruction; Condition 4 was excluded as it was never triggered in the historical record.*

#### Threshold logic

A schedule year runs from April through the following March, and the logic begins with Condition 3. `_1_min_flow_feather.py` takes the Oroville unimpaired runoff (UNIMP_OROV) of the water year that ends in the schedule year's September. If it falls below 1,246.0 TAF, or its mean with the water year before falls below 3,170.6 TAF, Condition 3 applies with 900 CFS October through February and 750 CFS March through September. The two thresholds are 0.28492 and 0.72503 times 4,373.1 TAF, the mean annual UNIMP_OROV of WY 1921-2021. Otherwise an April-July runoff threshold of 1,068.1 TAF (55% of 1,942 TAF) decides between Conditions 1 and 2. This creates a hierarchical decision structure with increasingly restrictive conditions as water availability declines.

Developing this flowchart required careful interpretation of the 1983 agreement language, which describes conditions in legal prose rather than algorithmic notation. The translation from agreement text to threshold logic was discussed extensively during the November and December progress meetings, with particular attention to whether the rolling average should be computed on a water year or calendar year basis (water year was selected as more hydrologically meaningful) and how to handle the first year of simulation where no prior-year data exists.

![Feather MIF Flowchart](figures/s3-inputs_feather-mif-flowchart.png)
*Feather River minimum instream flow decision logic based on the 1983 DWR--DFG agreement. Orange boxes are calculation steps; teal diamonds are threshold decisions; gray boxes are the resulting minimum flow conditions for the current water year.*

#### Threshold optimization

Original agreement language referenced Oroville storage (preprocessed), but the reconstruction uses Oroville unimpaired runoff as a more direct hydrologic indicator applicable to synthetic sequences. The three key thresholds (1,246.0 TAF annual, 3,170.6 TAF two-year mean, 1,068.1 TAF April-July) were optimized to maximize correspondence with actual CalSim inputs. Condition 4, an upper cap never reached in historical MIF values, was excluded from the reconstruction logic.

#### Condition 4 decision

Condition 4 from the original 1983 agreement was deliberately excluded from the reconstruction. Historical analysis showed that actual minimum instream flow values never exceeded 1,700 CFS, well below Condition 4 thresholds that would require 2,500 CFS. Including rarely or never-triggered conditions in the logic introduces unnecessary complexity and potential for spurious activations in synthetic sequences. The three-condition framework (Conditions 1, 2, 3) covers the historical range using thresholds grounded in observed operations.

### Results

As for the San Joaquin flows, two comparisons separate the logic from the hydrology. Driven by the CalSim 3 UNIMP_OROV with the workbook's thresholds, `_1_min_flow_feather.py --product validation` matches the workbook in all 1,200 months of WY 1922-2021 and the baseline MINFLOWFEATHER in 1,092 of them ($R^2$ = 0.86). The figure below, from the reconstruction workbook, shows that comparison.

![Feather MIF Validation](figures/s3-inputs_feather-mif-validation.png)
*Feather River minimum required flow (CFS), CalSim 3 input (blue) and the reconstruction driven by the CalSim 3 UNIMP_OROV (orange), WY 1922-2021. The blue line shows only where the two differ. Flow values step between the schedule levels of 750, 900, 1,000, 1,200 and 1,700 CFS.*

Driven by the Historical_Unsplit UNIMP_OROV with the production thresholds, the reconstruction has $R^2$ = 0.71, NSE = 0.69 and PBIAS = -2.8% against the baseline over WY 1922-2018 (`_1_min_flow_feather.py --product historical`). The same thresholds on the CalSim 3 UNIMP_OROV give $R^2$ = 0.84 over those years. The Historical_Unsplit inflow averages 4,180 TAF/yr against CalSim 3's 4,338 TAF/yr and picks another schedule in 16 of the 97 schedule years, with 15 years on the dry schedule (1,200 CFS October through February) against CalSim 3's 8.

```{figure} figures/instream-flows_MINFLOWFEATHER.png
:name: fig-minflowfeather
:width: 100%
MINFLOWFEATHER (CFS), Historical_Unsplit against the CalSim 3 baseline ("Historical"), WY 1922-2018. The figure labels Historical_Unsplit "Product A (non-det)".
```

## References

San Joaquin River Restoration Program (SJRRP). 2017. *Restoration Flows Guidelines*, Version 2.0. February 2017. <https://restoresjr.net/>
