import csv
import subprocess
import sys
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

GENERATOR = Path(__file__).resolve().parents[1] / "generate_telemetry.py"


def run_generator(output, *options):
    subprocess.run(
        [sys.executable, str(GENERATOR), "--output", str(output), *options],
        check=True,
    )


@pytest.fixture(scope="module")
def telemetry_file(tmp_path_factory):
    output = tmp_path_factory.mktemp("telemetry") / "first.csv"
    run_generator(output)
    return output


@pytest.fixture(scope="module")
def rows(telemetry_file):
    with telemetry_file.open(encoding="utf-8", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def test_csv_has_4800_data_rows(rows):
    assert len(rows) == 4_800


def test_devices_share_48_unique_hourly_utc_readings(rows):
    timestamps_by_device = defaultdict(list)
    for row in rows:
        timestamp = datetime.fromisoformat(row["UTC timestamp"])
        assert timestamp.utcoffset() == timedelta(0)
        timestamps_by_device[row["Device ID"]].append(timestamp)

    assert len(timestamps_by_device) == 100
    start = datetime(2026, 1, 1, tzinfo=UTC)
    expected_timestamps = [start + timedelta(hours=hour) for hour in range(48)]
    for timestamps in timestamps_by_device.values():
        assert len(timestamps) == len(set(timestamps)) == 48
        assert sorted(timestamps) == expected_timestamps


def test_each_firmware_has_50_devices(rows):
    devices_by_firmware = defaultdict(set)
    for row in rows:
        devices_by_firmware[row["Firmware version"]].add(row["Device ID"])

    assert {version: len(devices) for version, devices in devices_by_firmware.items()} == {
        "sim-1.0": 50,
        "sim-1.1": 50,
    }
    assert devices_by_firmware["sim-1.0"].isdisjoint(devices_by_firmware["sim-1.1"])


def test_state_of_charge_stays_between_zero_and_100_percent(rows):
    assert all(0 <= float(row["Battery state of charge (%)"]) <= 100 for row in rows)


def test_two_runs_with_the_same_seed_produce_identical_csvs(telemetry_file, tmp_path):
    second_output = tmp_path / "second.csv"
    run_generator(second_output, "--seed", "42")
    assert telemetry_file.read_bytes() == second_output.read_bytes()
