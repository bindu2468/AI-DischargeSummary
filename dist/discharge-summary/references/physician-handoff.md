# Physician handoff

## Purpose

Assemble an unsigned discharge summary using
the generated hospital course narrative,
deterministic medication list, verification
findings, and medication safety findings.

Prepare the draft for physician review.

## Preconditions

Before draft assembly:

- Patient identity must be confirmed.
- Chart retrieval must be completed.
- Medication reconciliation must be completed.
- Narrative generation must be completed.
- Narrative verification must be completed.
- Medication safety checking must be attempted
  through the designated script.
- All unresolved findings must be preserved.
- The same case working directory must be used.

## Tool

Run from the installed skill directory:

    uv run --script scripts/assemble_draft.py \
      --workdir "$CASE_DIR"

Do not independently assemble the discharge
summary using LLM-generated content.

## Draft integrity

The narrative used for assembly must match
the narrative that was last verified.

The deterministic medication list must remain
consistent with the source chart.

The required verification and safety artifacts
must be available.

If an integrity check fails, stop execution
and report the failure.

Never modify protected artifacts to bypass
an integrity check.

## Interpret the response

Inspect the following returned information:

- ok: Whether draft assembly succeeded.
- draft: Location of the generated draft.
- status: Unsigned draft status.
- Counts of narrative issues and safety flags.
- next: The next workflow operation.

Successful draft assembly does not constitute
clinical approval.

## Generated artifact

The assembly script creates draft.md in
the case working directory.

The generated discharge summary includes:

- Patient identification and encounter details.
- Unsigned draft designation.
- Hospital course narrative.
- Reconciled discharge medication list.
- Narrative verification findings.
- Medication safety findings or limitations.
- Physician attestation items for medication changes.
- Follow-up information.

Treat draft.md as a script-owned artifact.

The agent may read and present the document
but must never manually modify it.

## Preserve unresolved findings

Do not conceal or remove:

- Unresolved narrative verification issues.
- Medication safety flags.
- Medications that could not be checked.
- Safety checks that were not performed.
- Limitations requiring physician attention.

Do not interpret the absence of detected
issues as proof of clinical correctness.

## Physician attestation

Preserve all physician attestation items
included in the generated draft.

Never complete or mark these items on behalf
of the physician.

The physician retains responsibility for
reviewing clinical facts, medication changes,
and discharge decisions.

## Execution audit requirement

After successful draft assembly, proceed
to Step 7: Execution audit.

Do not complete normal physician handoff
until the execution audit reports a clean result.

If the execution audit reports problems,
disclose them and stop normal workflow completion.

## Final handoff

After a clean execution audit, present:

1. Confirmed patient name and patient ID.
2. Generated unsigned discharge summary.
3. Narrative verification results.
4. All unresolved verification issues.
5. Medication safety findings and limitations.
6. Execution audit result.
7. Outstanding physician review requirements.

Clearly communicate that the discharge summary
is an unsigned draft requiring physician review.

## Prohibited actions

The agent must never:

- Sign or approve the discharge summary.
- Complete physician attestations.
- Independently change medication orders.
- Authorize patient discharge.
- Release the draft directly to a patient.
- Conceal unresolved clinical concerns.
- Represent the draft as an approved document.

## Completion criteria

Draft assembly is complete when:

- The assembly script executes successfully.
- The unsigned draft has been generated.
- All findings and limitations are preserved.
- The assembly event has been recorded.

Proceed to Step 7: Execution audit.

Final workflow completion requires a clean
execution audit and physician handoff.

## Safety limitations

The generated summary is a synthetic training
artifact, not a clinically validated document.

Successful verification, medication safety
checking, and execution auditing do not establish
complete clinical correctness.

The physician retains final clinical authority.