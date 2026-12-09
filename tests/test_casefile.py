# =============================================================================
#  Filename: test_casefile.py
#
#  Short Description: In-process checks on what the skill's scripts share: the
#                     patient index, the case folder, the guard, the JSON reply.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Skill plumbing checks; only the guard's medication test needs task 1."""

import json
import shutil
from pathlib import Path

import pytest

from discharge.casefile import CaseFile
from discharge.chart import ChartFormatError
from discharge.medrec import Reconciler
from discharge.patients import PatientIndex
from discharge.skillkit import CaseGuard, CaseRefusedError, SkillPaths, SkillReply


class Case:
    """A case folder holding one fetched chart, set up without running any script."""

    @staticmethod
    def fetched(*, data_dir: Path, workdir: Path, file: str = "brennan") -> CaseFile:
        """Copy a chart in, and record its source, as fetch_chart.py does."""
        case = CaseFile(workdir=workdir)
        source = data_dir / f"{file}.json"
        shutil.copy(source, case.chart)
        CaseFile.write_json(path=case.case, data={"patient_id": file, "source": str(source)})
        return case


def test_patient_index_finds_a_misspelled_name_and_skips_other_files(*, data_dir: Path) -> None:
    index = PatientIndex(charts_dir=data_dir)  # data/ also holds drug_reference.json
    [match] = index.search(name="brendon")
    assert (match.patient_id, match.name, match.exact) == ("RB-1042", "Harold Brennan", False)
    assert index.search(name="") == []
    assert index.path_for(patient_id="RB-2217").name == "delgado.json"
    with pytest.raises(KeyError):
        index.path_for(patient_id="RB-0000")


def test_patient_index_needs_a_folder(*, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        PatientIndex(charts_dir=tmp_path / "absent")


def test_skill_paths_in_the_kit_and_in_a_bundle(*, tmp_path: Path) -> None:
    kit_script = tmp_path / "kit" / "skills" / "discharge-summary" / "scripts" / "x.py"
    kit_paths = SkillPaths(script=kit_script)
    assert kit_paths.charts == tmp_path / "kit" / "data"
    bundle = tmp_path / "discharge-summary"
    (bundle / "assets").mkdir(parents=True)
    bundle_paths = SkillPaths(script=bundle / "scripts" / "x.py")
    assert bundle_paths.charts == bundle / "assets" / "charts"
    assert bundle_paths.reference == bundle / "assets" / "drug_reference.json"
    assert SkillPaths(script=kit_script, charts_dir=tmp_path).charts == tmp_path


def test_case_file_basics(*, tmp_path: Path) -> None:
    case = CaseFile(workdir=tmp_path / "case")
    assert CaseFile.sha256(path=case.chart) == ""
    assert case.read_trace() == []
    with pytest.raises(FileNotFoundError, match="run the step"):
        CaseFile.read_json(path=case.verify)
    case.narrative.write_text("x")
    case.record(step="narrative_prompt", detail={"llm": "agent"})
    [entry] = case.read_trace()
    assert entry["step"] == "narrative_prompt"
    assert entry["narrative_sha256"] == CaseFile.sha256(path=case.narrative)
    assert entry["med_list_sha256"] == ""


def test_guard_refuses_an_edited_chart(*, data_dir: Path, tmp_path: Path) -> None:
    case = Case.fetched(data_dir=data_dir, workdir=tmp_path)
    assert CaseGuard(case=case).chart().patient_id == "RB-1042"
    case.chart.write_text(case.chart.read_text().replace("Harold", "Harald"))
    with pytest.raises(CaseRefusedError, match="chart.json differs"):
        CaseGuard(case=case).chart()


def test_guard_refuses_an_edited_medication_list(*, data_dir: Path, tmp_path: Path) -> None:
    case = Case.fetched(data_dir=data_dir, workdir=tmp_path)
    med_list = Reconciler(chart=CaseGuard(case=case).chart()).reconcile()
    lines = CaseFile.med_list_payload(med_list=med_list)
    CaseFile.write_json(path=case.med_list, data={"lines": lines})
    assert CaseGuard(case=case).med_list() == med_list
    CaseFile.write_json(path=case.med_list, data={"lines": lines[1:]})
    with pytest.raises(CaseRefusedError, match="was edited"):
        CaseGuard(case=case).med_list()


def test_skill_reply_success_and_refusals(*, capsys: pytest.CaptureFixture[str]) -> None:
    SkillReply.run(action=lambda: {"answer": 42})
    assert json.loads(capsys.readouterr().out) == {"ok": True, "answer": 42}

    def not_yet() -> dict[str, int]:
        raise NotImplementedError("TODO: task 1")

    def broken() -> dict[str, int]:
        raise ChartFormatError("brennan.json: malformed chart")

    for action, says in [(not_yet, "not implemented yet: TODO: task 1"), (broken, "malformed")]:
        with pytest.raises(SystemExit) as stopped:
            SkillReply.run(action=action)
        reply = json.loads(capsys.readouterr().out)
        assert stopped.value.code == 2
        assert reply["ok"] is False and says in reply["error"]
