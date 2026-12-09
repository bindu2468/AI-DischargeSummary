# Verification and retry

## Purpose

Evaluate the generated hospital course narrative
using deterministic verification rules and correct
detected issues within a bounded retry budget.

## Preconditions

Before narrative verification:

- Patient identity must be confirmed.
- Chart retrieval must be completed.
- Medication reconciliation must be completed.
- The hospital course narrative must exist.
- The same case working directory must be used.

## Tool

Run from the installed skill directory:

    uv run --script scripts/verify_narrative.py \
      --workdir "$CASE_DIR"

## Interpret the response

Inspect the following returned fields:

- ok: Whether verification executed successfully.
- attempt: Current verification attempt number.
- retries_left: Remaining verification attempts.
- narrative_sha256: Hash of the verified narrative.
- issues: List of detected verification issues.
- next: The next workflow operation.

Successful script execution does not mean that
the narrative contains no verification issues.

## Verification issue types

### UNCITED

A sentence does not contain a recognized
source citation.

Review the source notes and identify supporting
evidence.

Add an appropriate citation only if the source
supports the statement.

Remove unsupported statements.

### UNKNOWN_SOURCE

A citation references a patient note ID that
does not exist in the source chart.

Identify a valid supporting note or remove
the unsupported statement.

Never invent a replacement citation.

### CONTINUES_INACTIVE_MED

A sentence suggests that a medication not
active at discharge will be continued.

Review the deterministic medication list
and relevant source notes.

Correct or remove the inconsistent statement.

Never modify the medication list to eliminate
the verification issue.

## Correction procedure

For every reported issue:

1. Inspect the issue kind, sentence index,
   and detail.
2. Locate the affected narrative sentence.
3. Review the relevant source notes.
4. Review the medication list when applicable.
5. Correct the narrative using supported facts.
6. Save the revised narrative to narrative.txt.
7. Execute the verifier again.

Correct all detected issues that can be
resolved using the available source evidence
before consuming another verification attempt.

## Retry budget

Allow a maximum of three verification attempts:

- Attempt 1: Initial narrative.
- Attempt 2: First narrative revision.
- Attempt 3: Second narrative revision.

Use the attempt and retries_left fields returned
by the verification script.

Do not reset the retry budget.

Do not delete execution history or create a
replacement case to bypass the retry limit.

## Decision rules

### No issues detected

Stop revising the narrative.

Preserve the verified narrative and proceed
to Step 5: Medication safety.

### Issues detected and retries remain

Revise the narrative using the verification
feedback and source evidence.

Run the verifier again.

### Issues detected and retry budget exhausted

Stop revising the narrative.

Preserve all unresolved verification issues.

Proceed to Step 5: Medication safety.

Disclose the unresolved issues during the
physician handoff.

### Verification execution failure

Stop the workflow and report the failure.

Do not interpret a failed script execution
as a successful verification.

Do not bypass the verifier.

## Generated artifacts

The verification script creates or updates
verify.json and records the verification
attempt in trace.jsonl.

Both artifacts are script-owned.

The agent must never manually modify them.

## Narrative integrity

The narrative used during draft assembly
must match the last verified narrative.

Never modify the narrative after final
verification without running the verifier again.

If no verification attempts remain,
the narrative must remain unchanged.

## Completion criteria

Narrative verification is complete when:

- The verifier has executed successfully.
- No issues remain, or the retry budget
  has been exhausted.
- The final verified narrative is preserved.
- All unresolved issues remain available
  for physician review.

Proceed to Step 5: Medication safety.

## Safety limitations

The verifier implements a limited set of
deterministic citation and medication
consistency checks.

A recognized citation does not establish
that a source note supports the statement.

A clean verification result does not guarantee
clinical accuracy, completeness, or safety.

Physician review remains mandatory.