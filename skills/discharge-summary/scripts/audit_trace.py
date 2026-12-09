# =============================================================================
#  Filename: audit_trace.py
#
#  Short Description: After the run: audit a case folder's trace against the order the
#                     discharge skill requires. Works for any agent, or none.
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
"""Audit a case folder's trace.

Usage: uv run --script scripts/audit_trace.py --workdir discharge-work/RB-1042
"""

import argparse
from pathlib import Path
from typing import Any

from discharge.casefile import CaseFile, TraceAudit
from discharge.skillkit import SkillReply


class AuditTrace:
    """Say whether the steps ran in order, on unedited files, within the retry budget."""

    @staticmethod
    def _audit(*, case: CaseFile) -> dict[str, Any]:
        """Audit the trace.

        TODO (take-home). TraceAudit in discharge/casefile.py does the work. Return
        {"clean": <no problems>, "problems": [...], "steps": [<each entry's step>]}.
        """
        entries = case.read_trace()
        audit = TraceAudit(entries=entries)

        problems = audit.problems()
        return {
            "clean": not problems,
            "problems": problems,
            "steps": [entry["step"] for entry in entries],
        }
    

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Parse the arguments, run the step, and reply in JSON.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        parser = argparse.ArgumentParser(description=AuditTrace.__doc__)
        parser.add_argument("--workdir", type=Path, required=True, help="the case folder")

        args = parser.parse_args(argv)
        case = CaseFile(workdir=args.workdir)
        SkillReply.run(action=lambda: AuditTrace._audit(case=case))


if __name__ == "__main__":
    AuditTrace.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
