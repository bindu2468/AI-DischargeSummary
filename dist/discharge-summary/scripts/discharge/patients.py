# =============================================================================
#  Filename: patients.py
#
#  Short Description: Find a patient's chart by a spoken or misspelled name, and
#                     insist on confirmation before anything is fetched.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Find a patient by name, the way a physician would say it in a hurry.

"Let's get ready to discharge Brendon" names nobody on the ward: the patient is
Harold Brennan. A wrong-patient error is among the oldest in hospital medicine,
so the search never decides on its own. It returns candidates with scores, and
the caller must confirm the patient by full name and ID before fetching a chart.
"""

import difflib
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, kw_only=True)
class PatientMatch:
    """One candidate for a name the user said.

    Attributes:
        patient_id: The chart's patient ID, e.g. "RB-1042".
        name: Full name as the chart records it.
        age: Age in years.
        sex: "M" or "F".
        admitted: Admission timestamp.
        reason: Presenting complaint.
        score: Similarity to the spoken name, 0 to 1.
        exact: True when every word said matches a word of the name exactly.
    """

    patient_id: str
    name: str
    age: int
    sex: str
    admitted: str
    reason: str
    score: float
    exact: bool


class PatientIndex:
    """The charts on one (synthetic) ward, searchable by name."""

    threshold = 0.6

    def __init__(self, *, charts_dir: Path) -> None:
        """Index every chart file in a directory.

        Args:
            charts_dir: Directory of chart JSON files.

        Raises:
            FileNotFoundError: The directory does not exist.
        """
        if not charts_dir.is_dir():
            raise FileNotFoundError(f"no chart directory at {charts_dir}")
        self.charts_dir = charts_dir
        self._raw: dict[str, tuple[Path, dict[str, str | int]]] = {}
        for path in sorted(charts_dir.glob("*.json")):
            self._index_file(path=path)

    def _index_file(self, *, path: Path) -> None:
        """Add one chart file to the index; files without a patient block are skipped."""
        raw = json.loads(path.read_text())
        if "patient" not in raw or "encounter" not in raw:
            return
        patient, encounter = raw["patient"], raw["encounter"]
        self._raw[patient["id"]] = (
            path,
            {
                "name": patient["name"],
                "age": patient["age"],
                "sex": patient["sex"],
                "admitted": encounter["admitted"],
                "reason": encounter["reason"],
            },
        )

    @staticmethod
    def _score(*, spoken: str, name: str) -> tuple[float, bool]:
        """Score a spoken name against a chart name, word by word."""
        said = spoken.lower().split()
        words = name.lower().split()
        if not said:
            return 0.0, False
        best = [
            max(difflib.SequenceMatcher(None, word, candidate).ratio() for candidate in words)
            for word in said
        ]
        whole = difflib.SequenceMatcher(None, spoken.lower(), name.lower()).ratio()
        return max(sum(best) / len(best), whole), all(word in words for word in said)

    def search(self, *, name: str) -> list[PatientMatch]:
        """Return the patients whose name resembles what was said, best first.

        Args:
            name: The name as the user said or typed it.

        Returns:
            Candidates scoring at least the threshold, highest score first.
        """
        matches: list[PatientMatch] = []
        for patient_id, (_, facts) in self._raw.items():
            score, exact = self._score(spoken=name, name=str(facts["name"]))
            if score < self.threshold:
                continue
            matches.append(
                PatientMatch(
                    patient_id=patient_id,
                    name=str(facts["name"]),
                    age=int(facts["age"]),
                    sex=str(facts["sex"]),
                    admitted=str(facts["admitted"]),
                    reason=str(facts["reason"]),
                    score=round(score, 2),
                    exact=exact,
                )
            )
        return sorted(matches, key=lambda m: (-m.score, m.patient_id))

    def path_for(self, *, patient_id: str) -> Path:
        """Return the chart file of one patient.

        Args:
            patient_id: The patient ID, exactly as the chart records it.

        Returns:
            The chart file.

        Raises:
            KeyError: No chart on this ward has that ID.
        """
        if patient_id not in self._raw:
            raise KeyError(f"no chart for patient {patient_id!r}")
        return self._raw[patient_id][0]
