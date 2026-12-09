# =============================================================================
#  Filename: check_safety.py
#
#  Short Description: Step 5 of the discharge skill: dose-range and interaction checks
#                     on the reconciled medication list.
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
"""Run the dose-range and interaction checks on the medication list.

Usage: uv run --script scripts/check_safety.py --workdir discharge-work/RB-1042
"""

import argparse
from dataclasses import asdict
from pathlib import Path
from typing import Any

from discharge.casefile import CaseFile
from discharge.safety import DrugSafety
from discharge.skillkit import CaseGuard, SkillPaths, SkillReply


class CheckSafety:
    """Check the medication list against the drug reference and write safety.json."""

    @staticmethod
    def _check(*, case: CaseFile, reference: Path) -> dict[str, Any]:
        """Run the checks; a safety layer not yet written is reported, not hidden.

        TODO (take-home, skill step 5). The tests in tests/test_skill.py check each rule:
          1. Get the medication list from CaseGuard(case=case).med_list(), never from
             med_list.json directly.
          2. Check it with DrugSafety.load(path=reference).check_medications(...). If your
             optional Task 3 is not done (NotImplementedError), the report says run: false.
          3. Write case.safety: {"run": <bool>, "flags": <flags as dictionaries>}.
          4. Record the step: case.record(step="check_safety", detail={"run": <bool>}).
          5. Return the report plus "next".
        """
        med_list = CaseGuard(case=case).med_list()
        try:
            safety = DrugSafety.load(path=reference)

            flags = safety.check_medications(
                med_list=med_list,
            )
            run = True

        except NotImplementedError:
            flags = []
            run = False

        report = {
            "run": run,
            "flags": [asdict(flag) for flag in flags],
        }

        CaseFile.write_json(
            path=case.safety,
            data=report,
        )
        case.record(
            step="check_safety",
            detail={"run": run},
        )

        return {
            **report,
            "next": "Run assemble_draft.py",
        }

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Parse the arguments, run the step, and reply in JSON.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        parser = argparse.ArgumentParser(description=CheckSafety.__doc__)
        parser.add_argument("--workdir", type=Path, required=True, help="the case folder")

        args = parser.parse_args(argv)
        paths = SkillPaths(script=Path(__file__))
        case = CaseFile(workdir=args.workdir)
        SkillReply.run(action=lambda: CheckSafety._check(case=case, reference=paths.reference))


if __name__ == "__main__":
    CheckSafety.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
