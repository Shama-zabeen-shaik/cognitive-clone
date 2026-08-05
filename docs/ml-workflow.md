# ML Workflow

This document explains the full ML training and inference workflow implemented
under [`apps/windows-control-surface/backend/`](../apps/windows-control-surface/backend/)
and [`models/scoring-engine/`](../models/scoring-engine/). See
[`data-dictionary.md`](data-dictionary.md) for the full field-level schema and
[`privacy-and-limitations.md`](privacy-and-limitations.md) for what these
estimates are and are not.

## Canonical schema

[`configs/feature_schema.v1.yaml`](../apps/windows-control-surface/backend/configs/feature_schema.v1.yaml)
is the single versioned source of truth for every field: its group (laptop,
phone, vision, arduino, watch, context, label), role (identifier/input/label/
metadata), availability (required/optional), type, unit, and documented valid
range. Every dataset adapter, the validation layer, the training pipeline, the
`/api/v1/features/schema` endpoint, and `docs/data-dictionary.md` (generated
by `scripts/generate_data_dictionary.py`) all read from this one file, so it
cannot drift.

This is a distinct, downstream layer from
[`shared/schemas/*.json`](../shared/schemas/) — those describe the raw
per-device *event* frames on the WebSocket bus (see
[`shared/protocol/websocket-events.md`](../shared/protocol/websocket-events.md)).
The canonical schema describes the *windowed, aggregated* row produced after
feature engineering. The live inference path performs that windowing itself
(`app/features/windowing.py`); the training-data adapters below consume
datasets that are already windowed at the source.

## Dataset adapters

`app/data/adapters/` implements a small adapter interface
(`DatasetAdapter.load(source_path) -> (DataFrame, MappingReport)`):

- **`GenericCanonicalCsvAdapter`** — for a CSV that already uses canonical
  column names (e.g. an export from `DemoSyntheticAdapter`, or any dataset a
  user has hand-mapped themselves).
- **`SwellKwAdapter`** — for the public SWELL-KW dataset. It does **not**
  assume one fixed column layout: it loads an explicit mapping config
  (`configs/swell_kw_mapping.yaml`), checks the raw CSV header against it, and
  fails with a specific, actionable error listing exactly which mapped
  column is missing, rather than guessing. The experimental `Condition`
  column is preserved verbatim and only becomes `overload_label` through an
  explicit, documented rule in the mapping config (`time_pressure`/
  `interruption` → positive, `neutral` → negative) — it is never silently
  treated as a self-reported stress value. SWELL-KW has no fatigue or
  focus-decline manipulation, so those labels are left unavailable rather
  than fabricated.
- **`DemoSyntheticAdapter`** — generates (or loads a cached) fully synthetic
  canonical dataset via `app/data/synthetic_generator.py`, used for
  `data/sample/demo_cognitive_state.csv` and for on-demand demo data.

Every adapter produces a `MappingReport`: which canonical fields were mapped
from which source column, which fields are unavailable for this dataset, and
any warnings — this is the feature-availability report required before
training on a new dataset.

## Leakage prevention

- **Labels are never model inputs.** `FeatureSchema.default_training_inputs()`
  excludes every `role: label` field by construction; `app/models/training.py`
  additionally drops rows with a null label before fitting.
- **`intervention_feedback` fields are excluded from the default training
  feature set** (`accepted_intervention`, `dismissed_intervention`,
  `helpful_feedback`) even though they are canonical inputs — they are
  downstream outcomes of a prior state estimate, not leading indicators. An
  operator can still opt them back in explicitly via `feature_groups_include`
  on the ML Training page, which is intentional since experimenting with that
  is sometimes useful, but the default keeps it out.
- **`knob_self_report` is a manual self-report input signal, not a label** —
  it is never copied into `overload_label`/`fatigue_label`/
  `focus_decline_label`. For SWELL-KW, labels are derived from the
  experimental condition instead (see above), never from a self-report field.
- **`app/data/validation.py`'s `target_leakage` check** flags any input
  column that is identical to a label column as a hard validation error.
- **Participant leakage risk** is flagged if a `session_id` is shared across
  more than one `participant_id` — a signal of a broken adapter/session
  identifier, not just a splitting concern.

## Split strategies

`app/features/splits.py` implements four strategies, all of which keep
temporally-adjacent rows for the same participant/session on one side of the
split — a naive random row split is never the default and is not offered:

1. **`group_by_participant`** (default) — `GroupShuffleSplit` grouped by
   `participant_id`. No participant appears in both train and test.
2. **`group_by_session`** — same, grouped by `session_id`.
3. **`chronological_session`** — sessions are ordered by their start time; the
   most recent fraction (by session count) becomes the test set. This
   respects time ordering at the session granularity.
4. **`leave_one_participant_out`** — one split per participant, each holding
   that participant out entirely; used for LOPO evaluation
   (`app/features/splits.leave_one_participant_out_splits`).

`app/data/validation.validate_split_participant_overlap()` is called after
every group-based split as a hard check.

## Algorithms

Three candidates, trained per target (`overload_binary`, `fatigue_binary`,
`focus_decline_binary`): `LogisticRegression`, `RandomForestClassifier`,
`XGBClassifier` (`configs/training.yaml`, `app/models/training.py`). No LLM is
ever used as the numerical classifier. Each is wrapped in a
`SimpleImputer(median)` → `StandardScaler` → estimator `Pipeline`, then
calibrated with `CalibratedClassifierCV` (isotonic, per
`configs/training.yaml`'s `calibration` block) so that predicted
probabilities are meaningful, not just a ranking.

After training all three for a target, the pipeline auto-activates the best
one: XGBoost is only preferred over the better of LR/RF if it improves
validation PR-AUC by at least `promotion_min_pr_auc_gain`
(`configs/training.yaml`); otherwise the best of LR/RF is activated. All
trained models remain registered and comparable — auto-activation only picks
the *default*, an operator can activate any registered model manually from
the Model Registry page.

## Metrics

`app/models/evaluation.py` computes precision, recall, F1, ROC-AUC, PR-AUC,
balanced accuracy, Brier score, confusion matrix, calibration curve, and
false positive/negative rates. Product-level metrics
(`overload_events_detected`, `missed_overload_events`,
`false_interventions_per_hour`) are approximated from the offline test split;
metrics that require live temporal event sequences and real intervention
feedback (`median_detection_delay`, `intervention_acceptance_rate`,
`post_intervention_score_change`) are explicitly listed in
`product_metrics_unavailable` rather than fabricated from a static split —
those come from the Intervention Outcomes log once real usage accumulates.

## From probabilities to dashboard scores

`app/inference/fusion.py` turns the three calibrated probabilities into the
four 0-100 dashboard scores using the documented weights in
`configs/training.yaml`'s `dashboard_score_fusion` block — a simple,
auditable linear combination, not a black box:

- `cognitive_load` = 100 × P(overload)
- `fatigue_risk` = 100 × P(fatigue)
- `focus_stability` = 100 × (1 − P(focus_decline)) — inverted, since a stable
  focus score should be *high* when decline probability is *low*
- `intervention_urgency` = weighted blend (0.5 overload + 0.3 fatigue + 0.2
  focus decline)

Live predictions are then smoothed with an exponential moving average
(`app/inference/smoothing.py`, configurable `alpha`, default 0.3 from
`configs/training.yaml`) before being shown or used to evaluate intervention
rules — a single noisy prediction never directly drives the displayed state.

## Artifact registry

`app/models/registry.py` + `app/storage/orm.py` implement a lightweight local
registry: metadata in SQLite (model ID, target, algorithm, timestamp, schema
version, dataset fingerprint + adapter, feature list, hyperparameters,
evaluation metrics, calibration method, git commit hash, active flag),
serialized artifacts (joblib) under
[`models/scoring-engine/artifacts/`](../models/scoring-engine/artifacts/)
(gitignored). `activate_model()` refuses to activate a model whose artifact
file is missing or whose schema version doesn't match the currently running
schema.

## Personalization roadmap

Not implemented in this phase (explicitly out of scope per the build spec):
per-user model fine-tuning, a contextual-bandit intervention policy, and
on-device incremental learning. The current intervention policy
(`app/inference/intervention_rules.py`) is deterministic threshold + duration
+ cooldown rules read from `configs/intervention_thresholds.yaml`; it is a
placeholder for a future personalization layer once enough real outcome data
(Intervention Outcomes log) exists to train one responsibly.

## Public-data limitations

SWELL-KW is a small, lab-collected dataset with a specific experimental
population and manipulation set; the `overload_label` derived from it is a
proxy for an experimental condition, not a clinically validated overload
measurement, and it provides no fatigue or focus-decline signal at all. Any
model trained on it should be expected to transfer imperfectly to a real
deployment's population, devices, and work patterns — this is why the
dashboard always shows the data source mode and the calibration/evaluation
metrics for the active model, so that confidence in a prediction is always
inspectable rather than assumed.

## Transitioning from simulated to real devices

The simulation engine (`app/simulation/`) and the live device path
(`POST /api/v1/signals/batch`, `WS /api/v1/live`) both feed the exact same
`LiveSignalEvent` schema and the same `LiveStateService` — a real device
integration is a drop-in replacement for the simulator's event source, not a
separate code path. See [`device-integration.md`](device-integration.md) and
[`demo-mode-vs-live-mode.md`](demo-mode-vs-live-mode.md) for the per-device
integration plan; `source_mode` on every event and on `CurrentState` is what
lets the dashboard (and any stored history) distinguish simulated, recorded,
and live data at all times.
