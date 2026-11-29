# Historical_Unsplit run against the baseline

The CalSim 3 run on the v1.1 Historical_Unsplit inputs carries less Delta inflow than the CalSim 3
baseline run (DCR 2023) in every period. Before 1972 rim inflows below the baseline's cause most of
the shortfall. After 1971 the CalSimHydro records (-182 TAF/yr) and the other inputs (-249) share
it, and I_JBP006 and the Millerton inflow carry 135 of the other inputs' part. Four swap runs, each
setting one group of inputs back to the baseline, split each difference among the groups
([Swap runs](#swap-runs)).
`postprocessing/calsim_runs/_single_postproc.py --product historical` compares the two runs;
{doc}`Results / Historical validation </source/results_historical_validation>` gives its tables
for all 16 metrics.

Mean water-year values in TAF/yr, storage in TAF at the end of September:

| Run difference | Historical_Unsplit minus baseline | Cause | Shown by |
|---|---|---|---|
| Delta inflow, WY1922-1971 | -1,447 (-7.2%) | Other inputs (-1,070), mostly rim inflows below the baseline's, and CalSimHydro records (-363) | Other-inputs and CalSimHydro swaps; SV volumes within the group |
| Delta inflow, WY1972-2018 | -428 (-1.9%) | CalSimHydro records (-182) and other inputs (-249), of which I_JBP006 and the Millerton inflow -135 | Other-inputs, CalSimHydro and JBP+Millerton swaps |
| Banks exports and SWP deliveries, WY1972-2018 | -123 (-4.8%) and -120 (-4.9%) | About half CalSimHydro records outside the CVP south-of-Delta units, half other inputs | CalSimHydro, other-inputs and units swaps |
| San Luis CVP storage, WY1972-2018 | -81 (-35.5%) | CVP south-of-Delta ag and exchange contractor demand that moves from spring to summer (-65) | CVP south-of-Delta units swap |
| Vernalis, WY1972-2018 | -452 (-15.1%) | I_JBP006 and the Millerton inflow (-130), CalSimHydro records (-152), the rest of the other inputs (-169 if the two effects add) | JBP+Millerton, CalSimHydro and other-inputs swaps |
| Mendota Pool surplus and James Bypass, WY1972-2018 | -89 (-49.6%) and -57 (-28.7%) | I_JBP006 and the Millerton inflow | JBP+Millerton swap |

## Delta inflow before 1972

Over WY1922-1971 the other-inputs group carries 1,070 of the 1,447 TAF/yr Delta inflow loss and
764 of the 954 TAF/yr Freeport loss. The rim inflows dominate that group: their inflow records are
834 TAF/yr below the baseline in WY1922-1949 and 1,340 TAF/yr below in WY1950-1971, while the small
watersheds and the Delta channel depletion drains move by 31 TAF/yr or less.

In WY1922-1949 the Shasta basin is drier. Its precipitation SV is 15.7% below the baseline, Shasta
inflow 19% below, and the Keswick release falls by 696 TAF/yr. Against PRISM, the WGEN grid
precipitation is 8% low over Shasta and 12% low over Whiskeytown before WY1950 and within about 1%
after it, while the baseline precipitation SVs of both basins run 5-6% above PRISM in both periods.
Most of the gap between the two precipitation SVs after 1950 therefore comes from the baseline.

In WY1950-1971 Shasta inflow is only 261 TAF/yr low. The shortfall sits in the Oroville unimpaired
flow (-349 TAF/yr) and the Millerton inflow (-262 TAF/yr). San Joaquin precipitation is 3.5% below
the baseline there while its unimpaired flow is 13.3% below, so that part comes from SAC-SMA's
response to the climate. The Trinity inflow is 415 TAF/yr high.

Historical_Unsplit's Trinity precipitation runs 60-107% above the baseline SV, partly because that
SV is about 40% below PRISM (issue #78). The Trinity inflow is 52% higher than the baseline's in
WY1922-1949 and 4% higher in WY1986-2015.

## CalSimHydro and the SWP after 1971

Over WY1972-2018 the CalSimHydro applied water SVs are 786 TAF/yr (5.2%) above the baseline, 545
TAF/yr of it in WBAs 60N-64 on the San Joaquin valley floor. Surface runoff falls 142 TAF/yr and
deep percolation rises 567 TAF/yr. Over WY1922-2018 the same applied water SVs are 801 TAF/yr
above the baseline, and the 278 applied water SVs that CalSimHydro writes itself and that have a
baseline are 805 TAF/yr above it. A rerun of the Historical_Unsplit CalSimHydro model with CalSim
3's `CS3_ET.dss` removes 752 of those 805 TAF/yr
({doc}`../input-generation/mod-hydrology-calsimhydro`), so the ET input drives the extra applied
water.

The CalSimHydro records outside the CVP south-of-Delta units lower Delta inflow by 190 TAF/yr,
Vernalis by 167, and Banks exports and SWP deliveries by 54 each. The other inputs take a further
64 TAF/yr from Banks and 65 from SWP deliveries. Before 1972 the CalSimHydro effect on Delta inflow
doubles to -363 TAF/yr with the surface runoff (-317 TAF/yr), while the applied water stays about
the same (+814 TAF/yr) and deep percolation rises 488 TAF/yr.

Against a CalSimHydro run on the historical inputs, the Historical_Unsplit ET of WBAs 60N-64 is 303
TAF lower from November to April and 500 TAF higher from June to September. That reference run
departs from the baseline SVs by 2-4% in applied water and deep percolation overall, and by much
more in the CVP south-of-Delta project units, so the next section uses the demand records that
CalSim reads.

## San Luis CVP storage

The CalSimHydro records cause 72 of the 81 TAF drop in San Luis CVP storage at the end of September
over WY1972-2018, and the records of the CVP south-of-Delta units 65 of those 72. Over WY1922-1971
the CalSimHydro effect is about the same (-70 TAF), but the other inputs (+18) and the interaction
(+21) offset most of it. The units are the ag units of WBAs 50, 71, 72, 73, 90 and 91, which
`DEL_CVP_PAG_S` serves along with the two San Felipe units, and the exchange contractor units of
WBAs 64, 72 and 73, which `DEL_CVP_PEX_S` serves. Their applied-water demand is 246 TAF lower from
February to June and 256 TAF higher from July to September, 5 TAF lower over the year.

The deliveries follow that demand. San Luis CVP releases less in spring, holds 71 TAF more at the
end of June, releases 121 TAF more in July and August, ends September 72 TAF lower and stays lower
through the winter. The CVP allocations do not change (`PERDV_CVP*` stays within 0.5 points in all
564 months). Ten years (WY1980, 1982, 1983, 1993, 1995, 1998, 2005, 2006, 2011 and 2017) carry 45
of the 72 TAF. In those years San Luis CVP in the swap run is full in March and April, so the
lower spring demand becomes less Jones pumping, and Jones runs near its 4,600 cfs capacity in
summer in both runs, so the higher summer demand comes out of San Luis. The swap runs place the
demand shift in the units' CalSimHydro records but do not split it among CalSimHydro's inputs.

:::{dropdown} Monthly means, Historical_Unsplit run minus the CalSimHydro swap, WY1972-2018
TAF; storage at the end of the month.

| Term | Oct | Nov | Dec | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | WY |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Applied-water demand, PAG and PEX units | 24 | 4 | -45 | 2 | -2 | -43 | -100 | -48 | -53 | 99 | 122 | 35 | -5 |
| `DEL_CVP_TOTAL_S` | 13 | 3 | -29 | 1 | -2 | -27 | -74 | -33 | -34 | 72 | 75 | 23 | -12 |
| `C_SLUIS_CVP` (release) | 2 | 0 | -1 | 0 | 0 | -2 | -34 | -20 | -28 | 63 | 58 | 2 | 41 |
| `S_SLUIS_CVP` | -92 | -90 | -69 | -61 | -51 | -27 | 21 | 43 | 71 | 8 | -51 | -72 | |

Pumping into San Luis CVP rises by 41 TAF/yr, as much as the release. In the ten years San Luis
CVP in the swap run holds 967-968 of its 972 TAF in March and April. In April Historical_Unsplit
pumps 2,555 cfs at Jones against the swap run's 3,582, and from July to September its San Luis CVP
releases 240 TAF more.
:::

:::{dropdown} CVP south-of-Delta units against the other CalSimHydro records, WY1972-2018
Mean water-year values in TAF, storage at the end of September. The other records' effect is the
CVP south-of-Delta units swap minus the CalSimHydro swap. The units' effect falls in the same
months: San Luis CVP holds 85 TAF more at the end of June and 65 TAF less at the end of September,
the ten years carry 39 of the 65 TAF, and the CVP allocations again stay within 0.5 points. Year
by year it correlates with the CalSimHydro effect at 0.98, and over WY1922-1971 it is 61 of 70 TAF.

| Metric | CalSimHydro | CVP south-of-Delta units | Other CalSimHydro records |
|---|---|---|---|
| San Luis CVP storage | -72 | -65 | -7 |
| San Luis CVP release | 41 | 47 | -6 |
| Jones exports | 22 | 24 | -2 |
| CVP deliveries south of Delta | -12 | 10 | -21 |
| Delta inflow | -182 | 8 | -190 |
| San Joaquin River at Vernalis | -152 | 15 | -167 |
| Banks exports | -54 | 0 | -54 |
| SWP deliveries | -57 | -3 | -54 |
:::

## Vernalis and Mendota Pool

Over WY1972-2018 the JBP+Millerton swap accounts for the whole drop of the Mendota Pool surplus
and of the James Bypass, and for 130 of the 452 TAF/yr drop at Vernalis. It moves San Luis CVP
storage by 11 TAF. `MDOTA_ABOVE` is the surplus side of the Mendota Pool balance in
`SJR_Cycle_Defs_Local.wresl` (`mdota_above - mdota_below = mp_inflow - mp_deliveries - Sack_short`).

`mod_other/miscellaneous` builds I_JBP006 as a San Joaquin year-type average of the baseline over
WY1922-2021. Over WY1972-2018 that method accounts for 37 of the 57 TAF/yr shortfall, and the
Historical_Unsplit year types, drier in 9 of the 47 years, for the other 20. The baseline mean
rests on a high WY1972-1985 (326 TAF/yr); over WY1986-2015 the baseline and Historical_Unsplit
agree within 5 TAF/yr.

The Millerton inflow comes from SAC-SMA and is 12% low over WY1972-2018, while San Joaquin
precipitation is 0.7% low and temperature 0.14 F lower. Most of the shortfall lies in WY1950-1985:
-15% in WY1950-1971 and -19% in WY1972-1985, against -8% in WY1986-2015. WY1922-1949 is 5% high.

:::{dropdown} I_JBP006 and Millerton inflow by period
Mean water-year inflow in TAF, with I_JBP006 also rebuilt by the year-type average on the
historical San Joaquin year types.

| Period | I_JBP006 baseline | I_JBP006 on historical year types | I_JBP006 Historical_Unsplit | I_MLRTN baseline | I_MLRTN Historical_Unsplit |
|---|---|---|---|---|---|
| WY1922-1949 | 64 | 113 | 141 | 1,601 | 1,675 |
| WY1950-1971 | 129 | 131 | 113 | 1,776 | 1,514 |
| WY1972-1985 | 326 | 205 | 145 | 2,079 | 1,676 |
| WY1986-2015 | 134 | 142 | 139 | 1,668 | 1,541 |
| WY1972-2018 | 199 | 162 | 142 | 1,836 | 1,615 |
:::

## Swap runs

Of the 1,733 SV records, 1,112 differ between the Historical_Unsplit and baseline SV files. Each
swap run is the Historical_Unsplit study (WRIMS 2, CBC solver) over WY1922-2018 with one group of
records set back to the baseline values, and a group's effect is the Historical_Unsplit run minus
its swap run. Run locally, the study reproduces the Historical_Unsplit DV file exactly over
WY1922-1923, the span checked.

| Run | Records set to the baseline values |
|---|---|
| CalSimHydro swap | the 516 records of `mod_hydrology/calsimhydro` (500) and `calsimhydro_ee` (16) |
| Other-inputs swap | the other 596: rim inflows (227), small watersheds (122), reservoir evaporation (94), climate (56), Delta channel depletion (28), 45 from five other modules and 24 that no module's delivery CSVs carry |
| JBP+Millerton swap | I_JBP006, I_MLRTN and I_MLRTN_IMP |
| CVP south-of-Delta units swap | the 46 differing applied-water and tailwater records of the CVP south-of-Delta ag units (50_PA1, 71_PA1-8, 72_PA, 73_PA1-3, 90_PA1-2, 91_PA) and exchange contractor units (72_XA1-3, 73_XA, 64_XA) |

The interaction is the part of the Historical_Unsplit minus baseline difference that the
CalSimHydro and other-input effects leave. It stays within 17 TAF/yr over WY1972-2018 and 30 TAF/yr
over WY1922-1971, so the two effects add for the large metrics. For a small total they need not:
San Luis CVP storage over WY1922-1971 has an interaction of +21 TAF against a total of -31 TAF.

:::{dropdown} Attribution, WY1972-2018
Mean water-year values in TAF, storage at the end of September. The JBP+Millerton column is part of
the other-inputs effect.

| Metric | Baseline | Historical_Unsplit minus baseline | CalSimHydro | Other inputs | JBP+Millerton |
|---|---|---|---|---|---|
| Delta inflow | 23,067 | -428 (-1.9%) | -182 | -249 | -135 |
| Sacramento River at Freeport | 16,014 | 208 (1.3%) | 8 | 194 | -4 |
| Cache Slough | 3,169 | -100 (-3.1%) | -39 | -67 | -4 |
| San Joaquin River at Vernalis | 2,983 | -452 (-15.1%) | -152 | -299 | -130 |
| Delta outflow (NDOI) | 16,960 | -387 (-2.3%) | -165 | -228 | -122 |
| Banks exports | 2,565 | -123 (-4.8%) | -54 | -64 | -14 |
| Jones exports | 2,463 | 13 (0.5%) | 22 | -10 | -3 |
| CVP deliveries north of Delta | 2,035 | 39 (1.9%) | 43 | -3 | 0 |
| CVP deliveries south of Delta | 2,605 | -12 (-0.5%) | -12 | -4 | 12 |
| SWP deliveries | 2,477 | -120 (-4.9%) | -57 | -65 | -18 |
| Shasta storage | 2,931 | -131 (-4.5%) | -26 | -122 | 2 |
| Oroville storage | 1,930 | -52 (-2.7%) | -12 | -47 | 1 |
| San Luis CVP storage | 228 | -81 (-35.5%) | -72 | -16 | -11 |
| San Luis SWP storage | 447 | -27 (-6.0%) | -5 | -25 | -3 |
| Mendota Pool surplus (`MDOTA_ABOVE`) | 180 | -89 (-49.6%) | 14 | -95 | -90 |
| James Bypass | 199 | -57 (-28.7%) | 0 | -57 | -57 |
:::

:::{dropdown} Attribution, WY1922-1971
Mean water-year values in TAF, storage at the end of September. The JBP+Millerton column is part of
the other-inputs effect.

| Metric | Baseline | Historical_Unsplit minus baseline | CalSimHydro | Other inputs | JBP+Millerton |
|---|---|---|---|---|---|
| Delta inflow | 20,013 | -1,447 (-7.2%) | -363 | -1,070 | -29 |
| Sacramento River at Freeport | 14,991 | -954 (-6.4%) | -185 | -764 | -4 |
| Cache Slough | 1,884 | -393 (-20.8%) | -108 | -281 | 1 |
| San Joaquin River at Vernalis | 2,272 | -34 (-1.5%) | -112 | 82 | -25 |
| Delta outflow (NDOI) | 13,958 | -1,265 (-9.1%) | -274 | -978 | -19 |
| Banks exports | 2,427 | -139 (-5.7%) | -91 | -50 | 11 |
| Jones exports | 2,482 | -161 (-6.5%) | -11 | -150 | -30 |
| CVP deliveries south of Delta | 2,572 | -146 (-5.7%) | -33 | -121 | 9 |
| SWP deliveries | 2,334 | -141 (-6.0%) | -90 | -55 | 10 |
| Shasta storage | 2,839 | -281 (-9.9%) | -42 | -209 | 1 |
| Oroville storage | 1,877 | -147 (-7.8%) | -28 | -121 | 1 |
| San Luis CVP storage | 202 | -31 (-15.4%) | -70 | 18 | 4 |
| James Bypass | 92 | 37 (39.8%) | 0 | 37 | 37 |
:::

## Open items

- Which ET the CalSimHydro inputs should carry: the CUP+ ET of the pipeline or CalSim 3's
  `CS3_ET.dss`, which removes most of the extra applied water.
- SAC-SMA's response in the Oroville and San Joaquin basins from WY1950 to WY1985, behind the
  pre-1972 Delta inflow loss and the Millerton shortfall.
- The I_JBP006 year-type average, behind most of the Mendota Pool and James Bypass drop.
