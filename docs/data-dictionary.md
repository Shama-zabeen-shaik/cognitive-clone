# Data Dictionary

Canonical feature schema version `1.0.0`. Generated from `apps/windows-control-surface/backend/configs/feature_schema.v1.yaml` by `apps/windows-control-surface/backend/scripts/generate_data_dictionary.py` — edit the YAML, not this file.

| Field | Group | Type | Unit | Range / values | Role | Availability | Description |
|---|---|---|---|---|---|---|---|
| `participant_id` | identifier | string | — | — | Identifier | required | Pseudonymous participant identifier. Never a real name. |
| `session_id` | identifier | string | — | — | Identifier | required | Identifier for a contiguous recording session for a participant. |
| `window_start` | identifier | datetime | — | — | Identifier | required | ISO-8601 UTC start of the aggregation window. |
| `window_end` | identifier | datetime | — | — | Identifier | required | ISO-8601 UTC end of the aggregation window. |
| `source_mode` | identifier | string | — | live, recorded, simulated | Metadata | required | Provenance of the underlying signals for this row. |
| `schema_version` | identifier | string | — | — | Metadata | required | Canonical schema version this row was produced against. |
| `typing_rate` | laptop | float | chars_per_min | [0, 400] | Input | required | Mean typing throughput within the window. |
| `typing_error_rate` | laptop | float | ratio | [0, 1] | Input | required | Backspace/correction keystrokes as a ratio of total keystrokes. |
| `mouse_distance` | laptop | float | px | [0, 500000] | Input | required | Cumulative mouse cursor travel distance within the window. |
| `mouse_click_count` | laptop | int | count | [0, 5000] | Input | required | Mouse click count within the window. |
| `idle_ratio` | laptop | float | ratio | [0, 1] | Input | required | Fraction of the window with no keyboard/mouse activity. |
| `application_switch_count` | laptop | int | count | [0, 500] | Input | required | Number of foreground-application switches within the window. |
| `context_switch_rate` | laptop | float | per_min | [0, 60] | Input | required | Application/context switches per minute. |
| `continuous_work_minutes` | laptop | float | minutes | [0, 720] | Input | required | Minutes of continuous active work leading into this window. |
| `minutes_since_break` | laptop | float | minutes | [0, 720] | Input | required | Minutes elapsed since the participant's last detected break. |
| `phone_unlock_count` | phone | int | count | [0, 200] | Input | optional | Phone unlock events within the window. |
| `phone_screen_minutes` | phone | float | minutes | [0, 60] | Input | optional | Minutes the phone screen was active within the window. |
| `notification_count` | phone | int | count | [0, 200] | Input | optional | Notifications received within the window. |
| `notification_interaction_count` | phone | int | count | [0, 200] | Input | optional | Notifications the participant interacted with within the window. |
| `phone_motion_level` | phone | float | unitless | [0, 1] | Input | optional | Derived phone motion/handling intensity, unitless. |
| `person_present_ratio` | vision | float | ratio | [0, 1] | Input | optional | Fraction of the window a person was detected present (no identity). |
| `slouch_score_mean` | vision | float | unitless | [0, 1] | Input | optional | Mean derived slouch/posture-deviation score. Not a stress measurement. |
| `head_forward_score_mean` | vision | float | unitless | [0, 1] | Input | optional | Mean derived forward-head-posture score. |
| `posture_variability` | vision | float | unitless | [0, 1] | Input | optional | Variability of posture score within the window. |
| `restlessness_score` | vision | float | unitless | [0, 1] | Input | optional | Derived movement/fidgeting score from vision-only features. |
| `away_from_desk_ratio` | vision | float | ratio | [0, 1] | Input | optional | Fraction of the window the participant was away from the desk. |
| `screen_distance_mean_cm` | arduino | float | cm | [0, 200] | Input | optional | Mean uncalibrated proximity estimate within the window, converted from millimetres. Not a calibrated screen-distance measurement. |
| `screen_distance_min_cm` | arduino | float | cm | [0, 200] | Input | optional | Minimum uncalibrated proximity estimate within the window, converted from millimetres. Not a calibrated screen-distance measurement. |
| `too_close_ratio` | arduino | float | ratio | [0, 1] | Input | optional | Fraction of uncalibrated proximity estimates below the configured reference threshold; not ergonomic guidance. |
| `ambient_temperature_mean_c` | arduino | float | celsius | [-10, 50] | Input | optional | Mean ambient temperature reading within the window. |
| `knob_self_report` | arduino | float | unitless_0_10 | [0, 10] | Input | optional | Optional manual self-report dial (0-10) the participant may set on the physical knob. Used as one input signal only; never copied directly into overload_label/fatigue_label/focus_decline_label (see docs/ml-workflow.md, "Leakage prevention"). |
| `accepted_intervention` | intervention_feedback | bool | — | — | Input | optional | Whether an intervention was accepted within the window. Excluded from the default training feature groups for the three classifiers because it is a downstream outcome of the state estimate, not a leading signal (see feature_groups.default_training_exclude below). |
| `dismissed_intervention` | intervention_feedback | bool | — | — | Input | optional | Whether an intervention was dismissed within the window. Excluded by default (see accepted_intervention). |
| `helpful_feedback` | intervention_feedback | bool | — | — | Input | optional | Post-intervention helpfulness feedback, if given. Excluded by default (see accepted_intervention). |
| `heart_rate_mean` | watch | float | bpm | [30, 220] | Input | optional | Mean heart rate within the window, if a watch is worn and paired. |
| `heart_rate_delta_from_baseline` | watch | float | bpm | [-100, 100] | Input | optional | Heart rate deviation from the participant's rolling baseline. |
| `heart_rate_variability` | watch | float | ms | [0, 300] | Input | optional | Derived HRV estimate within the window, if available. |
| `movement_level` | watch | float | unitless | [0, 1] | Input | optional | Derived watch-side movement intensity. |
| `wear_detected_ratio` | watch | float | ratio | [0, 1] | Input | optional | Fraction of the window the watch detected it was being worn. |
| `meeting_within_15_minutes` | context | bool | — | — | Input | optional | Whether a calendar meeting starts within 15 minutes of window_end. |
| `time_of_day_sin` | context | float | — | [-1, 1] | Input | required | sin() cyclical encoding of time-of-day at window_end. |
| `time_of_day_cos` | context | float | — | [-1, 1] | Input | required | cos() cyclical encoding of time-of-day at window_end. |
| `workload_duration_minutes` | context | float | minutes | [0, 1440] | Input | required | Minutes elapsed since the start of the current work session/day. |
| `overload_label` | label | int | — | 0, 1 | Label | optional | Binary cognitive-overload label for this window (training only). |
| `fatigue_label` | label | int | — | 0, 1 | Label | optional | Binary mental-fatigue label for this window (training only). |
| `focus_decline_label` | label | int | — | 0, 1 | Label | optional | Binary focus-decline label for this window (training only). |

## Feature groups excluded from default training

`intervention_feedback` — these are downstream intervention-outcome fields, not leading indicators; see `feature_schema.v1.yaml` for the rationale.

