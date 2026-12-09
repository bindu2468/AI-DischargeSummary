# =============================================================================
#  Filename: safety.py
#
#  Short Description: Second verifier layer. Dose-range and interaction checks on
#                     the medication list (optional Task 3).
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Second verifier layer: dose-range and interaction checks on the medication list.

Deterministic and cheap, so it runs on every draft. Its recall is essentially one on
the drugs and pairs in the reference and zero on everything else, so a drug missing
from the reference is reported as NOT_CHECKED, never silently passed.
"""

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import ClassVar, Self, TypedDict

from discharge.chart import MedOrders
from discharge.medrec import MedLine, Status


class ReferenceFormatError(ValueError):
    """The drug-reference file is missing a section."""


class FlagKind(StrEnum):
    """What the safety layer can report."""

    DOSE_ABOVE_MAX = "DOSE_ABOVE_MAX"  # daily total exceeds the reference maximum
    INTERACTION = "INTERACTION"  # both drugs taken at discharge
    INTERACTION_ON_RESTART = "INTERACTION_ON_RESTART"  # one taken, the other HELD
    NOT_CHECKED = "NOT_CHECKED"  # drug, route, unit or frequency not in the reference


class DrugEntry(TypedDict):
    """One drug in the reference: its dose unit and maximum daily dose by route."""

    unit: str
    max_daily: dict[str, float]


class InteractionRule(TypedDict):
    """One interacting pair and the concern a clinician should be told."""

    pair: list[str]
    severity: str
    concern: str


@dataclass(frozen=True, kw_only=True)
class SafetyFlag:
    """One finding of the safety layer, for the physician to resolve before signing."""

    kind: FlagKind
    drugs: tuple[str, ...]
    detail: str


@dataclass(frozen=True, kw_only=True)
class DrugReference:
    """The (illustrative) drug knowledge the checks run against."""

    drugs: dict[str, DrugEntry]
    interactions: list[InteractionRule]
    frequency_per_day: dict[str, int]


class DrugSafety:
    """Dose and interaction checks around one drug reference."""

    _dose: ClassVar[re.Pattern[str]] = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([A-Za-z]+)\s*$")

    def __init__(self, *, reference: DrugReference) -> None:
        """Hold the reference these checks run against.

        Args:
            reference: The drug knowledge.
        """
        self.reference = reference

    @classmethod
    def load(cls, *, path: str | Path) -> Self:
        """Read the drug-reference JSON file and wrap it.

        Args:
            path: Location of the reference file.

        Returns:
            The checks, holding the reference they read.

        Raises:
            FileNotFoundError: There is no file at path.
            ReferenceFormatError: A required section is missing.
        """
        reference_path = Path(path)
        if not reference_path.is_file():
            raise FileNotFoundError(f"no drug reference at {reference_path}")
        raw = json.loads(reference_path.read_text())
        missing = {"drugs", "interactions", "frequency_per_day"} - set(raw)
        if missing:
            raise ReferenceFormatError(f"{reference_path.name}: missing {sorted(missing)}")
        reference = DrugReference(
            drugs=raw["drugs"],
            interactions=raw["interactions"],
            frequency_per_day=raw["frequency_per_day"],
        )
        return cls(reference=reference)

    @classmethod
    def parse_dose(cls, *, dose: str) -> tuple[float, str] | None:
        """Parse a dose such as "40 mg" into (40.0, "mg").

        Args:
            dose: The dose as written on the order.

        Returns:
            Amount and unit, or None when the dose is not a plain "<number> <unit>".
        """
        match = cls._dose.match(dose)
        if match is None:
            return None
        return float(match.group(1)), match.group(2)

    def _check_dose(self, *, line: MedLine) -> list[SafetyFlag]:
        """Check one active medication against the drug reference."""
        order = line.order
        assert order is not None

        drug = self.reference.drugs.get(line.name)
        parsed = self.parse_dose(dose=order.dose)
        frequency = self.reference.frequency_per_day.get(order.freq)

        if (
            drug is None
            or parsed is None
            or frequency is None
            or order.route not in drug["max_daily"]
            or parsed[1] != drug["unit"]
        ):
            return [
                SafetyFlag(
                    kind=FlagKind.NOT_CHECKED,
                    drugs=(line.name,),
                    detail=MedOrders(order=order).describe(),
                )
            ]

        amount, unit = parsed
        daily = amount * frequency
        limit = drug["max_daily"][order.route]
        if daily > limit:
                return [
                    SafetyFlag(
                        kind=FlagKind.DOSE_ABOVE_MAX,
                        drugs=(line.name,),
                        detail=f"{daily:g} {unit}/day > max {limit:g}",
                    )]
        return []

    def check_medications(self, *, med_list: list[MedLine]) -> list[SafetyFlag]:
        """Check doses and interactions on the discharge medication list.

        OPTIONAL Task 3 (stretch). Rules, all of them tested:

        Pass 1, for each line the patient is taking at discharge (status.is_taking()),
        in med_list order:
          * NOT_CHECKED, drugs=(name,), detail=MedOrders(order=line.order).describe(),
            and skip this line, if ANY of: the name is not in self.reference.drugs;
            DrugSafety.parse_dose() returns None; the frequency is not in
            self.reference.frequency_per_day; the route has no entry in max_daily;
            the dose unit differs from the drug's "unit".
          * Otherwise daily = amount * self.reference.frequency_per_day[freq].
            If daily > max_daily[route]: DOSE_ABOVE_MAX, drugs=(name,),
            detail=f"{daily:g} {unit}/day > max {limit:g}".
        Pass 2, for each rule in self.reference.interactions, in file order, pair (a, b):
          * both taking -> INTERACTION, drugs=(a, b), detail=rule["concern"]
          * one taking and the other HELD -> INTERACTION_ON_RESTART, same drugs and detail

        Keep nesting to two levels: a helper that checks one line's dose keeps pass 1 flat.

        Args:
            med_list: The reconciled medication list.

        Returns:
            Pass-1 flags in med_list order, then pass-2 flags in rule order.
        """
        #raise NotImplementedError("TODO: optional task 3")

        flags: list[SafetyFlag] = []

        for line in med_list:
            if not line.status.is_taking():
                continue
            flags.extend(self._check_dose(line=line))

        # Pass 2: Interaction verification
        taking = {
            line.name
            for line in med_list
            if line.status.is_taking()
        }

        held = {
            line.name
            for line in med_list
            if line.status == Status.HELD
        }

        for rule in self.reference.interactions:
            a, b = rule["pair"]

            if a in taking and b in taking:
                flags.append(
                    SafetyFlag(
                        kind=FlagKind.INTERACTION,
                        drugs=(a, b),
                        detail=rule["concern"],
                    )
                )

            elif (a in taking and b in held) or (
                b in taking and a in held
            ):
                flags.append(
                    SafetyFlag(
                        kind=FlagKind.INTERACTION_ON_RESTART,
                        drugs=(a, b),
                        detail=rule["concern"],
                    )
                )

        return flags
