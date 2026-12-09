# =============================================================================
#  Filename: validate_skill.py
#
#  Short Description: Check a skill folder against the Agent Skills specification
#                     (agentskills.io): frontmatter, naming, and file references.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Validate a skill folder against the Agent Skills specification.

The rules checked are the ones the specification states: a SKILL.md with YAML
frontmatter; a name of 1-64 lower-case letters, digits and single hyphens that
matches its folder; a description of 1-1024 characters; a compatibility note of
at most 500 characters; string-valued metadata; and, beyond the spec but in its
spirit, that every scripts/, references/ or assets/ path SKILL.md mentions exists.

Usage: uv run python tools/validate_skill.py --skill-dir dist/discharge-summary
"""

import argparse
import json
import re
import sys
from pathlib import Path


class SkillValidator:
    """The Agent Skills rules, applied to one skill folder."""

    name_rule = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
    known = frozenset(
        {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
    )
    mentioned = re.compile(r"\b((?:scripts|references|assets)/[\w./-]+\w)")

    def __init__(self, *, skill_dir: Path) -> None:
        """Hold the folder to validate.

        Args:
            skill_dir: The skill folder, the one holding SKILL.md.
        """
        self.skill_dir = skill_dir

    @staticmethod
    def frontmatter(*, text: str) -> tuple[dict[str, str | dict[str, str]], str]:
        """Split SKILL.md into its frontmatter (flat keys, one level of metadata) and body.

        Args:
            text: The whole SKILL.md.

        Returns:
            The fields, and the Markdown body.

        Raises:
            ValueError: There is no frontmatter block.
        """
        if not text.startswith("---\n") or "\n---\n" not in text[4:]:
            raise ValueError("SKILL.md must open with a --- frontmatter block")
        head, body = text[4:].split("\n---\n", 1)
        fields: dict[str, str | dict[str, str]] = {}
        nested: dict[str, str] | None = None
        for line in head.splitlines():
            key, _, value = line.strip().partition(":")
            value = value.strip().strip('"')
            if line.startswith((" ", "\t")) and nested is not None:
                nested[key] = value
                continue
            nested = {} if not value else None
            fields[key] = nested if nested is not None else value
        return fields, body

    def _field_problems(self, *, fields: dict[str, str | dict[str, str]]) -> list[str]:
        """Problems with the frontmatter fields themselves."""
        name, description = fields.get("name", ""), fields.get("description", "")
        problems = [f"unknown field {key!r}" for key in fields if key not in self.known]
        if not isinstance(name, str) or not self.name_rule.match(name) or len(name) > 64:
            problems.append("name: 1-64 lower-case letters, digits and single hyphens")
        if name != self.skill_dir.name:
            problems.append(f"name {name!r} must match the folder {self.skill_dir.name!r}")
        if not isinstance(description, str) or not 1 <= len(description) <= 1024:
            problems.append("description: 1-1024 characters")
        compatibility = fields.get("compatibility", "")
        if not isinstance(compatibility, str) or len(compatibility) > 500:
            problems.append("compatibility: at most 500 characters")
        if "metadata" in fields and not isinstance(fields["metadata"], dict):
            problems.append("metadata: a map of string keys to string values")
        return problems

    def problems(self) -> list[str]:
        """Return every rule the folder breaks; an empty list means it is valid.

        Returns:
            One sentence per problem.
        """
        skill_md = self.skill_dir / "SKILL.md"
        if not skill_md.is_file():
            return [f"no SKILL.md in {self.skill_dir}"]
        try:
            fields, body = self.frontmatter(text=skill_md.read_text())
        except ValueError as error:
            return [str(error)]
        missing = sorted(
            {p for p in self.mentioned.findall(body) if not (self.skill_dir / p).exists()}
        )
        return self._field_problems(fields=fields) + [
            f"{p} is mentioned but missing" for p in missing
        ]

    @staticmethod
    def main(*, argv: list[str] | None = None) -> None:
        """Validate one skill folder; exit 1 and list the problems when it is invalid.

        Args:
            argv: Command-line arguments; None reads them from sys.argv.

        Raises:
            SystemExit: With status 1 when the skill is invalid.
        """
        parser = argparse.ArgumentParser(description=SkillValidator.__doc__)
        parser.add_argument("--skill-dir", type=Path, required=True)
        args = parser.parse_args(argv)
        problems = SkillValidator(skill_dir=args.skill_dir).problems()
        sys.stdout.write(json.dumps({"valid": not problems, "problems": problems}, indent=2) + "\n")
        if problems:
            raise SystemExit(1)


if __name__ == "__main__":
    SkillValidator.main()

# fmt: off
#---------------------------------------------------------------------------------------------------
