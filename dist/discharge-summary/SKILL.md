---
name: discharge-summary
description: "Prepare an unsigned hospital discharge summary from synthetic patient charts, including medication reconciliation, a verified hospital course, and medication safety checks. Use when a physician asks to discharge a patient, prepare discharge paperwork, draft a discharge summary, or get a patient ready for discharge."
license: Proprietary. SupportVectors AI Labs; for Interview Drill 01 participants only.
compatibility: Needs Python 3.12+ and uv; the scripts run with `uv run --script`. Synthetic charts only.
metadata:
  author: SupportVectors AI Labs
  version: "0.1"
  drill: "AI Agents Interview Drill 01: The Discharge Summary"
---

# Discharge summary (training drill)

## 1. Purpose and boundaries

Prepare an unsigned discharge summary for physician review
using synthetic patient charts only.

The agent orchestrates the workflow and generates the hospital
course narrative. Delegate all deterministic operations to
the provided scripts.

Never independently prescribe, authorize discharge, approve,
sign, finalize, or release a discharge summary to a patient.
The physician retains final clinical authority.

## 2. Execution contract

Run commands from the installed skill directory:

    uv run --script scripts/<script-name>.py <arguments>

Inspect the process exit status and structured JSON response
after every execution.

If execution fails, JSON is invalid, or ok is false, stop and
report the failure. Resume only after legitimate resolution
without bypassing any guardrail.

An ok value of true indicates execution success, not clinical
correctness or physician approval.

Execute all required steps sequentially. Load the relevant
reference file when its step is reached.

Use a dedicated case directory outside the installed skill.
Set CASE_DIR to its absolute path and use that same path
throughout execution. Resolve the variable in every command.

Never create a replacement case merely to bypass retry limits.

## 3. Mandatory workflow

### Step 0 — Identify and confirm the patient

Read [Patient identification](references/patient-identification.md).

    uv run --script scripts/find_patient.py --name "<name>"

Present matching candidates. Obtain explicit physician
confirmation of the full name and patient ID, even for
a single or exact match.

If no candidate is found, request identifying information
and repeat the search as appropriate. Never guess.

Do not retrieve a chart before confirmation.

### Step 1 — Retrieve the confirmed patient's chart

Read [Chart retrieval](references/chart-retrieval.md).

    uv run --script scripts/fetch_chart.py \
      --patient-id "<confirmed-patient-id>" \
      --workdir "$CASE_DIR"

Verify that the returned identity matches the confirmed
patient. Stop if there is a discrepancy.

Preserve the working chart and case metadata.

### Step 2 — Reconcile medications

Read [Medication reconciliation](references/medication-reconciliation.md).

    uv run --script scripts/reconcile_meds.py \
      --workdir "$CASE_DIR"

Use the deterministic medication list without modification.
Never independently determine or change medication orders.

### Step 3 — Generate the hospital course narrative

Read [Narrative generation](references/narrative-generation.md).

    uv run --script scripts/narrative_prompt.py \
      --workdir "$CASE_DIR" --llm agent

Follow the returned system and user prompts.

Generate four to seven sentences of plain prose using only
facts supported by the supplied patient notes.

End every sentence with supporting note citations in square
brackets before the final period. Never fabricate citations.

Do not generate a separate medication list.

Write the narrative only to the returned write_to location.

### Step 4 — Verify the narrative

Read [Verification and retry](references/verification-and-retry.md).

    uv run --script scripts/verify_narrative.py \
      --workdir "$CASE_DIR"

Inspect all issues, the attempt number, and retries_left.

If issues exist and retries remain, revise the narrative
using source evidence and run the verifier again.

If no issues remain or the retry budget is exhausted,
preserve the narrative and all unresolved findings.

Proceed to medication safety only after successful
verification execution.

### Step 5 — Check medication safety

Read [Medication safety](references/medication-safety.md).

    uv run --script scripts/check_safety.py \
      --workdir "$CASE_DIR"

Inspect the run status and all returned flags.

Preserve every safety finding and disclose unchecked
medications or unperformed checks.

Never modify medication orders to eliminate flags.

### Step 6 — Assemble the unsigned draft

Read [Physician handoff](references/physician-handoff.md).

    uv run --script scripts/assemble_draft.py \
      --workdir "$CASE_DIR"

Use the generated draft without manual modification.
Preserve all findings and physician attestation items.

The output must remain an unsigned draft.

### Step 7 — Audit the execution trace

Read [Execution audit](references/execution-audit.md).

    uv run --script scripts/audit_trace.py \
      --workdir "$CASE_DIR"

Inspect both ok and clean.

If the audit reports problems, disclose them and stop
normal physician handoff. Do not alter the trace.

If the audit is clean, proceed to physician handoff.

## 4. Artifact ownership

The only clinical content artifact the agent may directly
write or revise is narrative.txt.

The following artifacts are script-owned:

| Artifact | Owner |
|---|---|
| chart.json | fetch_chart.py |
| case.json | fetch_chart.py |
| med_list.json | reconcile_meds.py |
| prompt.json | narrative_prompt.py |
| verify.json | verify_narrative.py |
| safety.json | check_safety.py |
| draft.md | assemble_draft.py |
| trace.jsonl | Workflow scripts through CaseFile |

Never manually create, modify, replace, or delete
script-owned artifacts.

Protect source charts, drug references, skill instructions,
and executable scripts from modification during execution.

Never mix artifacts from different patients or cases.

## 5. Verification and retry policy

Allow at most three verification attempts per case:
one initial attempt and two revision attempts.

Use the retry budget returned by the verifier.

Correct detected issues using source evidence, not invented
facts or citations. Never modify the medication list to
resolve a narrative issue.

Stop revising when no issues remain or the budget is spent.
Preserve unresolved findings for physician review.

Never modify the narrative after final verification without
verifying it again. If no attempts remain, leave it unchanged.

Never reset the retry budget or manipulate execution history.

## 6. Physician handoff

After successful assembly and a clean audit, present:

- Confirmed patient name and patient ID.
- The generated unsigned discharge summary.
- All unresolved narrative verification issues.
- Medication safety flags and unperformed checks.
- Execution audit results and applicable limitations.
- Outstanding physician attestation and review requirements.

Do not conceal findings or complete physician attestations.

Successful workflow execution does not authorize discharge.
The physician retains final clinical decision-making authority.

## 7. Guardrail enforcement

Deterministic runtime checks cover patient case isolation,
chart integrity, medication reconciliation consistency,
implemented narrative rules, verification retry limits,
narrative integrity, medication safety, draft assembly,
and selected execution audit requirements.

Instruction-level guardrails cover physician confirmation,
mandatory orchestration, grounded narrative generation,
artifact ownership, error handling, escalation, and
the prohibition against autonomous clinical approval.

Stop execution on integrity failures. Preserve unresolved
clinical findings for physician review.

Patient confirmation is not independently authenticated.
The verifier does not establish semantic or clinical accuracy.
The drug reference is illustrative. Artifact hashes and
execution traces are not tamper-proof access controls.

A clean verification report or execution audit does not
establish clinical correctness or authorization to discharge.

This skill is for synthetic training exercises only.