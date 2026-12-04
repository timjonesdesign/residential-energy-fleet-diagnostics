# Inverter underdelivery in a simulated residential energy fleet

I built a Python and Pandas detector to find sustained inverter
underdelivery in a synthetic fleet of 100 residential battery devices.
Each scenario contains 4,800 hourly readings.

## Detection and impact

I flagged a device after three consecutive hourly readings with at
least 0.50 kW commanded, at least 45°C inverter temperature, and at
least 25% power shortfall. These are simulation thresholds.

The healthy dataset produced zero alerts. The injected-fault dataset
produced one alert, for device-001.

| UTC reading, 1 Jan 2026 | Inverter temperature | Commanded | Measured | Energy shortfall |
|---|---:|---:|---:|---:|
| 17:00 | 50.51°C | 1.50 kW | 0.75 kW | 0.75 kWh |
| 18:00 | 50.82°C | 1.00 kW | 0.50 kW | 0.50 kWh |
| 19:00 | 51.09°C | 0.50 kW | 0.25 kW | 0.25 kWh |

I calculated the shortfall by multiplying each power difference by its
one-hour interval and summing the results. The device delivered 1.50 kWh
of the 3.00 kWh requested, leaving a 1.50 kWh shortfall.

## Recovery and interpretation

At the next commanded discharge, on 2 Jan at 17:00 UTC, the inverter
delivered 0.48 kW against a 0.50 kW command at 25.74°C. That was 96%
of requested power and matched the healthy baseline under the same
command at the same timestamp. Recovery was visible by that reading.
The exact recovery time falls between observed discharge intervals.

Battery charge remained above 62% during the incident, making an empty
battery an unlikely explanation. The readings support a thermal
derating hypothesis. On a real device, I would check for a thermal-limit
status or protection event coinciding with the power drop.

## Firmware comparison

I counted each device once per scenario. Eligibility required at least
three consecutive hourly readings with commands of 0.5 kW or more.
Percent flagged uses eligible devices as the denominator.

### Healthy baseline

| Firmware | Eligible devices | Unique flagged devices | Percent flagged |
|---|---:|---:|---:|
| `sim-1.0` | 50 | 0 | 0.00% |
| `sim-1.1` | 50 | 0 | 0.00% |

### Injected-fault scenario

| Firmware | Eligible devices | Unique flagged devices | Percent flagged |
|---|---:|---:|---:|
| `sim-1.0` | 50 | 1 | 2.00% |
| `sim-1.1` | 50 | 0 | 0.00% |

A device was eligible if it had at least three consecutive hourly readings
with discharge commands of at least 0.5 kW. Percent flagged is the number
of unique flagged devices divided by the number of eligible devices, shown
as N/A when no devices are eligible.

The single flag came from a fault deliberately injected into one `sim-1.0`
device. The 2.00% result shows that the comparison workflow picked up the
injected fault and cannot establish a firmware reliability difference.

[Reproduce the analysis](../README.md)
