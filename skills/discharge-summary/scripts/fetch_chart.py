# =============================================================================
#  Filename: fetch_chart.py
#
#  Short Description: Step 1 of the discharge skill: copy one confirmed patient's chart
#                     into the case folder, through the source-adapter boundary.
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
"""Fetch one confirmed patient's chart into the case folder.

Usage: uv run --script scripts/fetch_chart.py --patient-id RB-1042 --workdir discharge-work/RB-1042
"""

import argparse
from pathlib import Path
from typing import Any

from discharge.casefile import CaseFile
from discharge.chart import ChartReader
from discharge.patients import PatientIndex
from discharge.skillkit import CaseRefusedError, SkillPaths, SkillReply


class FetchChart:
    """Copy the chart of a confirmed patient into the case folder, and record where it came from."""

    @staticmethod
    def _fetch(*, case: CaseFile, charts: Path, patient_id: str) -> dict[str, Any]:
        """Copy the chart, refusing to mix two patients in one case folder."""
        if case.case.is_file() and CaseFile.read_json(path=case.case)["patient_id"] != patient_id:
            raise CaseRefusedError(
                "this case folder belongs to another patient; use a new --workdir"
            )
        source = PatientIndex(charts_dir=charts).path_for(patient_id=patient_id)
        case.chart.write_bytes(source.read_bytes())
        chart = ChartReader.load(path=case.chart)
        CaseFile.write_json(
            path=case.case, data={"patient_id": patient_id, "source": str(source.resolve())}
        )
        case.record(step="fetch_chart", detail={"patient_id": patient_id})
        return {
            "patient_id": chart.patient_id,
            "name": chart.patient_name,
            "admitted": chart.admitted,
            "discharged": chart.discharged,
            "chart": str(case.chart),
            "next": "Run reconcile_meds.py on this case folder.",
        }

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Parse the arguments, run the step, and reply in JSON.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        parser = argparse.ArgumentParser(description=FetchChart.__doc__)
        parser.add_argument("--patient-id", required=True, help="the confirmed patient ID")
        parser.add_argument("--workdir", type=Path, required=True, help="the case folder")
        parser.add_argument("--charts-dir", type=Path, help="override the chart folder")

        args = parser.parse_args(argv)
        paths = SkillPaths(script=Path(__file__), charts_dir=args.charts_dir)
        case = CaseFile(workdir=args.workdir)
        SkillReply.run(
            action=lambda: FetchChart._fetch(
                case=case, charts=paths.charts, patient_id=args.patient_id
            )
        )


if __name__ == "__main__":
    FetchChart.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
