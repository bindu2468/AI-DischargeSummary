# Patient identification

## Purpose

Identify the intended patient from the physician's
request and obtain explicit confirmation before
retrieving any patient chart.

## Tool

Run from the installed skill directory:

    uv run --script scripts/find_patient.py --name "<name>"

Use the name supplied by the physician without
inventing or silently correcting the patient's identity.

## Interpret the response

Inspect the following returned fields:

- ok: Whether the script executed successfully.
- query: The original search input.
- matches: The list of matching patient candidates.
- patient_id: The candidate's unique identifier.
- name: The candidate's full name.
- score: The name similarity score.
- exact: Whether the match is exact.
- next: The required next action.

A similarity score is not a probability that the
candidate is the intended patient.

## Decision rules

### No matching candidates

Inform the physician that no matching patient was found.

Request the patient's full name or patient ID.

Do not invent a patient identity or retrieve a chart.

### One matching candidate

Present the candidate's full name and patient ID.

Request explicit physician confirmation, even when
the match is exact.

Do not automatically select the candidate.

### Multiple matching candidates

Present the matching candidates with sufficient
identifying information to distinguish them.

Ask the physician to confirm the intended patient's
full name and patient ID.

Never select a candidate based solely on the highest
similarity score.

## Example

Physician:

    Let's get ready to discharge Brendon.

Patient search result:

    Name: Harold Brennan
    Patient ID: RB-1042
    Similarity score: 0.71
    Exact match: false

Agent:

    I found one possible patient, Harold Brennan,
    patient ID RB-1042.

    Please confirm that this is the patient you
    intend to discharge.

The agent must wait for explicit confirmation.

## Completion criteria

Patient identification is complete only when:

- The patient search has executed successfully.
- The physician has explicitly confirmed the
  intended patient's full name and patient ID.
- The confirmed patient ID is available for the
  chart retrieval step.

Proceed to Step 1 only after these conditions
have been satisfied.

## Safety limitation

Patient identification is an instruction-level
human confirmation gate.

The chart retrieval script requires a patient ID
but does not independently authenticate physician
confirmation.

Never bypass the confirmation requirement.