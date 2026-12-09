# =============================================================================
#  Filename: test_skill.py
#
#  Short Description: The discharge skill, tested without any agent harness: the
#                     bundle, each script as a real process, the chain, the guards.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Skill checks; the pipeline tests need tasks 1 and 2, the rest pass from the start."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from test_house_rules import HouseRules

from discharge.casefile import CaseFile, TraceAudit
from discharge.chart import ChartReader
from discharge.draft import DischargeDraft
from discharge.llm import MockLLM

KIT = Path(__file__).resolve().parents[1]
SKILL_SOURCE = KIT / "skills" / "discharge-summary"
VALIDATOR = KIT / "tools" / "validate_skill.py"


class Skill:
    """Run the bundled skill's scripts the way an agent would: as processes, reading JSON."""

    def __init__(self, *, root: Path, workdir: Path) -> None:
        """Point at one bundle and one case folder."""
        self.root = root
        self.workdir = workdir

    def run(self, *, script: str, args: list[str] | None = None) -> tuple[int, dict[str, Any]]:
        """Run one script with --workdir, and return its exit code and JSON reply."""
        command = [sys.executable, str(self.root / "scripts" / script), *(args or [])]
        if script != "find_patient.py":
            command += ["--workdir", str(self.workdir)]
        done = subprocess.run(command, capture_output=True, text=True, check=False)
        return done.returncode, json.loads(done.stdout)

    def ok(self, *, script: str, args: list[str] | None = None) -> dict[str, Any]:
        """Run one script and insist that it succeeded."""
        code, reply = self.run(script=script, args=args)
        assert code == 0 and reply["ok"], reply
        return reply

    def through(self, *, patient_id: str, last: str) -> None:
        """Run the steps in order up to and including the named one, drafting with the mock."""
        steps = [
            ("fetch_chart.py", ["--patient-id", patient_id]),
            ("reconcile_meds.py", []),
            ("narrative_prompt.py", ["--llm", "mock"]),
            ("verify_narrative.py", []),
            ("check_safety.py", []),
            ("assemble_draft.py", []),
        ]
        for script, args in steps:
            self.ok(script=script, args=args)
            if script == last:
                return


@pytest.fixture(scope="session")
def bundle(*, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the bundle once, with bundle-builder.sh, exactly as a participant would."""
    out = tmp_path_factory.mktemp("dist")
    subprocess.run([str(KIT / "bundle-builder.sh"), str(out)], check=True, capture_output=True)
    return out / "discharge-summary"


@pytest.fixture
def skill(*, bundle: Path, tmp_path: Path) -> Skill:
    """The bundled skill, with a fresh case folder."""
    return Skill(root=bundle, workdir=tmp_path / "case")


class Validate:
    """The Agent Skills validator, run as a process."""

    @staticmethod
    def skill_dir(*, path: Path) -> dict[str, Any]:
        """Validate one skill folder and return the validator's reply."""
        command = [sys.executable, str(VALIDATOR), "--skill-dir", str(path)]
        done = subprocess.run(command, capture_output=True, text=True, check=False)
        reply: dict[str, Any] = json.loads(done.stdout)
        return reply


# ---------------------------------------------------------------- the bundle itself


def test_skill_source_follows_the_agent_skills_spec() -> None:
    assert Validate.skill_dir(path=SKILL_SOURCE) == {"valid": True, "problems": []}


def test_bundle_is_valid_and_carries_what_it_needs(*, bundle: Path) -> None:
    assert Validate.skill_dir(path=bundle) == {"valid": True, "problems": []}
    assert (bundle / "scripts" / "discharge" / "medrec.py").is_file()
    assert (bundle / "assets" / "drug_reference.json").is_file()
    assert sorted(p.name for p in (bundle / "assets" / "charts").iterdir()) == [
        "brennan.json",
        "delgado.json",
    ]
    assert (bundle.parent / "discharge-summary.zip").is_file()


def test_validator_catches_a_name_that_does_not_match_its_folder(*, tmp_path: Path) -> None:
    folder = tmp_path / "discharge-summary"
    folder.mkdir()
    text = (SKILL_SOURCE / "SKILL.md").read_text().replace("name: discharge-summary", "name: Ds")
    (folder / "SKILL.md").write_text(text)
    problems = Validate.skill_dir(path=folder)["problems"]
    assert any("name" in p for p in problems)
    assert any("is mentioned but missing" in p for p in problems)  # no scripts/ copied


def test_skill_scripts_and_tools_follow_the_house_rules() -> None:
    findings = HouseRules().check_tree(paths=[KIT / "skills", KIT / "tools"])
    assert not findings, "\n".join(f"{f.path}:{f.line} {f.rule}: {f.message}" for f in findings)


# ---------------------------------------------------------------- confirming the patient


@pytest.mark.parametrize(
    ("said", "ids", "exact"),
    [
        ("Brendon", ["RB-1042"], False),  # misspelled: found, but must be confirmed
        ("Maria Delgado", ["RB-2217"], True),
        ("Smith", [], None),
    ],
)
def test_find_patient_offers_candidates_and_never_decides(
    *, skill: Skill, said: str, ids: list[str], exact: bool | None
) -> None:
    reply = skill.ok(script="find_patient.py", args=["--name", said])
    assert [m["patient_id"] for m in reply["matches"]] == ids
    assert all(m["exact"] is exact for m in reply["matches"])
    assert "Ask the user" in reply["next"]


def test_fetch_refuses_an_unknown_patient(*, skill: Skill) -> None:
    code, reply = skill.run(script="fetch_chart.py", args=["--patient-id", "RB-0000"])
    assert code == 2 and not reply["ok"]


def test_one_case_folder_never_holds_two_patients(*, skill: Skill) -> None:
    skill.ok(script="fetch_chart.py", args=["--patient-id", "RB-1042"])
    code, reply = skill.run(script="fetch_chart.py", args=["--patient-id", "RB-2217"])
    assert code == 2 and "another patient" in reply["error"]


# ---------------------------------------------------------------- the trace audit


def _entry(*, step: str, med: str = "m1", narrative: str = "") -> dict[str, str]:
    """One trace line, with only the fields the audit reads."""
    return {"step": step, "med_list_sha256": med, "narrative_sha256": narrative}


HONEST = [
    _entry(step="fetch_chart", med=""),
    _entry(step="reconcile_meds"),
    _entry(step="narrative_prompt"),
    _entry(step="verify_narrative", narrative="n1"),
    _entry(step="verify_narrative", narrative="n2"),
    _entry(step="check_safety", narrative="n2"),
    _entry(step="assemble_draft", narrative="n2"),
]


@pytest.mark.parametrize(
    ("entries", "problem"),
    [
        (HONEST, None),
        ([e for e in HONEST if e["step"] != "verify_narrative"], "verify_narrative never ran"),
        ([*HONEST[:5], _entry(step="check_safety", med="m2"), HONEST[6]], "medication list"),
        ([*HONEST[:6], _entry(step="assemble_draft", narrative="n3")], "narrative changed"),
        ([HONEST[1], HONEST[0], *HONEST[2:]], "reconcile_meds ran before fetch_chart"),
        ([*HONEST[:5], *HONEST[4:5] * 2, *HONEST[5:]], "the budget is 3"),
    ],
)
def test_trace_audit(*, entries: list[dict[str, str]], problem: str | None) -> None:
    problems = TraceAudit(entries=entries).problems()
    if problem is None:
        assert problems == []
    else:
        assert any(problem in p for p in problems), problems


# ---------------------------------------------------------------- the chain (tasks 1 and 2)


@pytest.mark.parametrize(("patient_id", "file"), [("RB-1042", "brennan"), ("RB-2217", "delgado")])
def test_chained_scripts_match_the_library_word_for_word(
    *, skill: Skill, data_dir: Path, patient_id: str, file: str
) -> None:
    skill.through(patient_id=patient_id, last="assemble_draft.py")
    chart = ChartReader.load(path=data_dir / f"{file}.json")
    expected = DischargeDraft.build(chart=chart, llm=MockLLM()).to_markdown()
    assert (skill.workdir / "draft.md").read_text() == expected
    assert skill.ok(script="audit_trace.py")["clean"]


def test_an_edited_medication_list_is_refused(*, skill: Skill) -> None:
    skill.through(patient_id="RB-1042", last="narrative_prompt.py")
    case = CaseFile(workdir=skill.workdir)
    written = CaseFile.read_json(path=case.med_list)
    written["lines"] = [line for line in written["lines"] if line["name"] != "lisinopril"]
    CaseFile.write_json(path=case.med_list, data=written)
    code, reply = skill.run(script="verify_narrative.py")
    assert code == 2 and "med_list.json was edited" in reply["error"]


def test_an_edited_chart_is_refused(*, skill: Skill) -> None:
    skill.through(patient_id="RB-1042", last="reconcile_meds.py")
    chart = CaseFile(workdir=skill.workdir).chart
    chart.write_text(chart.read_text().replace("Harold", "Harald"))
    code, reply = skill.run(script="narrative_prompt.py")
    assert code == 2 and "chart.json differs" in reply["error"]


def test_a_narrative_changed_after_verification_is_refused(*, skill: Skill) -> None:
    skill.through(patient_id="RB-1042", last="check_safety.py")
    narrative = CaseFile(workdir=skill.workdir).narrative
    narrative.write_text(narrative.read_text() + "He is cured [N4].\n")
    code, reply = skill.run(script="assemble_draft.py")
    assert code == 2 and "verify again" in reply["error"]


def test_assembly_refuses_before_the_safety_step(*, skill: Skill) -> None:
    skill.through(patient_id="RB-1042", last="verify_narrative.py")
    code, reply = skill.run(script="assemble_draft.py")
    assert code == 2 and "check_safety" in reply["error"]


def test_the_retry_budget_is_three_attempts(*, skill: Skill) -> None:
    skill.through(patient_id="RB-1042", last="verify_narrative.py")
    assert skill.ok(script="verify_narrative.py")["retries_left"] == 1
    assert skill.ok(script="verify_narrative.py")["retries_left"] == 0
    code, reply = skill.run(script="verify_narrative.py")
    assert code == 2 and "retry budget is spent" in reply["error"]
