# WRESL Modifications for Product B Infeasibilities

Modified CalSim 3 WRESL files for the Product B chunks that stop on an infeasible or undefined
step under inputs outside the historical range. Appendix E of the report (`report/E-sjr-infeasibility.tex`)
gives the analysis.

Source study: `9.3.1_danube_hist`

`Mok_WS.wresl`, `Merced_Ops.wresl` and `UpperStanislaus_res_ops.wresl` are the complete files of the
v1.1 Product B runs and replace the study's files of the same name. The other files are excerpts,
the original statement and its replacement; the v1.0 runs carried them.

## Files

| File | Fix | Failure mode | Runs |
|------|-----|-------------|------|
| `Mok_WS.wresl` | 1: floor the July Mokelumne allocation at zero | Low flow (n03, n07) | v1.0, v1.1 |
| `Merced_Ops.wresl` | 2: cap the Bear/Deadman Creek delivery at zero with no inflow | Low flow (n03, n07) | v1.0, v1.1 |
| `SJR_Cycle_Defs_Local.wresl` | 3: raise mdota_max from 10000 to 50000 | High flow (n01, n04, n05, n06) | v1.0 |
| `SJR_Rest_Req_Cycle1.wresl` | 4+5: relax meetSJRR when storage < 130 TAF | Low-storage Friant (n09 c14) | v1.0 |
| `SJR_Rest_Req_Cycle2.wresl` | 6: relax boundC_MLRTNmain and meetSJRR when storage < 130 TAF | Low-storage Friant (n09 c19) | v1.0 |
| `SJR_Rest_Full.wresl` | 7: relax boundC_MLRTNmain when storage < 130 TAF | Low-storage Friant (n09 c24) | v1.0 |
| `friant_wsf.wresl` | 8: guard the TREvap_sep division when area = 0 | Zero-storage Friant (n09 May 1962) | v1.0 |
| `friant_rain_fld_est.wresl` | 8: guard the TF_est_evap division when area = 0 | Zero-storage Friant (n09 May 1962) | v1.0 |
| `SJR_Rest_Req_Cycle3.wresl` | 9: relax meetSJRR when storage < 130 TAF (proactive) | Low-storage Friant | v1.0 |
| `SJR_Rest_Req_Cycle4.wresl` | 10: relax boundC_MLRTNmain and meetSJRR when storage < 130 TAF (proactive) | Low-storage Friant | v1.0 |
| `UpperStanislaus_res_ops.wresl` | 11: floor the Lyons water available at zero in the level 3 lookup | Low water at Lyons (n10 Jun 2006) | v1.1 |

## Original file locations (relative to Run/)

- `SanJoaquin/LowerMokelumne/Mok_WS.wresl`
- `SanJoaquin/Merced/Merced_Ops.wresl`
- `Other/SJR_Cycle_Defs_Local.wresl`
- `SanJoaquin/Friant/SJR_Rest_Req_Cycle1.wresl`
- `SanJoaquin/Friant/SJR_Rest_Req_Cycle2.wresl`
- `SanJoaquin/Friant/SJR_Rest_Full.wresl`
- `SanJoaquin/Friant/friant_wsf.wresl`
- `SanJoaquin/Friant/friant_rain_fld_est.wresl`
- `SanJoaquin/Friant/SJR_Rest_Req_Cycle3.wresl`
- `SanJoaquin/Friant/SJR_Rest_Req_Cycle4.wresl`
- `SanJoaquin/UpperStanislaus/Phoenix/UpperStanislaus_res_ops.wresl`
