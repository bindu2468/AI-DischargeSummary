# Medication reconciliation

## Purpose

Generate the discharge medication list by
deterministically reconciling home medications
and recorded inpatient medication events.

The agent must not independently determine
which medications the patient should continue,
stop, hold, or start.

## Preconditions

Before medication reconciliation:

- Patient identity must be confirmed.
- Chart retrieval must be completed successfully.
- The case working directory must be established.
- The working chart and case metadata must exist.

## Tool

Run from the installed skill directory:

    uv run --script scripts/reconcile_meds.py \
      --workdir "$CASE_DIR"

Use the same case working directory established
during chart retrieval.

## Deterministic reconciliation

The reconciliation implementation processes
medication events in chronological order, using
the event ID to resolve timestamp ties.

Only medication events through the discharge
timestamp are considered.

The resulting medication list reflects the
recorded medication history and final discharge
state.

Do not substitute LLM reasoning for medication
event processing or reconciliation rules.

## Medication status handling

Preserve every medication status, order, and
associated note returned by the reconciliation
script.

Do not reinterpret a held medication as an
active discharge medication.

Do not reinterpret a stopped medication as
an active discharge medication.

Do not create medication orders for medications
that do not have active discharge orders.

Never invent a medication name, dosage, route,
frequency, or treatment instruction.

## Generated artifact

The reconciliation script creates med_list.json
in the case working directory.

The medication list contains structured entries
with the following fields:

- name: Medication name.
- status: Reconciled medication status.
- order: Medication order, when applicable.
- note: Associated reconciliation information.

Treat med_list.json as a script-owned artifact.

The agent may read the medication list but
must never manually create, modify, replace,
or delete it.

## Integrity verification

The supporting CaseGuard verifies that the
working chart matches its original source.

Downstream medication list integrity checks
recompute the reconciliation result and compare
it with the stored medication list.

If an integrity check fails, stop execution
and report the failure.

Never modify the chart or medication list
to bypass an integrity check.

## Clinical authority

Medication reconciliation represents the
recorded medication history.

It is not an independent clinical prescribing
decision.

If the medication list contains an unexpected
result or a potential clinical concern, preserve
the result and bring it to the physician's
attention.

Do not independently change medication orders.

Medication safety evaluation is performed
separately during Step 5.

## Completion criteria

Medication reconciliation is complete when:

- The reconciliation script executes successfully.
- The deterministic medication list is generated.
- The medication list is saved in the case
  working directory.
- The reconciliation event is recorded in the
  execution trace.

Proceed to Step 3: Narrative generation.

## Safety limitations

The reconciliation result depends on the
accuracy and completeness of the source chart.

Successful reconciliation does not establish
that every medication order is clinically
appropriate or safe.

The physician retains final clinical authority.