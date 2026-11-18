# mod_reservoir/evaporation

```{admonition} Repository Module
:class: tip

**Module:** `mod_reservoir/evaporation/`  
Hargreaves-Samani evaporation for 95 reservoirs
```


Evaporation calculations for 95 CalSim 3.0 reservoirs distributed across three regions: 52 in the Sacramento Valley, 38 in the San Joaquin Valley, and 5 grouped as Other. Each reservoir has an associated Excel spreadsheet with five different reconstruction methods, but the majority employ monthly regression calibration with the Hargreaves-Samani evaporation equation.

## Methodology

### Hargreaves-Samani equation

The Hargreaves-Samani equation provides the core evaporation calculation using temperature and solar radiation as primary drivers. The equation requires daily maximum temperature, daily minimum temperature, day of year, and reservoir latitude. Monthly radiation factors and calibration coefficients specific to each reservoir adjust raw evaporation estimates to match historical patterns. These parameters were extracted from the original Excel spreadsheets and stored in a JSON database for programmatic access.

The approach employs VLOOKUP-style elevation adjustment where calibration factors vary with reservoir surface elevation. The monthly calibration tunes the estimates so seasonal patterns match historical evaporation observations or water balance-derived estimates.

The Hargreaves-Samani equation computes reference evapotranspiration approximately as:

$$ET_0 = 0.0023 \cdot (T_{mean} + 17.8) \cdot (T_{max} - T_{min})^{0.5} \cdot R_a$$

where $R_a$ is extraterrestrial radiation. Evaporation grows with the square root of the daily temperature range, so a climate set with a narrower range gives less evaporation at the same mean temperature.

### Python automation

The entire Excel calculation process has been replicated in Python, avoiding the need to run 95 Excel spreadsheets multiple times for different climate traces. A dedicated database-extraction script (`_0_extract_reservoir_database.py`) parses the original Excel workbooks and stores all reservoir-specific parameters (monthly radiation factors, calibration coefficients, elevation adjustment tables, latitude, and surface area relationships) in a centralized JSON database. This single file holds all 95 reservoir configurations and allows parameter lookups without repeated Excel I/O.

## Results

`_1_excel_to_python_validation.py` recomputes the 120 months each workbook holds, WY 1922-1931, from the workbook's own Tmax and Tmin. Python reproduces the Excel evaporation of all 95 reservoirs exactly.

`_2_run_reservoir_evap.py --product historical --compare-baseline` compares the mean annual evaporation of each reservoir on the Historical_Unsplit climate with the CalSim 3 baseline SV (`ER_<CODE>`) over WY 1922-2018. Averaged over the 95 reservoirs, Historical_Unsplit gives 51.5 in/yr against the baseline's 51.2 in/yr. The median reservoir differs by -0.1%, 84 reservoirs agree within 5% and 90 within 10%.

The four reservoirs furthest above the baseline belong to the Other region: SVRWD is 53% above it, PYRMD 40%, CSTIC 31% and DELVE 21%. For these, the baseline itself departs from the workbook. Over the workbook months it differs from the workbook's evaporation by up to 14.9 in/month at SVRWD, while the baselines of 89 reservoirs match their workbooks within 0.005 in/month. ALDER runs 33% below the baseline, though its workbook matches the baseline. The workbook gives ALDER the coordinates of Caples Lake (CAPLS, 38.70 N, 120.06 W), and the Historical_Unsplit cell nearest them averages a Tmax of 12.1 C and a Tmin of -2.1 C over WY 1922-1931, against 18.6 C and 2.9 C in the workbook. The workbook's temperatures match the cell at 38.78 N, 120.41 W, 30 km west of Caples Lake and near Alder Creek in the CalSim 3 schematic (monthly Tmax correlation 1.00, RMSE 0.4 C). On that cell ALDER gives 37.5 in/yr against the baseline's 38.8 in/yr. The Caples Lake coordinates are an error, and the delivered ALDER evaporation of all three sets carries it until the coordinates are corrected and `_2_run_reservoir_evap.py` reruns.

![Reservoir evaporation against the CalSim 3 baseline](figures/evaporation_annual-vs-baseline.png)
*Mean annual evaporation of the 95 reservoirs, WY 1922-2018: box plots of Historical_Unsplit and the CalSim 3 baseline by region (left), and each reservoir against the baseline with a 1:1 line (right), naming the reservoirs more than 10% off. The figure labels Historical_Unsplit "Product A (non-det)".*
