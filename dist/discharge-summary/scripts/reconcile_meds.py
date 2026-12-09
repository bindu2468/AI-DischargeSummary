# =============================================================================
#  Filename: reconcile_meds.py
#
#  Short Description: Step 2 of the discharge skill: compute the discharge medication list
#                     from the orders. Deterministic; never written by a model.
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
"""Compute the discharge medication list from the orders.

Usage: uv run --script scripts/reconcile_meds.py --workdir discharge-work/RB-1042
"""

import argparse
from pathlib import Path
from typing import Any

from discharge.casefile import CaseFile
from discharge.medrec import Reconciler
from discharge.skillkit import CaseGuard, SkillReply


class ReconcileMeds:
    """Reconcile the medications and write med_list.json, which no later step may edit."""

    @staticmethod
    def _reconcile(*, case: CaseFile) -> dict[str, Any]:
        """Reconcile, write the list, and record the step.

        TODO (take-home, skill step 2). The tests in tests/test_skill.py check each rule:
          1. Load the chart through CaseGuard(case=case).chart(). The guard refuses a
             chart that no longer matches the record it was fetched from.
          2. Reconcile it with Reconciler(chart=chart).reconcile(): your Task 1.
          3. Write {"lines": CaseFile.med_list_payload(med_list=...)} to case.med_list
             with CaseFile.write_json.
          4. Record the step: case.record(step="reconcile_meds", detail={"lines": <count>}).
          5. Return {"lines": <the payload>, "next": <what the agent should run next>}.
        """
        chart = CaseGuard(case=case).chart()
        med_list = Reconciler(chart=chart).reconcile()
        payload = CaseFile.med_list_payload(med_list=med_list)
        CaseFile.write_json(path=case.med_list, data={"lines": payload})
        case.record(step="reconcile_meds", detail={"lines": len(payload)})
        return {"lines": payload, "next": "Run narrative_prompt.py"}



    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Parse the arguments, run the step, and reply in JSON.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        parser = argparse.ArgumentParser(description=ReconcileMeds.__doc__)
        parser.add_argument("--workdir", type=Path, required=True, help="the case folder")

        args = parser.parse_args(argv)
        case = CaseFile(workdir=args.workdir)
        SkillReply.run(action=lambda: ReconcileMeds._reconcile(case=case))


if __name__ == "__main__":
    ReconcileMeds.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
