# =============================================================================
#  Filename: test_medrec.py
#
#  Short Description: Task 1 checks: medication reconciliation.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Task 1 checks; run with uv run pytest tests/test_medrec.py."""

from dataclasses import replace

import pytest

from discharge.chart import Chart, MedEvent, MedOrder, MedOrders
from discharge.medrec import MedLine, Reconciler, Status, UnknownActionError


class MedLines:
    """A discharge medication list indexed by drug name."""

    @staticmethod
    def by_name(*, lines: list[MedLine]) -> dict[str, MedLine]:
        """Index a medication list by drug name."""
        return {line.name: line for line in lines}


def test_brennan_statuses(*, brennan: Chart) -> None:
    lines = MedLines.by_name(lines=Reconciler(chart=brennan).reconcile())
    assert {name: line.status for name, line in lines.items()} == {
        "furosemide": Status.CHANGED,
        "lisinopril": Status.HELD,
        "metoprolol succinate": Status.CONTINUED,
        "atorvastatin": Status.CONTINUED,
        "potassium chloride": Status.NEW,
    }


def test_brennan_inpatient_only_antibiotic_is_absent(*, brennan: Chart) -> None:
    names = {line.name for line in Reconciler(chart=brennan).reconcile()}
    assert "ceftriaxone" not in names


def test_brennan_furosemide_lands_on_the_last_order(*, brennan: Chart) -> None:
    line = MedLines.by_name(lines=Reconciler(chart=brennan).reconcile())["furosemide"]
    assert line.order is not None
    assert MedOrders(order=line.order).describe() == "40 mg PO daily"
    assert line.note == "was 20 mg PO daily"


def test_order_of_lines_home_first_then_new(*, brennan: Chart) -> None:
    names = [line.name for line in Reconciler(chart=brennan).reconcile()]
    assert names == [
        "furosemide",
        "lisinopril",
        "metoprolol succinate",
        "atorvastatin",
        "potassium chloride",
    ]


def test_delgado_out_of_order_events_and_hold_then_restart(*, delgado: Chart) -> None:
    # Events in delgado.json are deliberately shuffled; metformin is held, then restarted.
    lines = MedLines.by_name(lines=Reconciler(chart=delgado).reconcile())
    assert lines["metformin"].status is Status.CONTINUED
    assert lines["amlodipine"].status is Status.CONTINUED
    assert lines["cephalexin"].status is Status.NEW
    assert "cefazolin" not in lines


def test_events_after_discharge_are_ignored(*, brennan: Chart) -> None:
    late = MedEvent(
        id="E99",
        ts="2026-11-06T08:00",
        action="stop",
        name="atorvastatin",
        reason="entered after discharge",
    )
    chart = replace(brennan, med_events=(*brennan.med_events, late))
    lines = Reconciler(chart=chart).reconcile()
    assert MedLines.by_name(lines=lines)["atorvastatin"].status is Status.CONTINUED


def test_unknown_action_raises(*, brennan: Chart) -> None:
    bad = MedEvent(
        id="E98",
        ts="2026-11-03T12:00",
        action="pause",
        name="atorvastatin",
        reason="typo in the order system",
    )
    with pytest.raises(UnknownActionError):
        chart = replace(brennan, med_events=(*brennan.med_events, bad))
        Reconciler(chart=chart).reconcile()


@pytest.mark.parametrize(
    ("status", "has_order"),
    [(Status.NEW, False), (Status.CONTINUED, False), (Status.HELD, True), (Status.STOPPED, True)],
)
def test_med_line_refuses_an_order_mismatch(*, status: Status, has_order: bool) -> None:
    # Given to you, not part of task 1: the invariant every line must keep.
    order = MedOrder(name="x", dose="1 mg", route="PO", freq="daily") if has_order else None
    with pytest.raises(ValueError, match="line"):
        MedLine(name="x", status=status, order=order)
