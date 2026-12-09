# Execution audit

## Purpose

Evaluate the recorded discharge workflow against
the implemented execution audit rules.

Identify workflow integrity problems before
presenting the unsigned draft to the physician.

## Preconditions

Before execution auditing:

- Patient identification must be completed.
- Chart retrieval must be completed.
- Medication reconciliation must be completed.
- Narrative verification must be completed.
- Medication safety checking must be attempted.
- The unsigned draft must be assembled.
- The same case working directory must be used.

## Tool

Run from the installed skill directory:

    uv run --script scripts/audit_trace.py \
      --workdir "$CASE_DIR"

## Interpret the response

Inspect the following returned fields:

- ok: Whether the audit script executed successfully.
- clean: Whether the implemented audit checks passed.
- problems: List of detected execution audit problems.
- steps: Recorded workflow events.

An ok value of true does not necessarily mean
the execution audit is clean.

Both execution success and audit results must
be evaluated.

## Required execution events

The audit checks for the following required
events in the recorded execution history:

1. fetch_chart
2. reconcile_meds
3. verify_narrative
4. check_safety
5. assemble_draft

Other workflow events may also appear in
the execution trace.

Patient identification and narrative generation
remain mandatory workflow operations even though
they are not independently required by the
current TraceAudit implementation.

## Execution order

The audit checks the relative order of the
first occurrence of each required event.

Do not skip or reorder mandatory workflow steps.

A clean audit does not independently prove that
every agent instruction was followed.

## Medication list integrity

The audit checks medication list hash consistency
against the recorded reconciliation event.

The agent must not modify the reconciled
medication list during workflow execution.

Never modify artifact hashes or execution
history to conceal an inconsistency.

## Narrative integrity

The audit compares the narrative hash recorded
during the last verification with the narrative
hash recorded during the last draft assembly.

The narrative used for assembly must match
the narrative that was last verified.

## Retry budget

The audit checks the number of recorded
narrative verification attempts.

A maximum of three verification attempts
is permitted per case.

Never delete, rewrite, or manipulate execution
history to reset the retry budget.

## Decision rules

### Successful execution and clean audit

When ok is true and clean is true:

- Preserve the audit result.
- Proceed to normal physician handoff.
- Present the unsigned draft and all findings.
- Disclose applicable verification and safety
  limitations.

### Successful execution with audit problems

When ok is true and clean is false:

- Report every audit problem.
- Stop normal physician handoff.
- Do not claim successful workflow completion.
- Do not conceal the existence of the draft.
- Do not modify protected artifacts or the trace
  merely to obtain a clean audit.

### Audit execution failure

When the script fails to execute:

- Stop normal workflow completion.
- Report the execution failure.
- Do not fabricate a clean audit result.
- Do not bypass the execution audit.

## Execution trace ownership

Treat trace.jsonl as a script-owned artifact.

The agent may inspect the trace but must never
manually create, modify, replace, or delete
its recorded execution events.

The execution audit reads the existing trace
and returns its findings.

## Completion criteria

Execution auditing is complete when:

- The audit script executes successfully.
- The clean field and reported problems
  have been inspected.
- The audit result is communicated accurately.
- Normal physician handoff occurs only when
  the audit is clean.

## Safety limitations

The execution audit checks selected workflow
and artifact integrity properties.

It does not independently authenticate physician
confirmation or prove adherence to every
agent instruction.

The execution trace is not tamper-proof.

A clean execution audit does not establish
clinical accuracy, medication safety, regulatory
compliance, or authorization to discharge
a patient.

The physician retains final clinical authority.