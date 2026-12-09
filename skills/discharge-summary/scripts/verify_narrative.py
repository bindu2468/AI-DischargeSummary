# =============================================================================
#  Filename: verify_narrative.py
#
#  Short Description: Step 4 of the discharge skill: check the narrative against the chart.
#                     Up to three attempts: one draft and two revisions.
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
"""Check the narrative against the chart, and count the attempts.

Usage: uv run --script scripts/verify_narrative.py --workdir discharge-work/RB-1042
"""

import argparse
from dataclasses import asdict
from pathlib import Path
from typing import Any

from discharge.casefile import CaseFile
from discharge.skillkit import CaseGuard, CaseRefusedError, SkillReply
from discharge.verify import NarrativeVerifier


class VerifyNarrative:
    """Verify narrative.txt and write verify.json; refuse past the retry budget."""

    @staticmethod
    def _verify(*, case: CaseFile) -> dict[str, Any]:
        """Verify, write verify.json, and say whether a revision is still allowed.

        TODO (take-home, skill step 4). The tests in tests/test_skill.py check each rule:
          1. Count the earlier "verify_narrative" entries in case.read_trace(). When
             CaseFile.max_attempts have already run, raise CaseRefusedError with a message
             containing "the retry budget is spent".
          2. No case.narrative yet: raise CaseRefusedError ("write the narrative to ... first").
          3. Build NarrativeVerifier(chart=guard.chart(), med_list=guard.med_list()) with
             guard = CaseGuard(case=case), and verify the narrative text, stripped. The
             guard's med_list() refuses an edited med_list.json: that is the point.
          4. Write case.verify: {"attempt", "retries_left", "narrative_sha256", "issues"},
             with the issues as dictionaries (dataclasses.asdict).
          5. Record the step with the attempt number and the issue count.
          6. Return the report plus "next": revise and verify again while issues remain
             and retries are left; otherwise go on to check_safety.py.
        """
        attempts = sum(
            1
            for entry in case.read_trace()
            if entry["step"] == "verify_narrative"
        )
        if attempts >= CaseFile.max_attempts:
            raise CaseRefusedError("the retry budget is spent")

        if not case.narrative.is_file():
            raise CaseRefusedError(
                f"write the narrative to {case.narrative} first"
            )

        guard = CaseGuard(case=case)

        verifier = NarrativeVerifier(
            chart=guard.chart(),
            med_list=guard.med_list(),
        )
        narrative = case.narrative.read_text().strip()
        issues = verifier.verify(text=narrative)

        attempt = attempts + 1
        retries_left = CaseFile.max_attempts - attempt

        report = {
            "attempt": attempt,
            "retries_left": retries_left,
            "narrative_sha256": CaseFile.sha256(
                path=case.narrative
            ),
            "issues": [asdict(issue) for issue in issues],
        }

        CaseFile.write_json(
            path=case.verify,
            data=report,
        )

        case.record(
            step="verify_narrative",
            detail={
                "attempt": attempt,
                "issues": len(issues),
            },
        )
        if issues and retries_left > 0:
            next_step = "Revise narrative.txt and run verify_narrative.py again"
        else:
            next_step = "Run check_safety.py"

        return {
            **report,
            "next": next_step,
        }

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Parse the arguments, run the step, and reply in JSON.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        parser = argparse.ArgumentParser(description=VerifyNarrative.__doc__)
        parser.add_argument("--workdir", type=Path, required=True, help="the case folder")

        args = parser.parse_args(argv)
        case = CaseFile(workdir=args.workdir)
        SkillReply.run(action=lambda: VerifyNarrative._verify(case=case))


if __name__ == "__main__":
    VerifyNarrative.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
