# CalSim 3 stochastic hydroclimate inputs

This project generates monthly inputs for CalSim 3, California's water system planning model, using three climate datasets from the [California Statewide Weather Generator](https://data.cnra.ca.gov/dataset/ca-weather-generator-gridded-climate-pr-tmin-tmax-2023):

| Climate set | Weather record | Water years |
| --- | --- | --- |
| Historical_Unsplit | Historical weather with the temperature trend retained | 1922-2018 |
| Product A | Historical weather with the temperature trend removed | 1922-2018 |
| Product B | Synthetic weather sequences resampled from 1948-2018 | 1,000 years in ten consecutive 100-year blocks |

## Project status

Version 1.1 is under review. The studies use the 2023 Delivery Capability Report baseline and a dPL-calibrated SAC-SMA model for rim inflows. CalSimHydro uses reference evapotranspiration adjusted to Spatial CIMIS and crop evapotranspiration calculated with PyCUP.

See the [v1.0 pre-release](https://github.com/CentralValleyModeling/calsim3-stochastic-input-generation/releases/tag/v1.0), [changelog](CHANGELOG.md) and [open issues](https://github.com/CentralValleyModeling/calsim3-stochastic-input-generation/issues).

## Getting started

1. [Set up the software and data](SETUP.md).
2. [Generate and validate Historical_Unsplit and Product A](Product_A_Validation_Manifest.md). Historical_Unsplit provides the starting state for Product B.
3. [Generate Product B and run the ten CalSim 3 studies](Product_B_Production_Manifest.md).

For the methods and results, see the [draft report source](report/).