# =============================================================================
#  Filename: verify.py
#
#  Short Description: The narrative verifier. Checks an LLM-written hospital course
#                     against the chart before a physician sees it (Task 2).
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Check an LLM-written narrative against the chart before a physician sees it.

The checks are deliberately simple and deterministic. They catch three failure
modes; they do not prove a sentence is true. (Discuss: what would?)
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

from discharge.chart import Chart, ChartReader
from discharge.medrec import MedLine


class IssueKind(StrEnum):
    """The three failure modes the verifier looks for."""

    UNCITED = "UNCITED"  # a sentence cites no note
    UNKNOWN_SOURCE = "UNKNOWN_SOURCE"  # cites a note id that is not in the chart
    CONTINUES_INACTIVE_MED = "CONTINUES_INACTIVE_MED"  # "continue" a med the patient is not taking


@dataclass(frozen=True, kw_only=True)
class Issue:
    """One problem found in the narrative.

    Attributes:
        sentence_index: 0-based, in the order NarrativeVerifier.split_sentences returns them.
        kind: Which failure mode.
        detail: The offending note id or medication name; "" for UNCITED.
    """

    sentence_index: int
    kind: IssueKind
    detail: str


class NarrativeVerifier:
    """Check an LLM-written narrative against one chart and its medication list."""

    citation: ClassVar[re.Pattern[str]] = re.compile(r"\[(N\d+)\]")
    continuation: ClassVar[re.Pattern[str]] = re.compile(
        r"\b(continue|continues|continuing|discharged on|will take|resume)\b",
        re.IGNORECASE,
    )
    _sentence_end: ClassVar[re.Pattern[str]] = re.compile(r"(?<=[.!?])\s+")

    def __init__(self, *, chart: Chart, med_list: list[MedLine]) -> None:
        """Hold the chart and the medication list this narrative is checked against.

        Args:
            chart: The chart the narrative was written from.
            med_list: The reconciled medication list.
        """
        self.chart = chart
        self.med_list = med_list

    @classmethod
    def split_sentences(cls, *, text: str) -> list[str]:
        """Split on ., ! or ? followed by whitespace. Decimals such as 1.6 survive.

        Drafts must put citations before the closing period: "... diuresis [N1]."

        Args:
            text: The narrative.

        Returns:
            The non-empty sentences, stripped, in order.
        """
        return [s.strip() for s in cls._sentence_end.split(text.strip()) if s.strip()]

    @staticmethod
    def mentions(*, sentence: str, med_name: str) -> bool:
        """Return True for a whole-word, case-insensitive match of a (possibly multi-word) med name.

        Args:
            sentence: One sentence of the narrative.
            med_name: The medication name to look for.

        Returns:
            Whether the sentence names the medication.
        """
        return re.search(rf"\b{re.escape(med_name)}\b", sentence, re.IGNORECASE) is not None

    @staticmethod
    def _check_uncited(
        *,
        sentence_index: int,
        citations: list[str],
    ) -> list[Issue]:
        """Flag a sentence that has no citation."""
        if citations:
            return []

        return [
            Issue(
                sentence_index=sentence_index,
                kind=IssueKind.UNCITED,
                detail="",
            )
        ]

    @staticmethod
    def _check_sources(
        *,
        sentence_index: int,
        citations: list[str],
        valid_note_ids: set[str],
    ) -> list[Issue]:
        """Flag citations that do not exist in the chart."""
        issues: list[Issue] = []

        for note_id in citations:
            if note_id not in valid_note_ids:
                issues.append(
                    Issue(
                        sentence_index=sentence_index,
                        kind=IssueKind.UNKNOWN_SOURCE,
                        detail=note_id,
                    )
                )

        return issues

    def _check_inactive_meds(
        self,
        *,
        sentence_index: int,
        sentence: str,
        inactive_meds: list[str],
    ) -> list[Issue]:
        """Flag continuation of inactive medications."""
        if not self.continuation.search(sentence):
            return []

        issues: list[Issue] = []

        for med_name in inactive_meds:
            if self.mentions(
                sentence=sentence,
                med_name=med_name,
            ):
                issues.append(
                    Issue(
                        sentence_index=sentence_index,
                        kind=IssueKind.CONTINUES_INACTIVE_MED,
                        detail=med_name,
                    )
                )

        return issues

    def verify(self, *, text: str) -> list[Issue]:
        """Return every issue in the narrative, in sentence order.

        TODO (Technical stream, task 2). Rules, all of them tested:
          For each sentence i from NarrativeVerifier.split_sentences(text=text):
            1. No citation at all (self.citation finds nothing) -> Issue UNCITED, detail ""
            2. Each cited id not in ChartReader(chart=self.chart).note_ids()
               -> Issue UNKNOWN_SOURCE, detail id
            3. If self.continuation matches the sentence: for each name in
               sorted(ChartReader(chart=self.chart).all_med_names()) that
               self.mentions finds in the sentence and that the patient is NOT
               taking at discharge (status.is_taking() is False, or the name is
               absent from self.med_list) -> Issue CONTINUES_INACTIVE_MED, name
          Within one sentence, report in the order 1, 2, 3.

        Keep nesting to two levels: one small helper per rule keeps the loop flat.

        Args:
            text: The narrative to check.

        Returns:
            The issues, ordered by sentence and then by rule.
        """
        issues: list[Issue] = []

        sentences = self.split_sentences(text=text)
        reader = ChartReader(chart=self.chart)

        valid_note_ids = reader.note_ids()
        all_med_names = reader.all_med_names()

        taking_meds = {
            line.name
            for line in self.med_list
            if line.status.is_taking()
        }

        inactive_meds = sorted(all_med_names - taking_meds)

        for i, sentence in enumerate(sentences):
            citations = self.citation.findall(sentence)

            # Rule 1: Citation presence
            issues.extend(
                self._check_uncited(
                    sentence_index=i,
                    citations=citations,
                )
            )

            # Rule 2: Citation validity
            issues.extend(
                self._check_sources(
                    sentence_index=i,
                    citations=citations,
                    valid_note_ids=valid_note_ids,
                )
            )

            # Rule 3: Medication consistency
            issues.extend(
                self._check_inactive_meds(
                    sentence_index=i,
                    sentence=sentence,
                    inactive_meds=inactive_meds,
                )
            )

        return issues
