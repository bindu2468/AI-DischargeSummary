# =============================================================================
#  Filename: test_chart.py
#
#  Short Description: Checks on the source-adapter boundary. These pass from
#                     the start: chart.py is already built.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Chart-loading checks; run with uv run pytest tests/test_chart.py."""

import json
from pathlib import Path

import pytest

from discharge.chart import (
    Chart,
    ChartFormatError,
    ChartReader,
    MedEvent,
    MedEvents,
    MedOrder,
    MedOrders,
)


def test_brennan_loads_and_normalizes(*, brennan: Chart) -> None:
    assert brennan.patient_id == "RB-1042"
    assert brennan.home_meds[0] == MedOrder(
        name="furosemide", dose="20 mg", route="PO", freq="daily"
    )
    assert ChartReader(chart=brennan).note_ids() == {"N1", "N2", "N3", "N4"}
    assert "ceftriaxone" in ChartReader(chart=brennan).all_med_names()


def test_order_describe_and_signature() -> None:
    order = MedOrder(name="furosemide", dose="40 mg", route="PO", freq="daily")
    assert MedOrders(order=order).describe() == "40 mg PO daily"
    assert MedOrders(order=order).signature() == ("40 mg", "PO", "daily")


def test_stop_event_carries_no_order() -> None:
    event = MedEvent(id="E1", ts="2026-11-02T08:00", action="stop", name="x", reason="r")
    with pytest.raises(ChartFormatError):
        MedEvents(event=event).as_order()


def test_missing_file_raises(*, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        ChartReader.load(path=tmp_path / "absent.json")


@pytest.mark.parametrize("drop", ["patient", "notes", "follow_up"])
def test_missing_section_is_a_format_error(*, data_dir: Path, tmp_path: Path, drop: str) -> None:
    raw = json.loads((data_dir / "brennan.json").read_text())
    del raw[drop]
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps(raw))
    with pytest.raises(ChartFormatError):
        ChartReader.load(path=broken)


def test_discharge_before_admission_is_a_format_error(*, data_dir: Path, tmp_path: Path) -> None:
    raw = json.loads((data_dir / "brennan.json").read_text())
    raw["encounter"]["discharged"] = "2000-01-01T00:00"
    broken = tmp_path / "backwards.json"
    broken.write_text(json.dumps(raw))
    with pytest.raises(ChartFormatError):
        ChartReader.load(path=broken)
