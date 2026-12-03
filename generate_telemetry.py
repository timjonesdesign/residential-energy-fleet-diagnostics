"""Generate synthetic hourly telemetry for a fictional residential fleet."""

import argparse
import csv
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

DEFAULT_SEED = 42
DEFAULT_OUTPUT = Path("data/synthetic_telemetry.csv")
THERMAL_DERATING_OUTPUT = Path("data/thermal_derating_telemetry.csv")
START = datetime(2026, 1, 1, tzinfo=UTC)
HOURS = 48
READING_INTERVAL = timedelta(hours=1)
INTERVAL_HOURS = READING_INTERVAL / timedelta(hours=1)
FIRMWARE_VERSIONS = ("sim-1.0", "sim-1.1")
DEVICES_PER_FIRMWARE = 50
BATTERY_CAPACITY_KWH = 10.0
INVERTER_EFFICIENCY = 0.95
COLUMNS = (
    "Device ID",
    "UTC timestamp",
    "Firmware version",
    "Battery state of charge (%)",
    "Inverter temperature (°C)",
    "Commanded discharge power (kW)",
    "Measured AC discharge power (kW)",
)


def generate_telemetry(output: Path, seed: int = DEFAULT_SEED, *, thermal_derating: bool = False) -> None:
    rng = random.Random(seed)
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.writer(csv_file, lineterminator="\n")
        writer.writerow(COLUMNS)

        for firmware_index, firmware in enumerate(FIRMWARE_VERSIONS):
            for device_number in range(1, DEVICES_PER_FIRMWARE + 1):
                device_id = f"device-{firmware_index * DEVICES_PER_FIRMWARE + device_number:03d}"
                stored_kwh = rng.uniform(0.5, 0.95) * BATTERY_CAPACITY_KWH

                for hour in range(HOURS):
                    timestamp = START + hour * READING_INTERVAL
                    commanded_kw = 0.0
                    if 17 <= timestamp.hour < 20:
                        commanded_kw = rng.choice((0.5, 1.0, 1.5))

                    # The power values are averages over a one-hour interval.
                    measured_kw = min(
                        commanded_kw * rng.uniform(0.9, 1.0),
                        stored_kwh * INVERTER_EFFICIENCY / INTERVAL_HOURS,
                    )
                    temperature_base_c = 25.0 + 5.0 * measured_kw
                    if thermal_derating and device_id == "device-001" and 17 <= hour < 20:
                        measured_kw = min(measured_kw, commanded_kw * 0.5)
                        temperature_base_c = 50.0

                    used_kwh = measured_kw * INTERVAL_HOURS / INVERTER_EFFICIENCY
                    stored_kwh = max(0.0, stored_kwh - used_kwh)
                    charge_pct = 100 * stored_kwh / BATTERY_CAPACITY_KWH
                    temperature_c = temperature_base_c + rng.uniform(-2.0, 2.0)

                    writer.writerow(
                        (
                            device_id,
                            timestamp.isoformat(),
                            firmware,
                            f"{charge_pct:.2f}",
                            f"{temperature_c:.2f}",
                            f"{commanded_kw:.2f}",
                            f"{measured_kw:.2f}",
                        )
                    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write telemetry to this CSV path")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--thermal-derating", action="store_true", help="simulate one hot inverter")
    args = parser.parse_args()
    default_output = THERMAL_DERATING_OUTPUT if args.thermal_derating else DEFAULT_OUTPUT
    output = args.output or default_output
    if args.thermal_derating and output.resolve() == DEFAULT_OUTPUT.resolve():
        parser.error("choose a separate output path for the thermal derating scenario")
    generate_telemetry(output, args.seed, thermal_derating=args.thermal_derating)
    print(f"Wrote {len(FIRMWARE_VERSIONS) * DEVICES_PER_FIRMWARE * HOURS:,} rows to {output}")


if __name__ == "__main__":
    main()
