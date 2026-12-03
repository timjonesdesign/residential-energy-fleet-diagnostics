"""Detect potential thermal derating incidents in hourly telemetry."""

import argparse
from datetime import timedelta
from pathlib import Path

import pandas as pd

DEVICE = "Device ID"
TIMESTAMP = "UTC timestamp"
TEMPERATURE = "Inverter temperature (°C)"
COMMAND = "Commanded discharge power (kW)"
MEASURED = "Measured AC discharge power (kW)"
SHORTFALL_KW = "Discharge shortfall (kW)"
SHORTFALL_PCT = "Discharge shortfall (%)"

MIN_COMMAND_KW = 0.5
MIN_TEMPERATURE_C = 45.0
MIN_SHORTFALL_PCT = 25.0
MIN_CONSECUTIVE_READINGS = 3
READING_INTERVAL = timedelta(hours=1)


def load_telemetry(path: Path) -> pd.DataFrame:
    telemetry = pd.read_csv(path, dtype={DEVICE: "string"})
    telemetry[TIMESTAMP] = pd.to_datetime(telemetry[TIMESTAMP], utc=True)
    command = telemetry[COMMAND]
    telemetry[SHORTFALL_KW] = command - telemetry[MEASURED]
    telemetry[SHORTFALL_PCT] = 100 * telemetry[SHORTFALL_KW] / command.where(command > 0)
    return telemetry


def detect_incidents(telemetry: pd.DataFrame) -> pd.DataFrame:
    ordered = telemetry.sort_values([DEVICE, TIMESTAMP])
    # Round off floating-point error when comparing to the inclusive percentage threshold.
    qualifies = (
        ordered[COMMAND].ge(MIN_COMMAND_KW)
        & ordered[TEMPERATURE].ge(MIN_TEMPERATURE_C)
        & ordered[SHORTFALL_PCT].round(12).ge(MIN_SHORTFALL_PCT)
    )
    gap = ordered.groupby(DEVICE)[TIMESTAMP].diff().ne(READING_INTERVAL)
    streak = (gap | ~qualifies).cumsum()
    incidents = ordered.loc[qualifies].groupby([DEVICE, streak[qualifies]]).agg(
        start_utc=(TIMESTAMP, "first"),
        end_utc=(TIMESTAMP, "last"),
        reading_count=(TIMESTAMP, "size"),
        total_shortfall_kw=(SHORTFALL_KW, "sum"),
    )
    incidents["energy_shortfall_kwh"] = incidents["total_shortfall_kw"] * (
        READING_INTERVAL / timedelta(hours=1)
    )
    return (
        incidents.loc[
            incidents["reading_count"].ge(MIN_CONSECUTIVE_READINGS),
            ["start_utc", "end_utc", "energy_shortfall_kwh"],
        ]
        .droplevel(1)
        .reset_index()
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="path to the telemetry CSV")
    args = parser.parse_args()
    incidents = detect_incidents(load_telemetry(args.csv))

    print(f"Potential thermal derating incidents in {args.csv}: {len(incidents)}")
    for device, start, end, energy_kwh in incidents.itertuples(index=False, name=None):
        print(f"{device} | {start.isoformat()} to {end.isoformat()} | {energy_kwh:.2f} kWh")


if __name__ == "__main__":
    main()
