# =============================================================================
#  Filename: medrec.py
#
#  Short Description: Medication reconciliation. Computes the discharge medication
#                     list deterministically from the orders (Task 1).
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Medication reconciliation: the part of the summary we do NOT let an LLM write.

Every line of the discharge medication list must be traceable to an order event,
so it is computed deterministically from the chart and never generated.
"""

from dataclasses import dataclass
from enum import StrEnum

from discharge.chart import Chart, MedEvent, MedEvents, MedOrder, MedOrders


class UnknownActionError(ValueError):
    """An order event carries an action this module does not understand."""


class Status(StrEnum):
    """Where a medication stands at discharge."""

    NEW = "NEW"  # not a home med; active at discharge
    CHANGED = "CHANGED"  # home med; active at discharge with another dose, route or frequency
    CONTINUED = "CONTINUED"  # home med; active at discharge exactly as before
    HELD = "HELD"  # home med; on hold at discharge (a clinician decides later)
    STOPPED = "STOPPED"  # home med; stopped and not on hold

    def is_taking(self) -> bool:
        """Return True when the patient leaves the hospital taking this medication."""
        return self in (Status.NEW, Status.CHANGED, Status.CONTINUED)


@dataclass(frozen=True, kw_only=True)
class MedLine:
    """One line of the discharge medication list.

    Attributes:
        name: Generic drug name.
        status: Where the medication stands at discharge.
        order: The order at discharge; None exactly when the patient is not taking it.
        note: For CHANGED lines, "was <old dose route freq>"; otherwise empty.

    Raises:
        ValueError: The order is missing for a med being taken, or present for one that is not.
    """

    name: str
    status: Status
    order: MedOrder | None
    note: str = ""

    def __post_init__(self) -> None:
        """Enforce the invariant: an order exactly when the patient is taking the med."""
        if self.status.is_taking() and self.order is None:
            raise ValueError(f"{self.name}: a {self.status} line needs an order")
        if not self.status.is_taking() and self.order is not None:
            raise ValueError(f"{self.name}: a {self.status} line carries no order")


class Reconciler:
    """Compute the discharge medication list from one chart. Never an LLM."""

    def __init__(self, *, chart: Chart) -> None:
        """Hold the chart this utility reconciles.

        Args:
            chart: The normalized chart.
        """
        self.chart = chart

    def active_at_discharge(self) -> tuple[dict[str, MedOrder], set[str]]:
        """Replay the order events and return (active orders by name, names on hold).

        Replay rules:
          1. Start from the home meds: every home med is active at admission.
          2. Process self.chart.med_events in time order. Sort by (ts, id); the JSON
             is NOT guaranteed to be in order.
          3. Ignore any event whose ts is later than self.chart.discharged.
          4. "start" or "change": MedEvents(event=event).as_order() becomes the
             active order for that name, and the name is no longer on hold.
          5. "stop": the name is no longer active and no longer on hold.
          6. "hold": the name is no longer active, and it IS on hold.
          7. Any other action: raise UnknownActionError.

        Keep nesting to two levels: a small helper that applies one event keeps
        the loop flat.

        Returns:
            The active orders keyed by drug name, and the set of names on hold.

        Raises:
            UnknownActionError: An event at or before discharge has an unknown action.
        """
        active = {order.name: order for order in self.chart.home_meds}
        held: set[str] = set()
        for event in sorted(self.chart.med_events, key=lambda event: (event.ts, event.id)):
            if event.ts > self.chart.discharged:
                break
            self._apply_event(event=event, active=active, held=held)
        return active, held

    @staticmethod
    def _apply_event(*, event: MedEvent, active: dict[str, MedOrder], held: set[str]) -> None:
        """Apply one order event to the active orders and holds."""
        name = event.name
        if event.action in ("start", "change"):
            active[name] = MedEvents(event=event).as_order()
            held.discard(name)
        elif event.action == "stop":
            active.pop(name, None)
            held.discard(name)
        elif event.action == "hold":
            active.pop(name, None)
            held.add(name)
        else:
            raise UnknownActionError(f"event {event.id} has unknown action {event.action!r}")

    def reconcile(self) -> list[MedLine]:
        """Turn the replayed state into the discharge medication list.

        Reconciliation rules:
          * For each home med, in self.chart order:
              same MedOrders(order=home).signature() as the active order -> CONTINUED
              a different signature -> CHANGED,
              note "was <MedOrders(order=home).describe()>"
              not active but on hold -> HELD (order None)
              otherwise -> STOPPED (order None)
          * Then every active med that is not a home med -> NEW, sorted by name.
          * An inpatient-only med that was started and stopped does not appear at all.

        Returns:
            Home meds first, in chart order; then new meds, alphabetically.
        """
        active, held = self.active_at_discharge()
        lines: list[MedLine] = []
        home_names = {order.name for order in self.chart.home_meds}
        for home in self.chart.home_meds:
            name = home.name
            order = active.get(name)
            note = ""
            if order is None:
                status = Status.HELD if name in held else Status.STOPPED
            elif MedOrders(order=home).signature() == MedOrders(order=order).signature():
                status = Status.CONTINUED
            else:
                status = Status.CHANGED
                note = f"was {MedOrders(order=home).describe()}"
            lines.append(MedLine(name=name, status=status, order=order, note=note))

        for name in sorted(active.keys() - home_names):
            lines.append(MedLine(name=name, status=Status.NEW, order=active[name]))
        return lines
