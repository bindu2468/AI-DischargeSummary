# =============================================================================
#  Filename: assemble_draft.py
#
#  Short Description: Step 6 of the discharge skill: assemble the unsigned draft. Refuses
#                     unless every earlier step ran on exactly these files.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
# /// script
# requires-python = ">=3.12"
# dependencies = ["loguru>=0.7"]
# ///
"""Assemble the draft for physician review, recomputing everything it can.

Usage: uv run --script scripts/assemble_draft.py --workdir discharge-work/RB-1042
"""

import argparse
from pathlib import Path
from typing import Any

from discharge.casefile import CaseFile
from discharge.draft import DischargeDraft, DischargeSummary
from discharge.safety import DrugSafety
from discharge.skillkit import (
    CaseGuard,
    CaseRefusedError,
    SkillPaths,
    SkillReply,
)
from discharge.verify import NarrativeVerifier


class AssembleDraft:
    """Write draft.md, marked DRAFT, NOT SIGNED, with every flag above the narrative."""

    @staticmethod
    def _assemble(*, case: CaseFile, reference: Path) -> dict[str, Any]:
        """Recompute the list, the issues and the flags; take only the prose from the agent.

        TODO (take-home, skill step 6). The tests in tests/test_skill.py check each rule:
          1. Get the chart and the medication list from CaseGuard: both are recomputed.
          2. Refuse (CaseRefusedError) unless verify.json's narrative_sha256 equals the
             SHA-256 of narrative.txt; the message must say to "verify again". Refuse if
             safety.json is missing, naming "check_safety".
          3. Recompute the verifier issues and the safety flags yourself. Never read them
             from verify.json or safety.json: those files only prove the steps ran.
          4. Build a DischargeSummary and write DischargeDraft(summary=...).to_markdown()
             to case.draft. The chained test compares it with the library's draft.
          5. Record the step, and return {"draft": <path>, "status": "DRAFT, NOT SIGNED",
             "verifier_flags", "safety_flags", "next"}.
        """
        guard = CaseGuard(case=case)

        chart = guard.chart()
        med_list = guard.med_list()

        verification = CaseFile.read_json(
            path=case.verify,
        )

        narrative_hash = CaseFile.sha256(
            path=case.narrative,
        )

        if (
            not narrative_hash
            or verification["narrative_sha256"] != narrative_hash
        ):
            raise CaseRefusedError(
                "The narrative has changed; verify again"
            )

        if not case.safety.is_file():
            raise CaseRefusedError(
                "Run check_safety before assembling the draft"
            )

        narrative = case.narrative.read_text().strip()

        verifier = NarrativeVerifier(
            chart=chart,
            med_list=med_list,
        )

        issues = verifier.verify(text=narrative)

        try:
            safety_flags = DrugSafety.load(
                path=reference,
            ).check_medications(
                med_list=med_list,
            )

        except NotImplementedError:
            safety_flags = None

        summary = DischargeSummary(
            chart=chart,
            med_list=med_list,
            narrative=narrative,
            issues=issues,
            safety_flags=safety_flags,
        )

        draft = DischargeDraft(summary=summary)

        case.draft.write_text(
            draft.to_markdown(),
        )

        case.record(
            step="assemble_draft",
            detail={
                "verifier_flags": len(issues),
                "safety_flags": (
                    len(safety_flags)
                    if safety_flags is not None
                    else None
                ),
            },
        )

        return {
            "draft": str(case.draft),
            "status": "DRAFT, NOT SIGNED",
            "verifier_flags": len(issues),
            "safety_flags": (
                len(safety_flags)
                if safety_flags is not None
                else None
            ),
            "next": "Run audit_trace.py and present the draft for physician review",
        }

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Parse the arguments, run the step, and reply in JSON.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        parser = argparse.ArgumentParser(description=AssembleDraft.__doc__)
        parser.add_argument("--workdir", type=Path, required=True, help="the case folder")

        args = parser.parse_args(argv)
        paths = SkillPaths(script=Path(__file__))
        case = CaseFile(workdir=args.workdir)
        SkillReply.run(action=lambda: AssembleDraft._assemble(case=case, reference=paths.reference))


if __name__ == "__main__":
    AssembleDraft.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
