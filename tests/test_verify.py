# =============================================================================
#  Filename: test_verify.py
#
#  Short Description: Task 2 checks: the narrative verifier.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Task 2 checks; run with uv run pytest tests/test_verify.py (needs task 1 done)."""

import pytest

from discharge.chart import Chart
from discharge.draft import DischargeDraft
from discharge.llm import MockLLM
from discharge.medrec import Reconciler
from discharge.verify import Issue, IssueKind, NarrativeVerifier


class MockNarrative:
    """The canned draft for one chart, after the verifier has read it."""

    @staticmethod
    def issues(*, chart: Chart) -> list[Issue]:
        """Draft the mock narrative for a chart and verify it."""
        text = MockLLM().complete(
            system=DischargeDraft.system_prompt, user=DischargeDraft.build_prompt(chart=chart)
        )
        med_list = Reconciler(chart=chart).reconcile()
        return NarrativeVerifier(chart=chart, med_list=med_list).verify(text=text)


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("Creatinine rose to 1.6 [N2]. It fell to 1.3 [N4].", 2),
        ("One sentence only [N1].", 1),
        ("Is it stable? Yes [N4]! Good [N4].", 3),
        ("   ", 0),
    ],
)
def test_split_keeps_decimals_and_counts_sentences(*, text: str, count: int) -> None:
    assert len(NarrativeVerifier.split_sentences(text=text)) == count


def test_brennan_catches_exactly_the_three_planted_errors(*, brennan: Chart) -> None:
    issues = MockNarrative.issues(chart=brennan)
    assert [(i.sentence_index, i.kind, i.detail) for i in issues] == [
        (3, IssueKind.UNCITED, ""),
        (4, IssueKind.UNKNOWN_SOURCE, "N7"),
        (5, IssueKind.CONTINUES_INACTIVE_MED, "ceftriaxone"),
    ]


def test_brennan_held_med_on_hold_is_not_a_false_alarm(*, brennan: Chart) -> None:
    # Sentence 6 says lisinopril "remains on hold": correct, so no issue.
    assert all(i.sentence_index != 6 for i in MockNarrative.issues(chart=brennan))


def test_delgado_clean_draft_raises_nothing(*, delgado: Chart) -> None:
    assert MockNarrative.issues(chart=delgado) == []


def test_several_issues_in_one_sentence_come_in_rule_order(*, brennan: Chart) -> None:
    text = "Continue ceftriaxone and lisinopril [N9]."
    med_list = Reconciler(chart=brennan).reconcile()
    issues = NarrativeVerifier(chart=brennan, med_list=med_list).verify(text=text)
    assert [(i.kind, i.detail) for i in issues] == [
        (IssueKind.UNKNOWN_SOURCE, "N9"),
        (IssueKind.CONTINUES_INACTIVE_MED, "ceftriaxone"),
        (IssueKind.CONTINUES_INACTIVE_MED, "lisinopril"),
    ]
