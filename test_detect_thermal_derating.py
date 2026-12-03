import csv
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from detect_thermal_derating import SHORTFALL_KW, SHORTFALL_PCT, detect_incidents, load_telemetry
from generate_telemetry import COLUMNS

GENERATOR = Path(__file__).resolve().parents[1] / "generate_telemetry.py"


@pytest.fixture(scope="module")
def scenarios(tmp_path_factory):
    folder = tmp_path_factory.mktemp("scenarios")
    for options in ([], ["--thermal-derating"]):
        subprocess.run([sys.executable, str(GENERATOR), *options], cwd=folder, check=True)
    return folder / "data"


def test_healthy_baseline_has_no_incidents(scenarios):
    telemetry = load_telemetry(scenarios / "synthetic_telemetry.csv")
    assert detect_incidents(telemetry).empty


def test_scenario_has_exactly_the_expected_incident(scenarios):
    telemetry = load_telemetry(scenarios / "thermal_derating_telemetry.csv")
    incidents = detect_incidents(telemetry)
    assert len(incidents) == 1
    incident = incidents.iloc[0]
    assert incident["Device ID"] == "device-001"
    assert incident["start_utc"] == pd.Timestamp("2026-01-01T17:00:00Z")
    assert incident["end_utc"] == pd.Timestamp("2026-01-01T19:00:00Z")
    assert incident["energy_shortfall_kwh"] == pytest.approx(1.50)


def write_telemetry(path, readings):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(COLUMNS)
        for device, hour, temperature, command, measured in readings:
            timestamp = start + timedelta(hours=hour)
            writer.writerow((device, timestamp.isoformat(), "sim-1.0", 80, temperature, command, measured))
    return load_telemetry(path)


def test_isolated_temperature_spike_does_not_trigger(tmp_path):
    readings = [("device-001", hour, temp, 1.0, 0.5) for hour, temp in enumerate((40, 50, 40))]
    assert detect_incidents(write_telemetry(tmp_path / "spike.csv", readings)).empty


def test_missing_hour_breaks_streak(tmp_path):
    readings = [("device-001", hour, 50, 1.0, 0.5) for hour in (0, 1, 3, 4)]
    assert detect_incidents(write_telemetry(tmp_path / "gap.csv", readings)).empty


@pytest.mark.parametrize(
    ("temperature", "command", "measured"),
    [(50, 0.25, 0.10), (50, 0.0, 0.0), (44, 1.0, 0.50), (50, 1.0, 0.76)],
    ids=["low-command", "zero-command", "low-temperature", "low-shortfall"],
)
def test_below_threshold_reading_breaks_streak(tmp_path, temperature, command, measured):
    readings = [("device-001", hour, 50, 1.0, 0.5) for hour in range(5)]
    readings[2] = ("device-001", 2, temperature, command, measured)
    assert detect_incidents(write_telemetry(tmp_path / "interruption.csv", readings)).empty


def test_shortfall_percentage_is_only_calculated_for_active_discharge(tmp_path):
    readings = [("device-001", 0, 50, 0.0, 0.0), ("device-001", 1, 50, 0.25, 0.10)]
    telemetry = write_telemetry(tmp_path / "shortfall.csv", readings)
    assert telemetry[SHORTFALL_KW].tolist() == pytest.approx([0.0, 0.15])
    assert pd.isna(telemetry.loc[0, SHORTFALL_PCT])
    assert telemetry.loc[1, SHORTFALL_PCT] == pytest.approx(60.0)


def test_inclusive_thresholds_and_unsorted_readings_produce_one_full_streak(tmp_path):
    readings = [
        ("device-001", 3, 45, 0.60, 0.45),
        ("device-002", 4, 45, 0.60, 0.45),
        ("device-001", 1, 45, 0.50, 0.35),
        ("device-002", 5, 45, 0.60, 0.45),
        ("device-001", 0, 45, 0.60, 0.45),
        ("device-001", 2, 45, 0.60, 0.45),
    ]
    incidents = detect_incidents(write_telemetry(tmp_path / "unsorted.csv", readings))
    assert len(incidents) == 1
    incident = incidents.iloc[0]
    assert incident["Device ID"] == "device-001"
    assert incident["start_utc"] == pd.Timestamp("2026-01-01T00:00:00Z")
    assert incident["end_utc"] == pd.Timestamp("2026-01-01T03:00:00Z")
    assert incident["energy_shortfall_kwh"] == pytest.approx(0.60)
