# =============================================================================
#  Filename: cli.py
#
#  Short Description: Command line for the starter kit:
#                     uv run discharge data/brennan.json [--llm mock|openrouter]
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Command line: uv run discharge data/brennan.json [--llm mock|openrouter] [--verbose]."""

import argparse
import sys

from loguru import logger

from discharge.chart import ChartReader
from discharge.draft import DischargeDraft
from discharge.llm import LLM, MockLLM, OpenRouterLLM


class DischargeCommand:
    """Draft one chart and write the Markdown to standard output."""

    @staticmethod
    def _parse_args(*, argv: list[str] | None) -> argparse.Namespace:
        """Read the chart path and the chosen model backend.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.

        Returns:
            The parsed arguments.
        """
        parser = argparse.ArgumentParser(
            description="Draft a discharge summary for physician review."
        )
        parser.add_argument("chart", help="path to a chart JSON file")
        parser.add_argument("--llm", choices=["mock", "openrouter"], default="mock")
        parser.add_argument("--verbose", action="store_true", help="log each step to stderr")
        return parser.parse_args(argv)

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Draft a summary for one chart and write it to standard output as Markdown.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.
        """
        args = DischargeCommand._parse_args(argv=argv)
        logger.remove()
        logger.add(sys.stderr, level="INFO" if args.verbose else "WARNING")
        llm: LLM = MockLLM() if args.llm == "mock" else OpenRouterLLM()
        draft = DischargeDraft.build(chart=ChartReader.load(path=args.chart), llm=llm)
        sys.stdout.write(draft.to_markdown())


if __name__ == "__main__":
    DischargeCommand.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
