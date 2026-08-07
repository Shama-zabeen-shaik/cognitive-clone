# Privacy and Limitations

See also [`../PRIVACY.md`](../PRIVACY.md) for the project-wide privacy
principles and [`data-collection-protocol.md`](data-collection-protocol.md)
for the per-device signal list. This document covers the ML platform
specifically: what it estimates, what it doesn't, and where its limits are.

## This is not a medical device

Seventh Sense's cognitive load, fatigue risk, focus stability, and
intervention urgency scores are **probabilistic wellness/productivity
signals**, derived from calibrated binary-classifier probabilities. They do
**not** diagnose, treat, or claim to detect any medical or mental health
condition, and the application is **not a substitute for professional
medical advice**. This disclaimer is shown on every `CurrentState` API
response and on the Live State dashboard page.

## Estimates are probabilistic, not causal

- A model probability is a calibrated estimate from a specific training
  dataset and feature set — it is not a ground-truth measurement of the
  user's internal state.
- **Physiological changes have many possible causes.** An elevated heart
  rate, for example, can result from caffeine, physical activity, room
  temperature, or dozens of other factors unrelated to cognitive load. The
  models never assert single-cause claims (see the "careful language"
  section below).
- **Visual posture signals do not directly prove stress, fatigue, or focus
  loss.** Slouching or moving closer to a screen are correlated signals in
  the training data, not direct evidence of an internal state.
- **Public training datasets may not match deployment conditions.** See
  [`ml-workflow.md`](ml-workflow.md), "Public-data limitations" — a model
  trained on SWELL-KW or the committed synthetic sample reflects that
  dataset's population, devices, and task set, not necessarily yours.

## Temperature and environment terminology

- Galaxy Watch 7 temperature is presented as **wrist skin temperature** or a
  personal wrist-temperature trend. It is not relabeled as core body
  temperature and is not used to claim fever or illness.
- Arduino Thermo temperature and relative humidity describe the **room or
  workspace environment**, not the person.
- Environmental comfort bands are product-context references, not clinical
  thresholds.

## Careful language in the dashboard

The dashboard (`app/services/explanation_language.py`) always phrases
contributing signals as *signals*, never as a diagnosis or a single-cause
claim:

- **Used:** "Primary contributing signals: prolonged work duration, elevated
  context switching, and reduced screen distance."
- **Never used:** "You are stressed because your heart rate is high."

## What is simulated vs. real

Every `LiveSignalEvent`, every stored signal record, and every
`CurrentState`/intervention record carries an explicit `source_mode`:
`simulated`, `recorded`, or `live`. The dashboard always displays this as a
visible badge (e.g. "SIMULATED DATA") — simulated demonstration data is
never presented as if it were real sensor data. See
[`demo-mode-vs-live-mode.md`](demo-mode-vs-live-mode.md).

## Data handling

- **Derived features only, never raw media.** The ML platform stores
  numeric/boolean derived features (e.g. `typing_rate`, `slouch_score_mean`)
  and discrete signal events — never raw video, raw audio, or message/meeting
  content.
- **No face identity recognition.** Vision-derived fields
  (`person_present_ratio`, posture scores) are explicitly non-identifying
  per [`shared/schemas/rb3_context_frame.schema.json`](../shared/schemas/rb3_context_frame.schema.json).
- **Pseudonymous participant IDs only.** Training data uses `participant_id`
  values like `p001`; no names are stored in the canonical schema or the
  model registry.
- **Local storage by default.** Signal events, interventions, training runs,
  and model metadata are stored in a local SQLite database
  (`apps/windows-control-surface/backend/var/seventh_sense.db`, gitignored)
  and local model artifacts (`models/scoring-engine/artifacts/`, gitignored).
  Nothing is uploaded by default.
- **Retention.** No automatic expiry is implemented in this phase; all local
  data persists until deleted. See "Deleting local data" below.

## Deleting local data

```
python -m app.cli delete-local-data --confirm
```

Run from `apps/windows-control-surface/backend/` with the backend virtual
environment active. This removes the local SQLite database and all model
artifacts (`models/scoring-engine/artifacts/`, `models/scoring-engine/reports/`).

## Known model limitations

The current active research models are not production KPI evidence. In the
latest SWELL-KW evaluation, overload discrimination was meaningful by PR-AUC,
but the selected operating threshold produced poor balanced accuracy and a
high false-positive rate. Focus-decline recall was low, and the fatigue model
did not demonstrate useful recall at its selected threshold. Exact immutable
run metrics belong in the Model Registry.

Models are therefore only one capped component of contextual confidence.
Fresh device coverage, signal quality, cross-modal agreement, and personal-
baseline maturity govern whether the system may recommend support. The
dashboard calls fatigue a research signal and does not claim a validated
fatigue detector.
