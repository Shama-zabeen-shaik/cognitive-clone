export type SourceMode = "live" | "recorded" | "simulated";

export interface ContributingFactor {
  feature: string;
  display_label: string;
  direction: "increases" | "decreases";
}

export interface ConfidenceBreakdown {
  modality_coverage: number;
  signal_quality: number;
  cross_modal_support: number;
  baseline_maturity: number;
  model_support: number;
  fresh_modalities: number;
  expected_modalities: number;
}

export interface LiveEvidence {
  device_type: string;
  category: string;
  label: string;
  display_value: string;
  statement: string;
  tone: "supportive" | "neutral" | "attention";
  freshness_seconds: number | null;
}

export interface DeviceMetric {
  label: string;
  value: string;
  tone: "supportive" | "neutral" | "attention";
}

export interface DeviceContribution {
  device_type: string;
  device_name: string;
  role: string;
  connected: boolean;
  status: "live" | "stale" | "offline" | "local";
  freshness_seconds: number | null;
  metrics: DeviceMetric[];
}

export interface SupportRecommendation {
  mode: string;
  title: string;
  message: string;
  available: boolean;
  requires_consent: boolean;
}

export interface EdgeProof {
  processing_mode: string;
  cloud_calls: number;
  inference_latency_ms: number | null;
  privacy_summary: string;
}

export interface SupportActionResponse {
  mode: string;
  started_at: string;
  results: Array<{
    target: string;
    status: "dispatched" | "unavailable" | "failed";
    detail: string;
    command_id: string | null;
  }>;
  local_only: boolean;
}

export interface CurrentState {
  cognitive_load: number;
  fatigue_risk: number;
  focus_stability: number;
  intervention_urgency: number;
  state_label: string;
  confidence: number;
  confidence_breakdown: ConfidenceBreakdown;
  orchestration_phase: "observing" | "context_assembling" | "pattern_confirmed" | "support_ready" | "support_active" | "recovery_observed";
  source_mode: SourceMode;
  active_devices: string[];
  signal_freshness_seconds: Record<string, number>;
  top_contributing_factors: ContributingFactor[];
  live_evidence: LiveEvidence[];
  device_contributions: DeviceContribution[];
  support_recommendation: SupportRecommendation;
  edge_proof: EdgeProof;
  current_intervention_id: string | null;
  recovery_status: string | null;
  generated_at: string;
  disclaimer: string;
}

export interface StateHistoryPoint {
  timestamp: string;
  cognitive_load: number;
  fatigue_risk: number;
  focus_stability: number;
  intervention_urgency: number;
  source_mode: SourceMode;
}

export interface StateHistory {
  points: StateHistoryPoint[];
}

export type WorkweekProvenance = "live" | "research" | "pending";

export interface WorkweekDay {
  date: string;
  day_label: string;
  provenance: WorkweekProvenance;
  status_label: string;
  source_label: string;
  primary_label: string;
  primary_score: number | null;
  posture_score: number | null;
  heart_rate_mean: number | null;
}

export interface WorkweekOverview {
  week_start: string;
  week_end: string;
  days: WorkweekDay[];
  research_source: {
    title: string;
    doi: string;
    version: string;
    license: string;
    dataset_fingerprint: string;
    disclaimer: string;
  } | null;
  disclaimer: string;
}

export interface ModelInputSnapshot {
  features: Record<string, number | boolean>;
  source_mode?: SourceMode;
  generated_at?: string;
}

export interface FeatureFieldSpec {
  name: string;
  group: string;
  dtype: string;
  role: "identifier" | "input" | "label" | "metadata";
  availability: "required" | "optional";
  unit: string | null;
  min: number | null;
  max: number | null;
  allowed_values: unknown[] | null;
  aggregatable: boolean;
  description: string;
}

export interface FeatureSchemaResponse {
  version: string;
  groups: Record<string, Record<string, unknown>>;
  default_training_exclude_groups: string[];
  fields: FeatureFieldSpec[];
}

export interface EvaluationMetrics {
  precision: number | null;
  recall: number | null;
  f1: number | null;
  roc_auc: number | null;
  pr_auc: number | null;
  balanced_accuracy: number | null;
  brier_score: number | null;
  false_positive_rate: number | null;
  false_negative_rate: number | null;
  confusion_matrix: number[][] | null;
  calibration_curve: { mean_predicted: number[]; fraction_positive: number[] } | null;
  unavailable_metrics: string[];
  product_metrics: Record<string, number | null>;
  product_metrics_unavailable: string[];
}

export interface ModelMetadata {
  model_id: string;
  run_id: string;
  target: string;
  algorithm: string;
  training_timestamp: string;
  schema_version: string;
  dataset_fingerprint: string;
  dataset_adapter: string;
  feature_list: string[];
  hyperparameters: Record<string, unknown>;
  evaluation_metrics: EvaluationMetrics;
  artifact_path: string;
  calibration_method: string | null;
  git_commit_hash: string | null;
  active: boolean;
}

export interface TrainingRunSummary {
  run_id: string;
  status: "pending" | "running" | "completed" | "failed";
  created_at: string;
  updated_at: string;
  dataset_fingerprint: string | null;
  error_message: string | null;
  log_lines: string[];
  produced_model_ids: string[];
}

export interface TrainingRunRequest {
  dataset_path: string;
  adapter: string;
  adapter_config_path?: string | null;
  targets: string[];
  algorithms: string[];
  split_strategy: string;
  feature_groups_include?: string[] | null;
  hyperparameter_overrides?: Record<string, Record<string, unknown>>;
}

export interface InterventionRecord {
  intervention_id: string;
  timestamp: string;
  estimated_state: Record<string, number>;
  probable_contributors: string[];
  category: string;
  trigger_reason: string;
  accepted: boolean | null;
  dismissed: boolean | null;
  pre_intervention_score: number;
  post_intervention_score: number | null;
  recovery_duration_seconds: number | null;
  helpful_feedback: boolean | null;
  source_mode: SourceMode;
}

export interface ScenarioMeta {
  key: string;
  label: string;
  duration_seconds: number;
  description: string;
}

export interface SimulationStatus {
  running: boolean;
  scenario: string | null;
  elapsed_seconds: number;
  seed: number | null;
  speed_multiplier: number;
}

export interface SystemStatus {
  backend_status: string;
  active_models: Record<string, string | null>;
  websocket: { status: string; connection_count: number };
  database: { status: string };
  device_adapters: {
    dataset_adapters_available: string[];
    device_states: Array<{
      device_id: string;
      device_type: string;
      connected: boolean;
      mode: SourceMode;
      last_event_timestamp: string | null;
    }>;
  };
  latest_signal_timestamp: string | null;
  missing_sensors: string[];
  simulation: SimulationStatus;
  runtime_diagnostics: {
    available_providers: Array<{
      name: string;
      functional: boolean;
      reason?: string;
      average_inference_latency_ms?: number | null;
      last_inference_latency_ms?: number | null;
    }>;
    selected_provider: { name: string; functional: boolean };
  };
  generated_at: string;
}

export interface WsEnvelope<T = unknown> {
  topic: string;
  payload: T;
  sent_at: string;
}

// --- Android phone device channel (app/schemas/device_protocol.py) ---

export type DeviceCapabilityState =
  | "unsupported"
  | "permission_denied"
  | "disabled"
  | "temporarily_unavailable"
  | "failed"
  | "operational"
  | "not_yet_validated_on_physical_device";

export interface DeviceCapability {
  name: string;
  state: DeviceCapabilityState;
  required_user_action: string | null;
}

export type PhoneConnectionMode = "usb_adb" | "wifi";

export interface PhoneDeviceState {
  connected: boolean;
  device_id: string | null;
  session_id: string | null;
  connection_mode: PhoneConnectionMode | null;
  last_heartbeat: string | null;
  last_event_at: string | null;
  last_sequence_number: number | null;
  queue_size_reported: number | null;
  capabilities: DeviceCapability[];
}

export type CommandType =
  | "SHOW_NUDGE"
  | "START_BREATHING"
  | "START_FOCUS_MODE"
  | "START_RECOVERY_MODE"
  | "REQUEST_CHECKIN"
  | "VIBRATE_PATTERN"
  | "OPEN_COGNITIVE_TIMELINE"
  | "CANCEL_INTERVENTION"
  | "UPDATE_CONFIGURATION"
  | "PING";

export type CommandAckStatus = "ACCEPTED" | "REJECTED" | "STARTED" | "COMPLETED" | "CANCELLED" | "FAILED" | "TIMED_OUT";

export interface CommandDispatchResponse {
  command_id: string;
  command_type: CommandType;
  dispatched_at: string;
}

export interface PhoneCommandStatus {
  command_id: string;
  command_type: CommandType;
  status: CommandAckStatus | "pending" | "not_delivered";
  detail: string | null;
  dispatched_at: string | null;
  acked_at: string | null;
}

export interface DeviceStateEvent {
  device_id: string;
  device_type: string;
  connected: boolean;
  connection_mode?: PhoneConnectionMode;
  session_id?: string;
}

export interface DeviceCommandAckEvent {
  command_id: string;
  status: CommandAckStatus;
  detail: string | null;
}

export interface SignalHistoryPoint {
  timestamp: string;
  device_id: string;
  device_type: string;
  signal_type: string;
  value: number;
  quality?: number;
  source_mode: SourceMode;
}
