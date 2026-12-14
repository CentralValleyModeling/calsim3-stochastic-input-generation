# CalSim 3 stochastic hydroclimate inputs

This project generates monthly inputs for CalSim 3, California's water system planning model. It compares simulated flows, reservoir storage and water deliveries under three climate sets.

| Climate set | Weather record | Water years |
| --- | --- | --- |
| Historical_Unsplit | Historical weather with the temperature trend retained | 1922-2018 |
| Product A | Historical weather with the temperature trend removed | 1922-2018 |
| Product B | Synthetic weather sequences resampled from 1948-2018 | 1,000 years in ten consecutive 100-year blocks |

## Project status

Version 1.1 is under technical review. The studies use the 2023 Delivery Capability Report baseline, SAC-SMA for rim inflows and the 2025 report's evapotranspiration method. The [Verona closure term issue](https://github.com/CentralValleyModeling/calsim3-stochastic-input-generation/issues/135) must be resolved before release.

See the [v1.0 pre-release](https://github.com/CentralValleyModeling/calsim3-stochastic-input-generation/releases/tag/v1.0), [changelog](CHANGELOG.md) and [open issues](https://github.com/CentralValleyModeling/calsim3-stochastic-input-generation/issues).

## Getting started

1. [Set up the software and data](SETUP.md).
2. [Generate and validate Historical_Unsplit and Product A](Product_A_Validation_Manifest.md). Historical_Unsplit provides the starting state for Product B.
3. [Generate Product B and run the ten CalSim 3 studies](Product_B_Production_Manifest.md).

For the methods and results, see the [draft report source](report/) and [PDF build instructions](SETUP.md#build-the-report).
