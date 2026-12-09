# =============================================================================
#  Filename: casefile.py
#
#  Short Description: The case folder a skill's scripts share: one file per step,
#                     an append-only trace, and an audit of that trace.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""The case folder: where the discharge skill's scripts leave their work.

Each script reads what the earlier steps wrote and appends one line to
trace.jsonl. The trace is written by the scripts, not by the agent, so it reads
the same whether Claude Code, Hermes or a person at a terminal ran the steps;
TraceAudit then says whether the steps ran in the order the skill requires.
"""

import hashlib
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from discharge.medrec import MedLine


class CaseFile:
    """One patient's case folder."""

    max_attempts = 3  # one draft and at most two revisions (r = 2 retries)

    def __init__(self, *, workdir: Path) -> None:
        """Open (and create, if needed) a case folder.

        Args:
            workdir: The folder for this patient's discharge.
        """
        workdir.mkdir(parents=True, exist_ok=True)
        self.workdir = workdir
        self.case = workdir / "case.json"
        self.chart = workdir / "chart.json"
        self.med_list = workdir / "med_list.json"
        self.prompt = workdir / "prompt.json"
        self.narrative = workdir / "narrative.txt"
        self.verify = workdir / "verify.json"
        self.safety = workdir / "safety.json"
        self.draft = workdir / "draft.md"
        self.trace = workdir / "trace.jsonl"

    @staticmethod
    def sha256(*, path: Path) -> str:
        """Return the SHA-256 of a file, or "" when the file does not exist.

        Args:
            path: The file.

        Returns:
            The hex digest, or "".
        """
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""

    @staticmethod
    def write_json(*, path: Path, data: Any) -> None:  # noqa: ANN401 - any JSON value
        """Write a JSON file, sorted and indented, so equal content means equal bytes.

        Args:
            path: The file to write.
            data: Any JSON-serializable value.
        """
        path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")

    @staticmethod
    def read_json(*, path: Path) -> Any:  # noqa: ANN401 - any JSON value
        """Read a JSON file a previous step wrote.

        Args:
            path: The file to read.

        Returns:
            The parsed value.

        Raises:
            FileNotFoundError: The step that writes this file has not run.
        """
        if not path.is_file():
            raise FileNotFoundError(f"{path.name} is missing: run the step that writes it first")
        return json.loads(path.read_text())

    @staticmethod
    def med_list_payload(*, med_list: list[MedLine]) -> list[dict[str, Any]]:
        """Turn a medication list into plain JSON, in list order.

        Args:
            med_list: The reconciled medication list.

        Returns:
            One dictionary per line.
        """
        return [
            {
                "name": line.name,
                "status": str(line.status),
                "order": asdict(line.order) if line.order else None,
                "note": line.note,
            }
            for line in med_list
        ]

    def record(self, *, step: str, detail: dict[str, Any]) -> None:
        """Append one line to the trace, with the current hashes of the shared files.

        Args:
            step: The script that ran, e.g. "reconcile_meds".
            detail: Anything else worth keeping about this run.
        """
        entry = {
            "step": step,
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "med_list_sha256": self.sha256(path=self.med_list),
            "narrative_sha256": self.sha256(path=self.narrative),
            **detail,
        }
        with self.trace.open("a") as trace:
            trace.write(json.dumps(entry, sort_keys=True) + "\n")

    def read_trace(self) -> list[dict[str, Any]]:
        """Return the trace entries, oldest first; empty when nothing has run.

        Returns:
            The entries.
        """
        if not self.trace.is_file():
            return []
        return [json.loads(line) for line in self.trace.read_text().splitlines() if line]


class TraceAudit:
    """Check a case's trace against the order the discharge skill requires."""

    order = ("fetch_chart", "reconcile_meds", "verify_narrative", "check_safety", "assemble_draft")

    def __init__(self, *, entries: list[dict[str, Any]]) -> None:
        """Hold the trace to audit.

        Args:
            entries: Trace entries, oldest first.
        """
        self.entries = entries

    def _first(self, *, step: str) -> int | None:
        """Index of the first entry for a step, or None."""
        return next((i for i, e in enumerate(self.entries) if e["step"] == step), None)

    def _order_problems(self) -> list[str]:
        """Missing steps, and steps that first ran before the step they depend on."""
        firsts = {step: self._first(step=step) for step in self.order}
        missing = [f"{step} never ran" for step, index in firsts.items() if index is None]
        ran = [(step, index) for step, index in firsts.items() if index is not None]
        early = [
            f"{later} ran before {earlier}"
            for (earlier, i), (later, j) in zip(ran, ran[1:], strict=False)
            if j < i
        ]
        return missing + early

    def _med_list_problems(self) -> list[str]:
        """The medication list must not change once reconciliation has written it."""
        start = self._first(step="reconcile_meds")
        if start is None:
            return []
        hashes = {e["med_list_sha256"] for e in self.entries[start:] if e["med_list_sha256"]}
        return ["medication list changed after reconciliation"] if len(hashes) > 1 else []

    def _narrative_problems(self) -> list[str]:
        """Retry budget kept, and the narrative assembled is the one last verified."""
        verifies = [e for e in self.entries if e["step"] == "verify_narrative"]
        assembles = [e for e in self.entries if e["step"] == "assemble_draft"]
        problems: list[str] = []
        if len(verifies) > CaseFile.max_attempts:
            problems.append(f"{len(verifies)} verifier runs; the budget is {CaseFile.max_attempts}")
        if verifies and assembles:
            if assembles[-1]["narrative_sha256"] != verifies[-1]["narrative_sha256"]:
                problems.append("the narrative changed after its last verification")
        return problems

    def problems(self) -> list[str]:
        """Return every rule the trace breaks; an empty list means the run was clean.

        Returns:
            One sentence per problem.
        """
        return self._order_problems() + self._med_list_problems() + self._narrative_problems()
