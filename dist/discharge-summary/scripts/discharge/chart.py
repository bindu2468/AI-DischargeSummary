# =============================================================================
#  Filename: chart.py
#
#  Short Description: The source-adapter boundary. Reads a chart and returns the
#                     one normalized Chart that everything downstream sees.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""The source-adapter boundary: everything downstream sees only a normalized Chart.

In a real hospital this module would hide the hard part: two EMR vendors after a
merger, FHIR resources that differ by site, missing fields, late-arriving notes,
slow or failing calls. Here it reads a synthetic JSON file, but the contract is the
same: ChartReader.load in, one normalized Chart out, and nothing past this line ever
talks to an EMR directly.

All patient data in this kit is invented. Never put real patient data into it.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ChartFormatError(ValueError):
    """A chart file is missing a field, or carries one that makes no sense."""


@dataclass(frozen=True, kw_only=True)
class MedOrder:
    """One medication as it is (or was) being taken.

    Attributes:
        name: Generic drug name, lower case, e.g. "furosemide".
        dose: Amount and unit as written on the order, e.g. "40 mg".
        route: Route of administration, e.g. "PO" or "IV".
        freq: Frequency as written on the order, e.g. "daily" or "BID".
    """

    name: str
    dose: str
    route: str
    freq: str


class MedOrders:
    """Read one medication order: its signature, and how a clinician would say it."""

    def __init__(self, *, order: MedOrder) -> None:
        """Hold the order this utility reads.

        Args:
            order: The medication order.
        """
        self.order = order

    def signature(self) -> tuple[str, str, str]:
        """Return dose, route and frequency: what must match for a med to count as unchanged."""
        order = self.order
        return (order.dose, order.route, order.freq)

    def describe(self) -> str:
        """Return the order as a clinician would read it, e.g. "40 mg PO daily"."""
        order = self.order
        return f"{order.dose} {order.route} {order.freq}"


@dataclass(frozen=True, kw_only=True)
class MedEvent:
    """An inpatient order event.

    Attributes:
        id: Event id, e.g. "E3"; breaks ties between events with the same timestamp.
        ts: ISO timestamp, so events sort correctly as text.
        action: One of "start", "change", "stop" or "hold".
        name: Generic drug name.
        reason: Why the order was written, as the clinician recorded it.
        dose: New dose; present for "start" and "change" only.
        route: New route; present for "start" and "change" only.
        freq: New frequency; present for "start" and "change" only.
    """

    id: str
    ts: str
    action: str
    name: str
    reason: str
    dose: str | None = None
    route: str | None = None
    freq: str | None = None


class MedEvents:
    """Turn one order event into the medication order it puts in place."""

    def __init__(self, *, event: MedEvent) -> None:
        """Hold the event this utility reads.

        Args:
            event: The order event.
        """
        self.event = event

    def as_order(self) -> MedOrder:
        """Return the order this event puts in place.

        Returns:
            The dose, route and frequency this event starts or changes.

        Raises:
            ChartFormatError: The event carries no dose, route or frequency.
        """
        event = self.event
        if event.dose is None or event.route is None or event.freq is None:
            raise ChartFormatError(f"event {event.id} ({event.action}) carries no full order")
        return MedOrder(name=event.name, dose=event.dose, route=event.route, freq=event.freq)


@dataclass(frozen=True, kw_only=True)
class Note:
    """A clinical note, the only thing the narrative may cite."""

    id: str
    ts: str
    author: str
    text: str


@dataclass(frozen=True, kw_only=True)
class FollowUp:
    """A follow-up appointment, copied into the summary from structured data."""

    with_: str
    within_days: int
    purpose: str


@dataclass(frozen=True, kw_only=True)
class Chart:
    """One hospital encounter, normalized, whatever EMR it came from."""

    patient_id: str
    patient_name: str
    age: int
    sex: str
    admitted: str
    discharged: str
    reason: str
    home_meds: tuple[MedOrder, ...]
    med_events: tuple[MedEvent, ...]
    notes: tuple[Note, ...]
    follow_up: tuple[FollowUp, ...]


class ChartReader:
    """Load a chart file, and answer questions about one normalized chart."""

    def __init__(self, *, chart: Chart) -> None:
        """Hold the chart this utility reads.

        Args:
            chart: The normalized chart.
        """
        self.chart = chart

    def note_ids(self) -> set[str]:
        """Return the ids of every note in the chart."""
        return {n.id for n in self.chart.notes}

    def all_med_names(self) -> set[str]:
        """Return every medication name that appears anywhere in the chart."""
        chart = self.chart
        return {m.name for m in chart.home_meds} | {e.name for e in chart.med_events}

    @staticmethod
    def _from_raw(*, raw: dict[str, Any]) -> Chart:
        """Map the synthetic JSON layout onto a Chart. KeyError means a field is missing."""
        patient, encounter = raw["patient"], raw["encounter"]
        return Chart(
            patient_id=patient["id"],
            patient_name=patient["name"],
            age=patient["age"],
            sex=patient["sex"],
            admitted=encounter["admitted"],
            discharged=encounter["discharged"],
            reason=encounter["reason"],
            home_meds=tuple(MedOrder(**m) for m in raw["home_meds"]),
            med_events=tuple(MedEvent(**e) for e in raw["med_events"]),
            notes=tuple(Note(**n) for n in raw["notes"]),
            follow_up=tuple(
                FollowUp(with_=f["with"], within_days=f["within_days"], purpose=f["purpose"])
                for f in raw["follow_up"]
            ),
        )

    @staticmethod
    def load(*, path: str | Path) -> Chart:
        """Read a chart JSON file and normalize it.

        Args:
            path: Location of the chart file.

        Returns:
            The normalized chart.

        Raises:
            FileNotFoundError: There is no file at path.
            ChartFormatError: A field is missing, or discharge precedes admission.
        """
        chart_path = Path(path)
        if not chart_path.is_file():
            raise FileNotFoundError(f"no chart file at {chart_path}")
        raw = json.loads(chart_path.read_text())
        try:
            chart = ChartReader._from_raw(raw=raw)
        except (KeyError, TypeError) as error:
            raise ChartFormatError(f"{chart_path.name}: malformed chart ({error})") from error
        if chart.discharged < chart.admitted:
            raise ChartFormatError(f"{chart_path.name}: discharged before admitted")
        return chart
