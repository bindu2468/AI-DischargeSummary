# =============================================================================
#  Filename: draft.py
#
#  Short Description: Assembles the discharge-summary draft: deterministic sections,
#                     a verified narrative, safety flags and attestation boxes.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Assemble a discharge summary: deterministic sections plus a verified narrative."""

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Self

from loguru import logger

from discharge.chart import Chart, MedOrders
from discharge.llm import LLM
from discharge.medrec import MedLine, Reconciler, Status
from discharge.safety import DrugSafety, SafetyFlag
from discharge.verify import Issue, NarrativeVerifier


@dataclass(frozen=True, kw_only=True)
class DischargeSummary:
    """A draft for physician review. Nothing in it is signed.

    Attributes:
        chart: The chart the draft was built from.
        med_list: The reconciled medication list.
        narrative: The AI-drafted hospital course.
        issues: What the narrative verifier found.
        safety_flags: What the safety layer found; None while Task 3 is not implemented.
    """

    chart: Chart
    med_list: list[MedLine]
    narrative: str
    issues: list[Issue]
    safety_flags: list[SafetyFlag] | None = None


class DischargeDraft:
    """Build and render one discharge summary."""

    system_prompt: ClassVar[str] = (
        "You draft the 'Hospital course' paragraph of a discharge summary "
        "for a physician to review.\n"
        "Rules:\n"
        "- Use only facts stated in the notes provided. "
        "If a fact is not in the notes, leave it out.\n"
        "- End every sentence with the id(s) of the note(s) that support it, in square brackets,\n"
        '  before the period, for example: "... improved diuresis [N3]."\n'
        "- Do not write a medication list; it is produced separately from the orders.\n"
        "- Plain prose, 4 to 7 sentences, no headings."
    )
    default_reference: ClassVar[Path] = (
        Path(__file__).resolve().parents[2] / "data" / "drug_reference.json"
    )

    def __init__(self, *, summary: DischargeSummary) -> None:
        """Hold the draft this utility renders.

        Args:
            summary: The draft.
        """
        self.summary = summary

    def _header_lines(self) -> list[str]:
        c = self.summary.chart
        return [
            f"# Discharge summary (DRAFT, NOT SIGNED): {c.patient_name} ({c.patient_id})",
            "",
            f"Admitted {c.admitted}; discharged {c.discharged}. Reason: {c.reason}.",
            "",
        ]

    def _issue_lines(self) -> list[str]:
        summary = self.summary
        if not summary.issues:
            return []
        sentences = NarrativeVerifier.split_sentences(text=summary.narrative)
        out = ["## Verifier flags: resolve before signing", ""]
        for issue in summary.issues:
            quote = sentences[issue.sentence_index]
            detail = f" ({issue.detail})" if issue.detail else ""
            out.append(f'- sentence {issue.sentence_index + 1}: {issue.kind}{detail}: "{quote}"')
        return [*out, ""]

    def _safety_lines(self) -> list[str]:
        flags = self.summary.safety_flags
        if flags is None:
            return ["## Medication safety checks: NOT RUN (optional Task 3 not implemented)", ""]
        if not flags:
            return []
        out = ["## Medication safety flags: resolve before signing", ""]
        out += [f"- {flag.kind}: {', '.join(flag.drugs)} ({flag.detail})" for flag in flags]
        return [*out, ""]

    def _medication_lines(self) -> list[str]:
        out = [
            "## Discharge medications",
            "",
            "| Medication | Status | At discharge | Note |",
            "|---|---|---|---|",
        ]
        for line in self.summary.med_list:
            order = MedOrders(order=line.order).describe() if line.order else "-"
            out.append(f"| {line.name} | {line.status} | {order} | {line.note} |")
        return out

    def _attestation_lines(self) -> list[str]:
        # Speed bumps scaled to risk: only medication changes need an explicit attestation.
        changes = [line for line in self.summary.med_list if line.status is not Status.CONTINUED]
        if not changes:
            return []
        out = ["", "## Attest each medication change before signing", ""]
        out += [f"- [ ] {line.name}: {line.status} {line.note}".rstrip() for line in changes]
        return out

    def to_markdown(self) -> str:
        """Render the draft as Markdown, flags first so they are read before the prose.

        Returns:
            The draft, ending in a newline.
        """
        summary = self.summary
        narrative = [
            "## Hospital course (AI-drafted, physician review required)",
            "",
            summary.narrative,
            "",
        ]
        follow_up = ["", "## Follow-up (from the chart)", ""]
        follow_up += [
            f"- {item.with_} within {item.within_days} days: {item.purpose}"
            for item in summary.chart.follow_up
        ]
        out = (
            self._header_lines()
            + self._issue_lines()
            + self._safety_lines()
            + narrative
            + self._medication_lines()
            + self._attestation_lines()
            + follow_up
        )
        return "\n".join(out) + "\n"

    @staticmethod
    def build_prompt(*, chart: Chart) -> str:
        """Render the chart's notes and encounter facts as the user prompt.

        Args:
            chart: The normalized chart.

        Returns:
            The user prompt; it names the patient id, which MockLLM relies on.
        """
        notes = "\n".join(f"[{n.id}] {n.ts} ({n.author}): {n.text}" for n in chart.notes)
        return (
            f"Patient {chart.patient_id}, {chart.age}{chart.sex}. "
            f"Admitted {chart.admitted}, discharged {chart.discharged}. "
            f"Presenting complaint: {chart.reason}.\n\nNotes:\n{notes}"
        )

    @classmethod
    def build(cls, *, chart: Chart, llm: LLM, reference_path: Path | None = None) -> Self:
        """Build the draft: reconcile, generate, verify, and run the safety checks.

        Args:
            chart: The normalized chart.
            llm: The backend that writes the narrative.
            reference_path: The drug reference for the safety checks. The kit's
                illustrative file when omitted.

        Returns:
            The draft, with every flag attached.
        """
        chosen = cls.default_reference if reference_path is None else reference_path
        med_list = Reconciler(chart=chart).reconcile()
        narrative = llm.complete(system=cls.system_prompt, user=cls.build_prompt(chart=chart))
        issues = NarrativeVerifier(chart=chart, med_list=med_list).verify(text=narrative)
        safety_flags: list[SafetyFlag] | None
        try:
            safety_flags = DrugSafety.load(path=chosen).check_medications(med_list=med_list)
        except NotImplementedError:
            safety_flags = None
        logger.info(
            "{}: {} medication lines, {} verifier issues, safety flags: {}",
            chart.patient_id,
            len(med_list),
            len(issues),
            "not run" if safety_flags is None else len(safety_flags),
        )
        summary = DischargeSummary(
            chart=chart,
            med_list=med_list,
            narrative=narrative,
            issues=issues,
            safety_flags=safety_flags,
        )
        return cls(summary=summary)
