# =============================================================================
#  Filename: test_safety.py
#
#  Short Description: Optional Task 3 checks: dose-range and interaction flags.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Optional Task 3 checks; run with uv run pytest tests/test_safety.py (needs task 1 done)."""

import json
from pathlib import Path

import pytest

from discharge.chart import Chart, MedOrder
from discharge.medrec import MedLine, Reconciler, Status
from discharge.safety import DrugSafety, FlagKind, ReferenceFormatError


class SampleLine:
    """A medication line built for one safety check."""

    @staticmethod
    def build(*, name: str, status: Status, dose: str = "", freq: str = "daily") -> MedLine:
        """Build a medication line; held and stopped lines carry no order."""
        if not status.is_taking():
            return MedLine(name=name, status=status, order=None)
        order = MedOrder(name=name, dose=dose, route="PO", freq=freq)
        return MedLine(name=name, status=status, order=order)


@pytest.mark.parametrize(
    ("dose", "parsed"),
    [
        ("40 mg", (40.0, "mg")),
        ("1.5 g", (1.5, "g")),
        ("20mEq", (20.0, "mEq")),
        ("one tablet", None),
    ],
)
def test_parse_dose(*, dose: str, parsed: tuple[float, str] | None) -> None:
    # Given to you, not part of task 3: DrugSafety.parse_dose is already written.
    assert DrugSafety.parse_dose(dose=dose) == parsed


def test_brennan_warns_whoever_restarts_lisinopril(
    *, brennan: Chart, reference: DrugSafety
) -> None:
    # Potassium chloride is taken; lisinopril is HELD. Restarting it later risks hyperkalemia.
    flags = reference.check_medications(med_list=Reconciler(chart=brennan).reconcile())
    assert [(f.kind, f.drugs) for f in flags] == [
        (FlagKind.INTERACTION_ON_RESTART, ("lisinopril", "potassium chloride")),
    ]


def test_delgado_is_clean(*, delgado: Chart, reference: DrugSafety) -> None:
    meds = Reconciler(chart=delgado).reconcile()
    assert reference.check_medications(med_list=meds) == []


def test_both_taking_is_an_interaction(*, reference: DrugSafety) -> None:
    lines = [
        SampleLine.build(name="lisinopril", status=Status.CONTINUED, dose="10 mg"),
        SampleLine.build(name="potassium chloride", status=Status.NEW, dose="20 mEq"),
    ]
    flags = reference.check_medications(med_list=lines)
    assert [f.kind for f in flags] == [FlagKind.INTERACTION]


def test_dose_above_max_uses_the_daily_total(*, reference: DrugSafety) -> None:
    # 400 mg BID is 800 mg/day: above the illustrative 600 mg/day ceiling.
    lines = [SampleLine.build(name="furosemide", status=Status.CHANGED, dose="400 mg", freq="BID")]
    flags = reference.check_medications(med_list=lines)
    assert [(f.kind, f.detail) for f in flags] == [
        (FlagKind.DOSE_ABOVE_MAX, "800 mg/day > max 600"),
    ]


@pytest.mark.parametrize(
    ("name", "dose", "freq"),
    [
        ("warfarin", "5 mg", "daily"),  # drug not in the reference
        ("metformin", "1 g", "BID"),  # unit differs from the reference's mg
        ("atorvastatin", "40 mg", "weekly"),  # frequency not in the reference
        ("atorvastatin", "one tablet", "daily"),  # dose does not parse
    ],
)
def test_what_cannot_be_checked_is_reported_never_passed(
    *, reference: DrugSafety, name: str, dose: str, freq: str
) -> None:
    lines = [SampleLine.build(name=name, status=Status.NEW, dose=dose, freq=freq)]
    flags = reference.check_medications(med_list=lines)
    assert [(f.kind, f.drugs) for f in flags] == [(FlagKind.NOT_CHECKED, (name,))]


def test_route_missing_from_the_reference_is_not_checked(*, reference: DrugSafety) -> None:
    order = MedOrder(name="lisinopril", dose="10 mg", route="IV", freq="daily")
    lines = [MedLine(name="lisinopril", status=Status.NEW, order=order)]
    flags = reference.check_medications(med_list=lines)
    assert [f.kind for f in flags] == [FlagKind.NOT_CHECKED]


def test_held_and_stopped_lines_are_not_dose_checked(*, reference: DrugSafety) -> None:
    lines = [
        SampleLine.build(name="furosemide", status=Status.HELD),
        SampleLine.build(name="amlodipine", status=Status.STOPPED),
    ]
    assert reference.check_medications(med_list=lines) == []


def test_reference_missing_a_section_is_refused(*, data_dir: Path, tmp_path: Path) -> None:
    # Given to you, not part of task 3: DrugSafety.load is already written.
    raw = json.loads((data_dir / "drug_reference.json").read_text())
    del raw["interactions"]
    broken = tmp_path / "ref.json"
    broken.write_text(json.dumps(raw))
    with pytest.raises(ReferenceFormatError):
        DrugSafety.load(path=broken)
    with pytest.raises(FileNotFoundError):
        DrugSafety.load(path=tmp_path / "absent.json")
