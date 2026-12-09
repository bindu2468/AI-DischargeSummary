#!/usr/bin/env bash
# =============================================================================
#  Filename: bundle-builder.sh
#
#  Short Description: Build the discharge-summary skill as a self-contained
#                     Agent Skills folder (and a zip of it), ready to copy into
#                     ~/.claude/skills/ or ~/.hermes/skills/.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
#
# Usage:   ./bundle-builder.sh [output-dir]        (default: ./dist)
#
# The bundle is the skill folder plus what its scripts need to run anywhere:
#   discharge-summary/
#     SKILL.md, references/        from skills/discharge-summary/ (references/ if present)
#     scripts/*.py                 from skills/discharge-summary/scripts/
#     scripts/discharge/           the kit's package, copied from src/discharge/
#     assets/charts/*.json         the synthetic charts, from data/
#     assets/drug_reference.json   the illustrative drug table, from data/
#
# Python puts a script's own folder first on its import path, so the scripts
# import the copied package. Build after your tasks pass: the bundle carries
# whatever src/discharge/ holds at that moment.

set -euo pipefail

SKILL="discharge-summary"
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${1:-$KIT/dist}"
SOURCE="$KIT/skills/$SKILL"
BUNDLE="$OUT/$SKILL"

[[ -f "$SOURCE/SKILL.md" ]] || { echo "no skill at $SOURCE" >&2; exit 1; }

rm -rf "$BUNDLE" "$OUT/$SKILL.zip"
mkdir -p "$BUNDLE/scripts/discharge" "$BUNDLE/assets/charts"

cp "$SOURCE/SKILL.md" "$BUNDLE/"
[[ -d "$SOURCE/references" ]] && cp -R "$SOURCE/references" "$BUNDLE/"
cp "$SOURCE"/scripts/*.py "$BUNDLE/scripts/"
cp "$KIT"/src/discharge/*.py "$BUNDLE/scripts/discharge/"
cp "$KIT"/data/drug_reference.json "$BUNDLE/assets/"
for chart in "$KIT"/data/*.json; do
  [[ "$(basename "$chart")" == "drug_reference.json" ]] || cp "$chart" "$BUNDLE/assets/charts/"
done
find "$BUNDLE" -name "__pycache__" -type d -prune -exec rm -rf {} +

# Check the bundle against the Agent Skills specification before anyone copies it.
(cd "$KIT" && uv run --quiet python tools/validate_skill.py --skill-dir "$BUNDLE") > /dev/null || {
  (cd "$KIT" && uv run --quiet python tools/validate_skill.py --skill-dir "$BUNDLE") >&2
  exit 1
}

(cd "$OUT" && uv run --quiet --project "$KIT" python -m zipfile -c "$SKILL.zip" "$SKILL")

cat <<DONE
Built $BUNDLE
  and $OUT/$SKILL.zip

Install it by copying the folder:
  Claude Code:  cp -R "$BUNDLE" ~/.claude/skills/
  Hermes Agent: cp -R "$BUNDLE" ~/.hermes/skills/
Then start a new session and say: "Let's get ready to discharge Brendon."
DONE
