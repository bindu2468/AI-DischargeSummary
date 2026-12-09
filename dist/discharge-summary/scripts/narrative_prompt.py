# =============================================================================
#  Filename: narrative_prompt.py
#
#  Short Description: Step 3 of the discharge skill: hand over the prompt for the
#                     hospital-course narrative, or draft it with a configured model.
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
"""Give the agent the prompt for the hospital-course narrative.

With --llm agent (the default), the agent writes the narrative itself, to
narrative.txt in the case folder. With --llm mock or --llm openrouter, this script
writes it, which is how the pipeline runs without any agent at all.

Usage: uv run --script scripts/narrative_prompt.py --workdir discharge-work/RB-1042
"""

import argparse
from pathlib import Path
from typing import Any

from discharge.casefile import CaseFile
from discharge.draft import DischargeDraft
from discharge.llm import MockLLM, OpenRouterLLM
from discharge.skillkit import CaseGuard, SkillReply


class NarrativePrompt:
    """Write prompt.json, and the narrative too when a model backend is chosen."""

    @staticmethod
    def _prompt(*, case: CaseFile, llm: str) -> dict[str, Any]:
        """Write the prompt; with a backend, write the narrative as well.

        TODO (take-home, skill step 3). The tests in tests/test_skill.py check each rule:
          1. Load the chart through CaseGuard(case=case).chart().
          2. The prompt is DischargeDraft.system_prompt and
             DischargeDraft.build_prompt(chart=chart); write both to case.prompt as
             {"system": ..., "user": ...}.
          3. With llm "mock" or "openrouter", have MockLLM() or OpenRouterLLM() complete
             the prompt, and write the text plus a newline to case.narrative. The chained
             test compares the result with the library's own draft, word for word.
          4. Record the step: case.record(step="narrative_prompt", detail={"llm": llm}).
          5. Return, for a backend: {"narrative": <path>, "next": ...}. For "agent":
             {"system", "user", "write_to": <path of case.narrative>, "next": ...}, so the
             agent knows exactly what to write, and where.
        """
        chart = CaseGuard(case=case).chart()
        system = DischargeDraft.system_prompt
        user = DischargeDraft.build_prompt(chart=chart)
        CaseFile.write_json(path=case.prompt, data={"system": system, "user": user})
        if llm == "mock":
            backend = MockLLM() if llm == "mock" else OpenRouterLLM()
            narrative = backend.complete(system=system, user=user)
            case.narrative.write_text(narrative + "\n")

        case.record(
            step="narrative_prompt",
            detail={"llm": llm},
        )
        if llm != "agent":
            return {
                "narrative": str(case.narrative),
                "next": "Run verify_narrative.py",
            }

        return {
            "system": system,
            "user": user,
            "write_to": str(case.narrative),
            "next": "Write narrative.txt and run verify_narrative.py",
        }

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Parse the arguments, run the step, and reply in JSON.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        parser = argparse.ArgumentParser(description=NarrativePrompt.__doc__)
        parser.add_argument("--workdir", type=Path, required=True, help="the case folder")
        parser.add_argument("--llm", choices=["agent", "mock", "openrouter"], default="agent")

        args = parser.parse_args(argv)
        case = CaseFile(workdir=args.workdir)
        SkillReply.run(action=lambda: NarrativePrompt._prompt(case=case, llm=args.llm))


if __name__ == "__main__":
    NarrativePrompt.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
