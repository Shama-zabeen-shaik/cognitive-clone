# Watch PPG Heart-Rate POC

## Decision

Use an on-watch, replaceable PPG-to-BPM estimator for bring-up, with strict
motion and signal-quality rejection. Do not revive the deprecated QC algorithm
or claim production accuracy without a new reference-device evaluation.

The implementation is intentionally split into:

1. `PpgSensorAdapter` — discovers and decodes the Aspen raw PPG callback.
2. `PpgHeartRateEstimator` — consumes timestamped optical and accelerometer
   samples and returns BPM, trend, baseline deviation, quality, and status.
3. `WatchSensingService` — displays absolute BPM locally and sends only derived,
   privacy-bounded features.

The current adapter supports raw PPG published through Android SensorManager.
The sensor POC must still provide the proprietary Aspen API/JAR/AAR and callback
contract if the samples do not appear there.

## POC algorithm

The Kotlin estimator uses a bounded 12-second in-memory window:

- validate timestamps and infer sample rate;
- remove the slow DC component with a moving-average detrend;
- smooth high-frequency noise;
- detect adaptive-threshold pulse peaks;
- estimate BPM from the median valid inter-beat interval;
- reject implausible BPM, irregular pulse intervals, flat waveforms, missing
  samples, and high accelerometer motion;
- update trend and personal baseline only after an estimate passes all gates.

This is a repository-native POC, not a port of the deprecated QC code or a
claim that a generic peak detector meets wrist-wearable accuracy targets.

## Why not drop in a Python library

HeartPy and several research toolkits are useful offline benchmarks, but their
Python runtimes are a poor fit for this small Android watch application.
Research also consistently identifies wrist-motion contamination as the hard
part of PPG heart-rate estimation. TAPIR explicitly combines PPG with
accelerometry, while a resource-constrained time-domain study rejects motion
segments before pulse calculation:

- [HeartPy validation and software description](https://openresearchsoftware.metajnl.com/articles/241)
- [TAPIR: robust ambulatory PPG heart-rate tracking](https://pubmed.ncbi.nlm.nih.gov/33019324/)
- [Time-domain PPG HR for resource-constrained wearables](https://pmc.ncbi.nlm.nih.gov/articles/PMC7146569/)
- [PPG-beats open beat-detector benchmarking framework](https://ppg-beats.readthedocs.io/)

These are evaluation references, not evidence that the current estimator has
their reported accuracy.

## Aspen contract required from sensor POC

Before physical activation, record all of the following:

- API artifact and license: AAR/JAR/native library plus redistribution terms;
- callback class/method and required permissions;
- sensor name/string type, LED wavelength, and channel order;
- sample units, ADC range, sample rate, timestamp clock, and batching behavior;
- invalid/contact/saturation flags and gain-control behavior;
- whether PPG and accelerometer timestamps share a clock;
- supported foreground/background duty cycle and expected power impact.

Once known, the adapter should map the selected optical channel and timestamp
to `PpgHeartRateEstimator.addPpgSample()`. Raw samples must not enter the socket
queue, logs, analytics, or backend protocol.

## Accuracy gate

Do not promote the POC based on synthetic tests or a visual comparison. Run a
time-synchronized study against an ECG-quality chest strap/reference across:

- seated rest, standing, walking, typing, arm movement, and recovery;
- multiple watch fits, wrists, skin tones, temperatures, and participants;
- low/high perfusion and deliberate sensor displacement;
- start-up time, dropout recovery, and sustained operation.

Pre-register the KPI with the sensor/QC team. At minimum report per-condition
MAE, median absolute error, 95th-percentile absolute error, coverage, false
accept rate during bad signal, and time-to-first-valid-BPM. A rejected window is
preferable to a confident wrong value. If the agreed KPI is missed, keep HR
`unavailable` and evaluate a validated vendor library or a stronger
accelerometer-aware open implementation offline before another on-watch port.
