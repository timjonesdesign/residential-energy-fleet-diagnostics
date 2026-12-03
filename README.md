# Residential Energy Fleet Diagnostics

This project generates synthetic telemetry for 100 fictional residential
battery devices and detects sustained inverter underdelivery.

[Read the thermal derating case study](docs/thermal-derating-case-study.md)

## Run the project

Open a terminal in the project folder. Use Python 3.13.7 to run these
commands, one line at a time:

```sh
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python generate_telemetry.py
./.venv/bin/python generate_telemetry.py --thermal-derating
./.venv/bin/python detect_thermal_derating.py data/synthetic_telemetry.csv
./.venv/bin/python detect_thermal_derating.py data/thermal_derating_telemetry.csv
./.venv/bin/python -m pytest -q
```

The healthy dataset should produce **0 incidents**. The fault dataset
should produce **1 incident** for `device-001`, with an estimated
**1.50 kWh** energy shortfall.

The generator writes `data/synthetic_telemetry.csv` with 4,800 data rows. Each device has one row per hour from January 1, 2026 at 00:00 UTC through January 2 at 23:00 UTC. The device ID and timestamp together identify a row. A device appears in many hours, and an hour contains readings from many devices.

The default random seed is `42`. A seed puts the random number generator at the same starting point, so rerunning the script with the same seed produces the same CSV bytes. Use `--seed` to choose another seed and `--output` to set the CSV path.

## Simulation assumptions

- The fictional firmware versions `sim-1.0` and `sim-1.1` each have 50 devices and use the same simulation model.
- Every battery has 10 kWh of usable capacity, starts between 50% and 95% charged, and only discharges during the simulation. The UTC timestamp marks the start of the hour. The state of charge reflects the end of that hour.
- At 17:00, 18:00 and 19:00 UTC each day, every device receives a discharge command of 0.5, 1.0 or 1.5 kW. A zero command means the device was asked to stay idle. Zero measured AC discharge means no AC power was delivered, either because the device was idle or because the battery was empty. Very small values can also round to zero in the CSV.
- Measured AC power is randomized between 90% and 100% of the command, capped by the available battery energy at a fixed 95% conversion efficiency. Inverter temperature starts from a 25°C baseline and varies with AC output and small random fluctuations.
- kW measures how fast energy is delivered. kWh measures how much energy is delivered or stored. An average output of 1 kW for one hour delivers 1 kWh on the AC side. The battery uses a little more energy because of conversion losses.

## Thermal derating scenario and detection

The `--thermal-derating` flag writes a separate `data/thermal_derating_telemetry.csv` with the same columns as the healthy baseline. One fictional inverter gets a temperature baseline of 50°C plus the usual random fluctuation and delivers at most half the commanded power for three discharge hours. The simulation updates the battery state of charge using the reduced delivery. The expected device and incident window are asserted in the tests. The detector takes only the telemetry CSV as input.

Pandas calculates the shortfall in kW as commanded power minus measured AC power. For a positive command, it divides that difference by the command and multiplies by 100 to get the shortfall percentage. The percentage is undefined at zero command.

The detector sorts readings by UTC time within each device. A potential incident is a streak of at least three hourly readings with a command of at least 0.5 kW, inverter temperature of at least 45°C, and shortfall of at least 25%. A missing hour or a reading below any threshold breaks the streak. These thresholds are simulation assumptions.

The start and end are the first and last qualifying reading timestamps in UTC. Since each timestamp marks the beginning of a one-hour interval, the estimate includes the full hour represented by the end reading. Estimated AC energy shortfall is the sum of each qualifying hour's shortfall in kW multiplied by one hour.
