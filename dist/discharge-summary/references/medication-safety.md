# Medication safety

## Purpose

Evaluate the reconciled discharge medication list
against the supplied illustrative drug reference.

Identify potential medication safety concerns
and preserve them for physician review.

The agent must not independently prescribe,
discontinue, or modify medication orders.

## Preconditions

Before medication safety checking:

- Patient identity must be confirmed.
- Chart retrieval must be completed.
- Medication reconciliation must be completed.
- Narrative verification must be completed.
- Any unresolved narrative issues must be preserved.
- The same case working directory must be used.

## Tool

Run from the installed skill directory:

    uv run --script scripts/check_safety.py \
      --workdir "$CASE_DIR"

Use the supplied drug reference through the
designated medication safety script.

Do not substitute the agent's medical knowledge
for the deterministic safety checker.

## Interpret the response

Inspect the following returned fields:

- ok: Whether the script executed successfully.
- run: Whether medication safety checking was performed.
- flags: List of detected medication safety findings.
- next: The next workflow operation.

A successful script execution does not establish
that the medication list is clinically safe.

## Safety flag types

### DOSE_ABOVE_MAX

The calculated daily medication dose exceeds
the maximum defined in the supplied reference.

Preserve the finding for physician review.

Do not independently reduce or modify the dose.

### INTERACTION

The supplied reference identifies an interaction
between medications that are active at discharge.

Preserve the interaction finding.

Do not independently discontinue either medication.

### INTERACTION_ON_RESTART

The supplied reference identifies a potential
interaction involving an active medication and
a held medication if the held medication is restarted.

Preserve the conditional interaction finding.

Do not interpret this as an active interaction
or authorization to restart the medication.

### NOT_CHECKED

The required reference information or medication
order details are insufficient to complete
the applicable dose safety check.

Explicitly disclose the verification limitation.

Do not interpret an unchecked medication as safe.

Do not invent missing drug reference information.

## Decision rules

### Safety checking completed without flags

Proceed to draft assembly.

Report that no flags were detected by the
implemented medication safety rules.

Do not claim that all medications are safe.

### Safety checking completed with flags

Preserve every returned safety flag.

Proceed to draft assembly with the findings.

Ensure that all findings are presented to
the physician for review.

Do not modify medication orders to eliminate flags.

### Safety checking not performed

If the script succeeds but reports run as false,
explicitly disclose that medication safety checking
was not performed.

Do not represent the medication list as
having passed safety validation.

Preserve the limitation during draft assembly
and physician handoff.

### Script execution failure

If the script fails to execute:

- Stop the workflow.
- Report the execution failure.
- Do not fabricate safety findings.
- Do not bypass the safety checker.
- Do not treat the failure as a clean result.

## Generated artifacts

The safety checking script creates safety.json
and records the operation in trace.jsonl.

Treat both artifacts as script-owned.

Never manually modify safety findings or
execution history.

## Clinical authority

Medication safety flags are findings requiring
physician evaluation.

They are not authorization for the agent to
make medication or treatment decisions.

Preserve the deterministic medication list
without modification.

## Completion criteria

The medication safety step is complete when:

- The script has executed successfully.
- The safety check execution status is known.
- All detected flags are preserved.
- Any unperformed checks are explicitly disclosed.
- The execution event has been recorded.

Proceed to Step 6: Draft assembly.

## Safety limitations

The supplied drug reference is illustrative
and intended for synthetic training exercises.

The safety checker is not a comprehensive
clinical decision support system.

An empty safety flag list does not guarantee
the absence of medication risks.

All medication findings remain subject to
physician review.