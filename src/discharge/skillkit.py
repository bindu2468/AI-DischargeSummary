# =============================================================================
#  Filename: skillkit.py
#
#  Short Description: What every script of the discharge skill shares: where the
#                     charts are, the guard that trusts no file, the JSON reply.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Shared plumbing for the discharge skill's scripts.

The model proposes and the harness disposes; here the scripts dispose. The guard
below never trusts a file an earlier step wrote when it can recompute it from
the chart: an agent that edits the medication list gets a refusal, not a draft.
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, NoReturn

from discharge.casefile import CaseFile
from discharge.chart import Chart, ChartFormatError, ChartReader
from discharge.medrec import MedLine, Reconciler, UnknownActionError
from discharge.safety import ReferenceFormatError


class CaseRefusedError(RuntimeError):
    """A script refuses to go on: a step is missing, or a file was tampered with."""


class SkillPaths:
    """Where the charts and the drug reference are, inside a bundle or in the kit."""

    def __init__(self, *, script: Path, charts_dir: Path | None = None) -> None:
        """Work out the data locations from the running script's own path.

        In a bundle the data sits in the skill's assets/ folder; in the starter kit
        the same scripts read the kit's data/ folder.

        Args:
            script: The running script, usually Path(__file__).
            charts_dir: An explicit chart folder, overriding the default.
        """
        skill_root = script.resolve().parents[1]
        assets = skill_root / "assets"
        if assets.is_dir():
            default_charts, reference = assets / "charts", assets / "drug_reference.json"
        else:
            kit_data = skill_root.parents[1] / "data"
            default_charts, reference = kit_data, kit_data / "drug_reference.json"
        self.skill_root = skill_root
        self.charts = charts_dir if charts_dir is not None else default_charts
        self.reference = reference


class CaseGuard:
    """Recompute what can be recomputed, and refuse when a file disagrees."""

    def __init__(self, *, case: CaseFile) -> None:
        """Guard one case folder.

        Args:
            case: The case folder.
        """
        self.case = case

    def chart(self) -> Chart:
        """Load the chart, refusing if it no longer matches the file it was fetched from.

        Returns:
            The normalized chart.

        Raises:
            CaseRefusedError: The chart was edited after it was fetched.
        """
        case = self.case
        facts = CaseFile.read_json(path=case.case)
        source = Path(facts["source"])
        if CaseFile.sha256(path=case.chart) != CaseFile.sha256(path=source):
            raise CaseRefusedError("chart.json differs from the record it was fetched from")
        return ChartReader.load(path=case.chart)

    def med_list(self) -> list[MedLine]:
        """Recompute the medication list, refusing if med_list.json says otherwise.

        Returns:
            The medication list, computed from the chart.

        Raises:
            CaseRefusedError: med_list.json was edited, or reconcile_meds has not run.
        """
        computed = Reconciler(chart=self.chart()).reconcile()
        written = CaseFile.read_json(path=self.case.med_list)
        if written["lines"] != CaseFile.med_list_payload(med_list=computed):
            raise CaseRefusedError(
                "med_list.json was edited: the medication list is never written by hand"
            )
        return computed


class SkillReply:
    """Every script answers in one JSON object on standard output."""

    refusals = (
        CaseRefusedError,
        FileNotFoundError,
        KeyError,
        ChartFormatError,
        ReferenceFormatError,
        UnknownActionError,
    )

    @staticmethod
    def ok(*, data: dict[str, Any]) -> None:
        """Write a success reply.

        Args:
            data: What the step found or wrote.
        """
        sys.stdout.write(json.dumps({"ok": True, **data}, indent=2) + "\n")

    @staticmethod
    def refuse(*, message: str) -> NoReturn:
        """Write a refusal and exit with status 2.

        Args:
            message: What is wrong, and what to do about it.

        Raises:
            SystemExit: Always, with status 2.
        """
        sys.stdout.write(json.dumps({"ok": False, "error": message}, indent=2) + "\n")
        raise SystemExit(2)

    @classmethod
    def run(cls, *, action: Callable[[], dict[str, Any]]) -> None:
        """Run a step, and turn its expected failures into refusals the agent can read.

        Args:
            action: The step; it returns the data of a success reply.
        """
        try:
            data = action()
        except NotImplementedError as error:
            cls.refuse(message=f"not implemented yet: {error}")
        except cls.refusals as error:
            cls.refuse(message=str(error).strip("'\""))
        cls.ok(data=data)
