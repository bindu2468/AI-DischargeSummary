# Narrative generation

## Purpose

Generate a grounded hospital course narrative for
the unsigned discharge summary.

The narrative must describe the patient's hospital
course using only facts supported by the supplied
patient notes.

## Preconditions

Before generating the narrative:

- Patient identity must be confirmed.
- Chart retrieval must be completed successfully.
- Medication reconciliation must be completed.
- The case working directory must be established.

## Tool

Run from the installed skill directory:

    uv run --script scripts/narrative_prompt.py \
      --workdir "$CASE_DIR" --llm agent

Use the same case working directory throughout
the workflow.

## Interpret the response

Inspect the following returned fields:

- ok: Whether the script executed successfully.
- system: Instructions for generating the narrative.
- user: Patient context and source notes.
- write_to: Destination for the generated narrative.
- next: The next workflow operation.

Follow the supplied system instructions and use
the patient context and notes in the user prompt.

## Narrative requirements

Generate a hospital course narrative that:

- Contains only facts supported by the supplied
  patient notes.
- Consists of four to seven sentences.
- Uses plain prose without headings.
- Ends every sentence with supporting note IDs
  in square brackets before the final period.
- Does not contain a separately generated
  medication list.

Preserve the clinical meaning of the source notes.

Do not invent diagnoses, treatments, procedures,
test results, patient outcomes, or follow-up
instructions.

## Citation requirements

Use the note IDs supplied in the patient chart.

Example citation format:

    A source-supported clinical statement [N1].

When multiple notes support a statement, include
the relevant supporting note IDs.

Never invent a note ID or attach an unrelated
citation merely to satisfy the verifier.

A citation must genuinely support the statement
being made.

## Artifact ownership

Write the generated narrative only to the
destination specified by the write_to field.

The narrative.txt file is the only clinical
content artifact that the agent may directly
generate and revise.

Treat prompt.json as a script-owned artifact.

Do not modify the patient chart, medication list,
generated prompt, or execution trace.

## Medication consistency

Do not independently prescribe or recommend
medication changes.

When describing medication-related events,
remain consistent with the source notes and
the reconciled medication list.

Do not suggest that a stopped or held medication
is active at discharge.

## Verification requirement

The generated narrative is unverified until
the designated narrative verifier evaluates it.

Do not substitute the agent's self-assessment
for deterministic verification.

After writing narrative.txt, proceed immediately
to Step 4: Narrative verification.

All subsequent narrative revisions must comply
with the verification retry policy.

## Error handling

If prompt generation fails:

- Stop the workflow.
- Report the execution error.
- Do not fabricate missing patient information.
- Do not create a narrative from memory or
  another patient's records.

## Completion criteria

Narrative generation is complete when:

- The narrative prompt script executes successfully.
- The supplied system and user prompts are used.
- The narrative follows the generation requirements.
- The narrative is written to the specified file.

Proceed to Step 4: Narrative verification.

## Safety limitations

Grounded prompting reduces but does not eliminate
the possibility of hallucination.

A valid citation does not prove that the associated
note supports the generated statement.

The hospital course narrative remains subject to
deterministic verification and physician review.