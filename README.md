# SupportVectors AI Labs: AI Agents Interview Drill 01

## The Discharge Summary: starter kit

You have 45 minutes. This kit is the Technical stream's build step. The leadership stream writes the decision memo in the handout instead, and stops at the line marked in it.

> **Caveat emptor.** This is a drill for AI-systems interviews, and nothing more. Riverbend Community Hospital, its patients, its drug table and every number in it are invented or illustrative; the dose limits and the one interaction in `data/drug_reference.json` have not been checked by a pharmacist. This code is not a specification for a production system, and passing its tests proves only that you passed its tests. A design interview wants to see how you think, not a production-grade solution. A real clinical system needs clinicians, pharmacists, compliance officers and months of shadow testing. Please don't deploy it on a real patient.

Never put real patient data into this kit or send it to any model endpoint.

### Setup (2 minutes)

```bash
uv sync                  # installs Python 3.12+ if you need it
uv run pytest            # 33 failed, 50 passed: that is your starting point
uv run discharge data/brennan.json   # fails until task 1 is done
```

The 50 that pass from the start check the parts already built (`test_chart.py`, `test_llm.py`, `test_casefile.py`, most of `test_skill.py`, the house-rule gate in `test_house_rules.py`, and a few given helpers). Every method in the kit takes keyword arguments only, so call `Reconciler(chart=chart).reconcile()`. Keep your own helpers the same way.

### What is already built

| File | What it does |
|---|---|
| `chart.py` | The source-adapter boundary: one normalized chart (home meds, order events, notes, follow-up), whatever EMR it came from |
| `llm.py` | `MockLLM` (offline, deterministic, the default) and `OpenRouterLLM` (stretch) |
| `draft.py` | The prompt, plus assembly of the final draft for physician review, with an attestation checkbox for every medication change |
| `safety.py` | Dose-range and interaction checks (optional Task 3), against `data/drug_reference.json` |
| `cli.py` | `uv run discharge <chart.json> [--llm mock\|openrouter] [--verbose]` |
| `patients.py`, `casefile.py`, `skillkit.py` | What the skill's scripts share: finding a patient by name, the case folder and its trace, and the guard that refuses edited files |
| `skills/discharge-summary/` | The take-home skill: a skeleton `SKILL.md`, two finished scripts and six stubs |
| `bundle-builder.sh` | Builds the skill into `dist/` as a self-contained folder and zip |
| `tests/` | One file per task, plus `test_chart.py`, `test_llm.py`, `test_draft.py`, `test_casefile.py`, `test_skill.py` and `test_house_rules.py` |

The design is already decided: an LLM writes only the hospital-course narrative. Everything a patient acts on (medications and follow-up) comes from structured data. A verifier reads the narrative before a physician does.

### Task 1: medication reconciliation (`medrec.py`), about 25 minutes

Implement `Reconciler.active_at_discharge` and `Reconciler.reconcile`. Construct it around the chart: `Reconciler(chart=chart)`. The numbered rules are in the docstrings. Raise `UnknownActionError` for an action you do not recognize.

```bash
uv run pytest tests/test_medrec.py
```

Watch out for:

- Events in `delgado.json` are out of order.
- Metformin is held, then restarted.
- An order entered after discharge must be ignored.

### Task 2: the narrative verifier (`verify.py`), about 20 minutes

Implement `NarrativeVerifier.verify`. Construct it around the chart and the medication list: `NarrativeVerifier(chart=chart, med_list=med_list)`. The mock draft for Harold Brennan contains three planted errors. Your verifier must catch exactly those three and raise no false alarm on either patient.

```bash
uv run pytest tests/test_verify.py
uv run discharge data/brennan.json
```

### Optional Task 3 (take-home): dose and interaction checks (`safety.py`)

Only if Tasks 1 and 2 pass. Implement `DrugSafety.check_medications` from its docstring rules: flag daily doses above the reference maximum, drug pairs that interact, and pairs where one drug is on hold (whoever restarts it must be warned). A drug the reference does not cover is reported as NOT_CHECKED, never silently passed. `DrugSafety` holds the `DrugReference` it checks against.

`data/drug_reference.json` is **illustrative only**. It was invented for this exercise and is not a clinical reference.

```bash
uv run pytest tests/test_safety.py
```

### Done?

When `uv run pytest tests/test_medrec.py tests/test_verify.py` shows 19 passed, you are done for the evening. `uv run pytest` then shows 66 passed and 17 failed: the 17 are the take-home (Task 3 and the skill). With Task 3 it is 76 passed; with the skill too, 83 passed. Then think about these:

1. Sentence 6 cites a real note, [N4], and your verifier is satisfied. Does N4 actually support that sentence? What check would catch this, and what would it cost?
2. A physician signs 98% of drafts in under 5 seconds. Is that success?
3. The draft asks for an attestation on every medication change but none for unchanged medications. Why not ask for all of them?

### Stretch: a real model

Use synthetic charts only.

```bash
export OPENROUTER_API_KEY=...   OPENROUTER_MODEL=<model id>
uv run discharge data/brennan.json --llm openrouter
```

Requests ask OpenRouter for zero-data-retention endpoints only (`provider.zdr = true`), at temperature 0 with a fixed seed. Add `--verbose` to log the model, seed and latency of each call. Run it three times. Does the verifier's verdict change between runs?

### Take-home: the same pipeline as a skill

At the start of the evening you saw the finished skill at work: *"Let's get ready to discharge Brendon."* Now build it. The summary is a skill with sub-skills (confirm the patient, fetch the chart, reconcile, write, verify, check, assemble), packaged to the [Agent Skills specification](https://agentskills.io/specification) so that the same folder runs in Claude Code and in Hermes.

What you have:

| Where | What |
|---|---|
| `skills/discharge-summary/SKILL.md` | A skeleton: valid frontmatter, and the questions your instructions must answer |
| `skills/discharge-summary/scripts/` | `find_patient.py` and `fetch_chart.py` finished, as worked examples; six stubs with numbered rules in their docstrings |
| `src/discharge/patients.py`, `casefile.py`, `skillkit.py` | The plumbing the scripts share: finding a patient by name, the case folder and its trace, and the guard that refuses edited files |
| `bundle-builder.sh` | Builds `dist/discharge-summary/`: your skill plus the package and the synthetic charts, checked against the specification |

What to do:

1. **Finish the six scripts.** `uv run pytest tests/test_skill.py` checks each one, including the ways an agent might cheat: an edited medication list, an edited chart, a narrative changed after verification, a fourth attempt.
2. **Write `SKILL.md`,** and put any sub-skills in `references/`. The skeleton says how to lay it out.
3. **Build and install it:**

   ```bash
   ./bundle-builder.sh
   mkdir -p ~/.claude/skills ~/.hermes/skills
   cp -R dist/discharge-summary ~/.claude/skills/     # Claude Code
   cp -R dist/discharge-summary ~/.hermes/skills/     # Hermes Agent
   ```

4. **Try it.** Start a new session in an empty folder and say *"Let's get ready to discharge Brendon."* Then run `scripts/audit_trace.py` on the case folder the agent made. Parity means it behaves as the demo did, in both agents, and the audit is clean.

You can also run the whole pipeline with no agent at all, the mock model writing the narrative:

```bash
S=dist/discharge-summary/scripts; W=discharge-work/RB-1042
uv run --script $S/find_patient.py --name "Brendon"
uv run --script $S/fetch_chart.py --patient-id RB-1042 --workdir $W
for step in reconcile_meds "narrative_prompt --llm mock" verify_narrative check_safety assemble_draft audit_trace; do
  set -- $step; uv run --script $S/$1.py "${@:2}" --workdir $W
done
```

Our solution, the finished skill included, comes out on Monday 7 December with the other take-home answers. Argue about yours in the Discord thread first.

### House checks

The kit follows the rule bundle in `.cursor/rules` (`kernel-research-gold-standard` 1.1.0): keyword-only arguments, absolute imports, at most two levels of nesting, Google-style docstrings, 100-column lines, strict typing, and `loguru` rather than `print`. Your code is welcome to follow them too. The gates below are configured in `pyproject.toml`. They run clean on the reference solution. This starter kit's task tests stay red, and coverage stays under 90%, until you implement the tasks.

```bash
uv run ruff check .            # imports, naming, docstrings, complexity, nesting, line length, no print
uv run ruff format --check .   # formatting
uv run mypy                    # strict typing: src, tests, skills and tools
uv run pytest                  # includes tests/test_house_rules.py
uv run pytest --cov            # fails under 90% (configured in pyproject.toml)
```

`tests/test_house_rules.py` checks what Ruff does not (and `tests/test_skill.py` applies the same checks to `skills/` and `tools/`): the file header, keyword-only parameters, the closing marker on runnable scripts, and Google `Args` / `Returns` / `Raises` sections once a public docstring uses those sections. A positional parameter is allowed only when the comment directly above the function says `positional by` and names the protocol that requires it. A line over 100 characters is allowed only for that script marker, or with `# noqa: E501` and a reason.

---
Copyright (c) 2026 SupportVectors AI Labs, Fremont, California. All rights reserved.
For the personal use of drill participants only. Not to be copied, shared, or used for training without written permission.
