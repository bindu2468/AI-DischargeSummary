# Chart retrieval

## Purpose

Retrieve the confirmed patient's synthetic chart,
initialize the case working directory, and establish
the provenance of the patient record.

## Preconditions

Before retrieving a chart:

- Patient identification must be complete.
- The physician must explicitly confirm the
  patient's full name and patient ID.
- The confirmed patient ID must be available.
- A dedicated case working directory must be selected.

Never retrieve a chart based solely on a name
similarity score or an unconfirmed candidate.

## Tool

Run from the installed skill directory:

    uv run --script scripts/fetch_chart.py \
      --patient-id "<confirmed-patient-id>" \
      --workdir "$CASE_DIR"

Use the physician-confirmed patient ID.

Use the same case working directory throughout
the remaining discharge summary workflow.

## Interpret the response

Inspect the following returned fields:

- ok: Whether the script executed successfully.
- patient_id: The retrieved patient's identifier.
- name: The retrieved patient's full name.
- admitted: Admission timestamp.
- discharged: Discharge timestamp.
- chart: Location of the retrieved working chart.
- next: The next workflow operation.

Verify that the returned patient ID matches the
physician-confirmed patient ID.

If the patient identity does not match, stop
execution and report the discrepancy.

## Generated artifacts

The chart retrieval script creates or updates:

| Artifact | Purpose |
|---|---|
| chart.json | Byte-for-byte copy of the source chart |
| case.json | Patient ID and original source path |
| trace.jsonl | Chart retrieval execution event |

Treat these artifacts as script-owned.

Never manually create, modify, or replace them.

## Data provenance

The case metadata identifies the original source
chart and the patient associated with the case.

Preserve this information for downstream
integrity verification.

The supporting CaseGuard checks whether the
working chart matches the original source chart.

Never modify either chart to bypass this check.

## Patient isolation

Do not reuse an existing case working directory
for a different patient.

The chart retrieval script refuses execution when
the existing case metadata belongs to another
patient.

For a genuinely new case, use a dedicated
working directory.

Do not create replacement case directories to
bypass verification limits or conceal failures.

## Error handling

If chart retrieval fails:

- Stop the workflow.
- Report the returned error.
- Do not proceed to medication reconciliation.
- Do not fabricate a patient chart.
- Do not modify case metadata to bypass
  patient isolation checks.
- Do not substitute another patient's record.

## Completion criteria

Chart retrieval is complete only when:

- The script executes successfully.
- The returned patient ID matches the confirmed ID.
- The working chart has been retrieved.
- Case metadata has been established.
- The retrieval event has been recorded.

Proceed to Step 2: Medication reconciliation.

## Safety limitations

The retrieval script requires a patient ID but
does not independently authenticate physician
confirmation.

Chart integrity checks assume that the original
source and case metadata remain trustworthy.

The current source adapter uses synthetic JSON
charts, not a production EHR integration.