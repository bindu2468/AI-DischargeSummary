# =============================================================================
#  Filename: find_patient.py
#
#  Short Description: Step 0 of the discharge skill: find the patient a name refers to.
#                     Never decides on its own; the user must confirm.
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
"""Find the patient a spoken or misspelled name refers to.

Usage: uv run --script scripts/find_patient.py --name "Brendon"
"""

import argparse
from dataclasses import asdict
from pathlib import Path
from typing import Any

from discharge.patients import PatientIndex
from discharge.skillkit import SkillPaths, SkillReply


class FindPatient:
    """List the patients whose name resembles the one given, best first."""

    @staticmethod
    def _find(*, charts: Path, name: str) -> dict[str, Any]:
        """Search the ward and say what the agent must do next."""
        matches = PatientIndex(charts_dir=charts).search(name=name)
        return {
            "query": name,
            "matches": [asdict(m) for m in matches],
            "next": (
                "Ask the user to confirm the patient by full name and patient ID before "
                "fetching the chart. Never pick between candidates yourself."
                if matches
                else "No patient matches. Ask the user for the full name or the patient ID."
            ),
        }

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Parse the arguments, run the step, and reply in JSON.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        parser = argparse.ArgumentParser(description=FindPatient.__doc__)
        parser.add_argument("--name", required=True, help="the name as the user said it")
        parser.add_argument("--charts-dir", type=Path, help="override the chart folder")

        args = parser.parse_args(argv)
        paths = SkillPaths(script=Path(__file__), charts_dir=args.charts_dir)
        SkillReply.run(action=lambda: FindPatient._find(charts=paths.charts, name=args.name))


if __name__ == "__main__":
    FindPatient.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
