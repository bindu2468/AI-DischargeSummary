# =============================================================================
#  Filename: test_draft.py
#
#  Short Description: End-to-end checks on the assembled draft and the command
#                     line. These need tasks 1 and 2 done.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Draft and command-line checks (tasks 1 and 2 first); uv run pytest tests/test_draft.py."""

from pathlib import Path

import pytest

from discharge.chart import Chart
from discharge.cli import DischargeCommand
from discharge.draft import DischargeDraft
from discharge.llm import MockLLM
from discharge.medrec import MedLine
from discharge.safety import DrugSafety, SafetyFlag


def test_brennan_draft_puts_flags_and_attestations_on_the_page(*, brennan: Chart) -> None:
    text = DischargeDraft.build(chart=brennan, llm=MockLLM()).to_markdown()
    assert text.startswith("# Discharge summary (DRAFT, NOT SIGNED): Harold Brennan")
    assert "## Verifier flags: resolve before signing" in text
    assert "UNKNOWN_SOURCE (N7)" in text
    assert "- [ ] furosemide: CHANGED was 20 mg PO daily" in text
    assert "- [ ] metoprolol succinate" not in text  # unchanged meds need no attestation
    assert text.index("Verifier flags") < text.index("Hospital course")


def test_delgado_draft_has_no_flag_sections(*, delgado: Chart) -> None:
    text = DischargeDraft.build(chart=delgado, llm=MockLLM()).to_markdown()
    assert "Verifier flags" not in text
    assert "safety flags" not in text


def test_safety_layer_not_yet_written_is_shown_as_not_run(
    *, brennan: Chart, monkeypatch: pytest.MonkeyPatch
) -> None:
    def not_yet(self: DrugSafety, *, med_list: list[MedLine]) -> list[SafetyFlag]:
        raise NotImplementedError

    monkeypatch.setattr(DrugSafety, "check_medications", not_yet)
    draft = DischargeDraft.build(chart=brennan, llm=MockLLM())
    assert draft.summary.safety_flags is None
    assert "Medication safety checks: NOT RUN" in draft.to_markdown()


def test_cli_writes_the_draft_to_stdout(
    *, brennan: Chart, data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    DischargeCommand.main(argv=[str(data_dir / "brennan.json")])
    assert "Harold Brennan" in capsys.readouterr().out


def test_cli_openrouter_without_a_key_refuses(
    *, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        DischargeCommand.main(
            argv=[str(data_dir / "brennan.json"), "--llm", "openrouter", "--verbose"]
        )
