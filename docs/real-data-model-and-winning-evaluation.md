# Real-data, model, and winning-evaluation plan

This is the execution contract for moving Seventh Sense from a reliable demo
baseline to a commercially credible, Snapdragon-native product. It separates
what is measured today from what still needs evidence. Synthetic results must
never be presented as real-world accuracy.

## The live path

1. The UNO Q MCU samples Buttons, Knob, Distance, and Thermo modules. Filtering,
   deadbands, debounce, and heartbeats keep noise and traffic bounded.
2. App Lab Python assigns an event ID, boot-session ID, monotonic sequence,
   timestamp, unit, quality, firmware version, device ID, and `source_mode=live`.
   It batches events and retries transient failures without blocking the MCU.
3. The Windows control surface accepts the batch on the laptop LAN endpoint.
   Device-native events are persisted for audit and converted into canonical
   model units by an explicit normalization layer:

   | UNO Q event | Canonical model signal | Transformation |
   |---|---|---|
   | `distance.mm` | `screen_distance_cm` | millimetres / 10 |
   | `thermo.celsius` | `ambient_temperature_mean_c` | identity |
   | `knob.intensity` | `knob_self_report` | 0-100 / 10 |
   | `button.helpful` | intervention outcome | never a state-model input |
   | `button.not_helpful` | intervention outcome | never a state-model input |
   | `thermo.humidity` | retained context | excluded until schema/training support exists |

4. The feature service aggregates timestamped canonical values into 60-second
   windows with a 30-second stride. Optional-device features remain missing
   when unavailable; they are not invented.
5. Three calibrated classifiers estimate overload, fatigue, and focus decline.
   Their probabilities are fused, smoothed, and evaluated by a cooldown-aware
   intervention policy.
6. The backend broadcasts both `dashboard.state` and the curated
   `signals.model-inputs` snapshot over the existing WebSocket. The UI shows
   human-readable context, freshness, confidence, explanations, and whether
   the data is LIVE, RECORDED, or SIMULATED.
7. The response to the UNO Q batch carries the physical state command. App Lab
   queues it back onto the bridge-safe main loop, where Pixels/Buzzer execute
   it. Button feedback closes the outcome loop.

HTTP batching at the device edge and WebSocket fan-out at the control surface
are intentional. The sensor must receive an acknowledgement and tolerate a
temporarily absent laptop; every open dashboard needs low-latency state fan-out.

## Data quality gates

Every live session must record these gates before its rows are eligible for
training:

- schema and firmware version;
- unique event ID and monotonic sequence within a boot session;
- source mode and device identity;
- timestamp validity and measured clock skew;
- valid unit/range, finite value, and signal-quality score;
- duplicate, out-of-order, retry, drop, and missingness rates;
- per-device freshness and disconnect duration;
- consent version, retention policy, and pseudonymous participant/session IDs.

The model must be tested under missing-device combinations. Confidence must
fall when key modalities disappear; median imputation must not be interpreted
as evidence that a sensor was present.

## Training strategy

### Tier 0: engineering baseline

The committed synthetic dataset is for schema, pipeline, UI, and regression
testing only. The 2026-08-05 run trained 1,644 rows across 34 candidate
features and activated one model per target. Its PR-AUC values are approximately
0.522 (overload), 0.125 (fatigue), and 0.351 (focus decline). These numbers do
not establish real-world performance.

### Tier 1: public-data pretraining

Use explicitly licensed datasets through versioned adapters. SWELL-KW can
support an overload proxy, but cannot honestly supply fatigue or focus labels.
Record dataset provenance, mapping, exclusions, population limits, and license
in every model record.

### Tier 2: controlled opt-in collection

Run a repeatable protocol with neutral work, interruption/context-switch work,
time-pressure work, and a recovery period. Collect only derived signals. Obtain
brief independent self-reports at planned checkpoints and record task outcomes;
do not infer medical states. Keep intervention feedback and any value used as a
label out of that prediction row.

The hackathon evidence set should include every team member across repeated
sessions and device-dropout conditions. It is product validation, not a claim
of population generalization.

### Tier 3: commercial study

Expand to a demographically reviewed, consented cohort across work styles,
times of day, environments, and longitudinal sessions. Freeze a participant-
held-out test cohort before model selection. Maintain dataset/model cards,
lineage, deletion support, access controls, and signed artifacts.

### Model architecture

Use a compact, multi-task tabular temporal fusion model for deployable inference,
not an LLM as the state classifier. It should contain:

- modality-specific encoders plus missingness masks;
- a shared temporal representation;
- calibrated heads for overload, fatigue, and focus decline;
- uncertainty/out-of-distribution detection and abstention;
- a local per-user baseline/calibration layer;
- a separate intervention policy learned only from consent and outcome data.

Logistic regression, random forest, and XGBoost remain valuable baselines. A
larger model is promoted only if participant-held-out accuracy, calibration,
latency, energy, and stability all justify it.

## Evaluation and promotion gates

Offline model gates:

- participant-held-out PR-AUC and ROC-AUC per target;
- balanced accuracy, precision, recall, F1, and confusion matrix;
- Brier score, expected calibration error, and reliability curve;
- subgroup and device-availability slices;
- leave-one-participant-out variance and confidence intervals;
- ablation value of each device and sensor group;
- robustness to missing, stale, noisy, and out-of-order inputs.

Live product gates:

- false interventions per active hour;
- missed high-load episodes and median detection lead time;
- intervention acceptance and helpfulness rates;
- post-intervention score and task-outcome change;
- end-to-end p50/p95/p99 sensor-to-dashboard and sensor-to-Pixels latency;
- sustained events/second, reconnect recovery, drop rate, CPU/RAM, and energy;
- cold-start time and packaged-install success on a clean Copilot+ PC.

No candidate becomes active from PR-AUC alone. Promotion requires passing
accuracy, calibration, false-alert, robustness, latency, and privacy gates
against the currently active model.

## Qualcomm, AI Hub, QUAD, and Cirrascale roles

- **Snapdragon X Elite laptop:** private live inference, personalization,
  orchestration, WebSocket service, dashboard, and physical-response loop.
- **QAIRT/QNN:** the production runtime for the compact ONNX/QNN artifact on
  the Hexagon NPU. QAIRT/QNN 2.32.6 has now generated and executed the FP16
  context binary on this laptop's SC8380XP Hexagon HTP. A 64-case missing-data
  accuracy gate passed with zero decision flips; basic profiling measured
  0.078 ms accelerator execution and 3.475 ms QNN NetRun execution including
  RPC/runner overhead. Power and resident-session performance remain open.
- **QUAD:** detect, convert/quantize, profile, compare CPU/GPU/NPU, orchestrate,
  and generate the runnable integration. Hosted detection describes the hosted
  server unless a local-device profile is explicitly run; it is not proof of
  this laptop's performance.
- **Qualcomm AI Hub:** compilation/quantization and target-device compatibility
  for the exportable model when the selected route needs hosted artifacts.
- **Cirrascale / Cloud AI 100:** reproducible population-scale training,
  hyperparameter search, and batch evaluation on de-identified, consented
  feature tables. Raw personal streams do not become a cloud dependency for
  the core product.

The final Technical Implementation evidence must contain real CPU-versus-NPU
latency, memory, throughput, and energy measurements with model hash, runtime,
device, power mode, warm-up, run count, and percentile methodology.

## Rubric scorecard

| Official category | Points | Evidence required | Current status |
|---|---:|---|---|
| Technical Implementation | 40 | live multi-device loop, verified NPU artifact, measured latency/energy/resources, reliability | Live phone/UNO Q paths plus local SC8380XP QNN generation, 64-case accuracy gate, and basic accelerator/NetRun latency are verified; power, memory/utilization, and resident-session CPU/NPU comparison remain |
| Application Use Case and Innovation | 25 | meaningful problem, multi-device advantage, personal/physical intervention, premium UX | Strong architecture and premium dashboard; physical round trip must be recorded on the real board |
| Deployment and Accessibility | 20 | clean-machine install, runnable Copilot+ PC app, simple setup/use, graceful fallback | Dev setup exists; native Windows packaging script is still a placeholder and is a release blocker |
| Presentation and Documentation | 15 | five-minute causal story, readable code/docs, test evidence, honest limitations | Broad documentation and 50 passing backend tests; final measured demo evidence and concise judge script still required |

The required demo proof is one unbroken trace: a real UNO Q event with
`source_mode=live`, its canonical feature change, a changed model state or
confidence, the WebSocket dashboard update, the returned physical command,
and the user's helpful/not-helpful feedback in the intervention outcome log.
