export type CognitiveState = "Balanced" | "Focused" | "Load rising" | "High cognitive load" | "Recovering" | "Insufficient information" | "Sensing paused";
export type DeviceId = "phone" | "watch" | "laptop" | "rb3" | "arduino";
export type DeviceStatus = "connected" | "disconnected" | "paused";
export type CommandStatus = "Preparing" | "Sent" | "Accepted by device" | "Started" | "Completed" | "Failed";
export type RecoveryMode = "Quiet" | "Social & energizing";

export interface Contributor {
  id: string;
  title: string;
  detail: string;
  devices: DeviceId[];
  influence: "Low" | "Moderate" | "Strong";
  freshness: string;
  quality: number;
  kind: "Measured" | "Derived";
  value: string;
  baseline: string;
  direction: "raises" | "lowers" | "neutral";
}

export interface DeviceSignal {
  label: string;
  value: string;
  kind: "Measured" | "Derived" | "Unavailable";
  quality: number;
  enabled: boolean;
}

export interface Device {
  id: DeviceId;
  name: string;
  role: string;
  status: DeviceStatus;
  mode: "Live" | "Simulated";
  freshness: string;
  contribution: string;
  privacy: string;
  signals: DeviceSignal[];
}

export interface Recommendation {
  profile: "quiet" | "social";
  name: string;
  duration: number;
  purpose: string;
  reason: string;
  alternative: string;
  actions: Array<{ device: DeviceId; label: string }>;
}

export interface ExperienceState {
  scenario: string;
  cognitiveState: CognitiveState;
  score: number;
  trend: "steady" | "rising" | "falling";
  confidence: number;
  summary: string;
  updatedAt: string;
  mode: "Live" | "Simulated";
  contributors: Contributor[];
  devices: Device[];
  recommendation: Recommendation;
  beforeScore?: number;
  recoverySignals?: string[];
  noImprovement?: boolean;
  events?: EventSnapshot[];
}

export interface EventSensorSnapshot {
  device: DeviceId;
  label: string;
  value: string;
  kind: "Measured" | "Derived";
  quality: number;
}

export interface EventSnapshot {
  id: string;
  occurredAt: string;
  title: string;
  state: CognitiveState;
  load: number;
  confidence: number;
  summary: string;
  causes: Contributor[];
  sensors: EventSensorSnapshot[];
  actionOutcome: null | {
    name: string;
    duration: string;
    beforeLoad: number;
    afterLoad: number;
    assessment: string;
    userFeedback: string;
    physiologicalChanges: Array<{ label: string; before: string; after: string; change: string; device: DeviceId }>;
    contextualChanges: string[];
  };
}

const deviceNames: Record<DeviceId, string> = {
  phone: "Galaxy S25 Ultra",
  watch: "Galaxy Watch7",
  laptop: "Snapdragon laptop",
  rb3: "RB3 Gen 2",
  arduino: "Arduino UNO Q",
};

export const baseDevices: Device[] = [
  {
    id: "phone", name: deviceNames.phone, role: "Schedule and mobile context", status: "connected", mode: "Simulated", freshness: "8 sec ago", contribution: "Contributing now", privacy: "Derived context only — no content, contacts or precise location",
    signals: [
      { label: "Calendar load", value: "Heavy", kind: "Derived", quality: 92, enabled: true },
      { label: "Currently in call", value: "No", kind: "Measured", quality: 100, enabled: true },
      { label: "Mobile screen time", value: "42 min", kind: "Measured", quality: 96, enabled: true },
    ],
  },
  {
    id: "watch", name: deviceNames.watch, role: "Body and activity context", status: "connected", mode: "Simulated", freshness: "4 sec ago", contribution: "Strong contribution", privacy: "Trends relative to your baseline — no medical diagnosis",
    signals: [
      { label: "Heart-rate trend", value: "+18 bpm", kind: "Derived", quality: 91, enabled: true },
      { label: "Activity level", value: "Low", kind: "Derived", quality: 94, enabled: true },
      { label: "Stillness", value: "68 min", kind: "Measured", quality: 97, enabled: true },
    ],
  },
  {
    id: "laptop", name: deviceNames.laptop, role: "Work-pattern context", status: "connected", mode: "Simulated", freshness: "Now", contribution: "Strong contribution", privacy: "Counts and durations only — never typed text, screenshots or content",
    signals: [
      { label: "Continuous session", value: "96 min", kind: "Measured", quality: 100, enabled: true },
      { label: "Context switches", value: "Elevated", kind: "Derived", quality: 96, enabled: true },
      { label: "Meaningful breaks", value: "None", kind: "Derived", quality: 98, enabled: true },
    ],
  },
  {
    id: "rb3", name: deviceNames.rb3, role: "Private environmental context", status: "connected", mode: "Simulated", freshness: "6 sec ago", contribution: "Moderate contribution", privacy: "On-device features only — raw video is never retained",
    signals: [
      { label: "Posture deviation", value: "16%", kind: "Derived", quality: 78, enabled: true },
      { label: "Scene movement", value: "Rising", kind: "Derived", quality: 83, enabled: true },
      { label: "Privacy mask", value: "Active", kind: "Measured", quality: 100, enabled: true },
    ],
  },
  {
    id: "arduino", name: deviceNames.arduino, role: "Workspace sensing and ambient action", status: "connected", mode: "Simulated", freshness: "2 sec ago", contribution: "Contributing now", privacy: "Local distance, temperature, humidity and control signals",
    signals: [
      { label: "Screen distance", value: "34 cm", kind: "Measured", quality: 98, enabled: true },
      { label: "Room temperature", value: "29.1°C", kind: "Measured", quality: 97, enabled: true },
      { label: "Relative humidity", value: "57%", kind: "Measured", quality: 97, enabled: true },
    ],
  },
];

const quietRecommendation: Recommendation = {
  profile: "quiet",
  name: "Take a quiet 60-second reset",
  duration: 60,
  purpose: "Create a low-interruption moment for your attention to settle.",
  reason: "Your preferences and recent feedback suggest that quiet breathing and softer workspace light fit you best.",
  alternative: "Take a two-minute movement break",
  actions: [
    { device: "watch", label: "Guide breathing with gentle haptics" },
    { device: "arduino", label: "Move pixels through inhale and exhale light" },
    { device: "phone", label: "Confirm you are not in a call" },
    { device: "laptop", label: "Pause optional prompts" },
  ],
};

const socialRecommendation: Recommendation = {
  profile: "social",
  name: "Try an energizing movement reset",
  duration: 90,
  purpose: "Change context with light movement and optional social support.",
  reason: "You selected movement, brighter light and contact suggestions as preferred recovery options.",
  alternative: "Start a quiet 60-second reset",
  actions: [
    { device: "phone", label: "Prepare a call suggestion for Maya — confirmation required" },
    { device: "watch", label: "Offer a gentle movement cue" },
    { device: "arduino", label: "Raise light to your preferred brightness" },
    { device: "laptop", label: "Show the contact confirmation" },
  ],
};

const highContributors: Contributor[] = [
  { id: "session", title: "Continuous screen time", detail: "You have been working for 96 minutes without a meaningful break.", devices: ["laptop"], influence: "Strong", freshness: "Now", quality: 100, kind: "Measured", value: "96 minutes", baseline: "Usually 54–72 minutes", direction: "raises" },
  { id: "hr-stillness", title: "Higher heart-rate trend with low activity", detail: "Your heart-rate trend increased while movement remained low.", devices: ["watch"], influence: "Strong", freshness: "4 sec ago", quality: 91, kind: "Derived", value: "+18 bpm, low activity", baseline: "Usually within +6 bpm", direction: "raises" },
  { id: "switches", title: "Frequent work switching", detail: "You switched between work contexts more often than your recent baseline.", devices: ["laptop", "phone"], influence: "Moderate", freshness: "8 sec ago", quality: 94, kind: "Derived", value: "14 switches / 10 min", baseline: "Usually 5–8", direction: "raises" },
  { id: "environment", title: "Workspace interruptions", detail: "Environmental movement and nearby interruptions are above your recent pattern.", devices: ["rb3"], influence: "Moderate", freshness: "6 sec ago", quality: 83, kind: "Derived", value: "Elevated", baseline: "Usually calm", direction: "raises" },
  { id: "distance", title: "Close screen distance", detail: "Your current screen distance is closer than your comfort reference.", devices: ["arduino"], influence: "Low", freshness: "2 sec ago", quality: 98, kind: "Measured", value: "34 cm", baseline: "Comfort reference 45 cm", direction: "raises" },
];

export const scenarios: Record<string, ExperienceState> = {
  balanced: {
    scenario: "Balanced baseline", cognitiveState: "Focused", score: 31, trend: "steady", confidence: 91,
    summary: "Your current signals are close to your recent working baseline.", updatedAt: "Now", mode: "Simulated",
    contributors: [
      { ...highContributors[0], title: "Sustained focus block", detail: "You have maintained a steady work rhythm with recent movement.", influence: "Low", value: "38 minutes", baseline: "Within your usual range", direction: "neutral" },
      { ...highContributors[1], title: "Heart-rate trend near baseline", detail: "Your heart-rate trend and activity pattern are within their recent range.", influence: "Low", value: "+2 bpm, normal activity", direction: "neutral" },
      { ...highContributors[3], title: "Calm workspace", detail: "Environmental movement remains low.", influence: "Low", value: "Calm", direction: "lowers" },
    ], devices: baseDevices, recommendation: { ...quietRecommendation, name: "Protect this focused rhythm", duration: 120, purpose: "Keep the current pace and take a short break when this focus block ends.", reason: "No immediate reset is needed. A planned pause can help preserve this steady pattern." },
  },
  rising: {
    scenario: "Rising load", cognitiveState: "Load rising", score: 62, trend: "rising", confidence: 87,
    summary: "Several small changes across your devices suggest that maintaining focus is becoming harder.", updatedAt: "Now", mode: "Simulated",
    contributors: highContributors.slice(0, 3).map((item, index) => ({ ...item, influence: index === 2 ? "Moderate" : "Strong" })), devices: baseDevices, recommendation: quietRecommendation,
  },
  high: {
    scenario: "High load", cognitiveState: "High cognitive load", score: 78, trend: "rising", confidence: 89,
    summary: "The combined pattern suggests a pause may be useful. No single signal determines this estimate.", updatedAt: "Now", mode: "Simulated",
    contributors: highContributors, devices: baseDevices, recommendation: quietRecommendation,
  },
  social: {
    scenario: "Social profile", cognitiveState: "High cognitive load", score: 76, trend: "rising", confidence: 88,
    summary: "The combined pattern suggests a pause may be useful. Your explicit recovery preferences shape the recommendation.", updatedAt: "Now", mode: "Simulated",
    contributors: highContributors, devices: baseDevices, recommendation: socialRecommendation,
  },
  recovery: {
    scenario: "Recovery", cognitiveState: "Recovering", score: 52, trend: "falling", confidence: 86,
    summary: "The estimated load decreased after the reset. We’ll keep observing before drawing a conclusion.", updatedAt: "Now", mode: "Simulated", beforeScore: 78,
    recoverySignals: ["Heart-rate trend moved closer to baseline", "Screen distance increased", "Context switching decreased", "Environmental movement remained high"],
    contributors: highContributors.slice(0, 3).map(item => ({ ...item, influence: "Low" as const, direction: "lowers" as const })), devices: baseDevices, recommendation: quietRecommendation,
  },
  unchanged: {
    scenario: "No meaningful change", cognitiveState: "High cognitive load", score: 75, trend: "steady", confidence: 84,
    summary: "Your estimated load has not meaningfully changed yet. That is useful information, not a failure.", updatedAt: "Now", mode: "Simulated", beforeScore: 78, noImprovement: true,
    recoverySignals: ["Heart-rate trend remains above baseline", "Screen distance improved slightly", "Context switching remains elevated"], contributors: highContributors, devices: baseDevices, recommendation: quietRecommendation,
  },
};

export const eventSnapshots: EventSnapshot[] = [
  {
    id: "event-2026-08-07-1414",
    occurredAt: "Today · 2:14 PM",
    title: "High-load pattern detected",
    state: "High cognitive load",
    load: 78,
    confidence: 89,
    summary: "A sustained work session, higher heart-rate trend with low activity, and frequent switching crossed your configured support threshold.",
    causes: highContributors.slice(0, 3),
    sensors: [
      { device: "watch", label: "Heart-rate vs baseline", value: "+18 bpm", kind: "Derived", quality: 91 },
      { device: "watch", label: "Activity level", value: "Low · 68 min still", kind: "Derived", quality: 94 },
      { device: "laptop", label: "Continuous session", value: "96 min", kind: "Measured", quality: 100 },
      { device: "laptop", label: "Context switches", value: "14 / 10 min", kind: "Derived", quality: 96 },
      { device: "phone", label: "Currently in call", value: "No", kind: "Measured", quality: 100 },
      { device: "rb3", label: "Posture deviation", value: "16%", kind: "Derived", quality: 78 },
      { device: "arduino", label: "Screen distance", value: "34 cm", kind: "Measured", quality: 98 },
      { device: "arduino", label: "Temperature · humidity", value: "29.1°C · 57%", kind: "Measured", quality: 97 },
    ],
    actionOutcome: {
      name: "Quiet guided reset",
      duration: "60 seconds",
      beforeLoad: 78,
      afterLoad: 52,
      assessment: "The estimated load decreased during the observation window after the reset. This is an observed association, not proof that the action caused the change.",
      userFeedback: "Helpful",
      physiologicalChanges: [
        { label: "Heart-rate vs baseline", before: "+18 bpm", after: "+7 bpm", change: "11 bpm closer", device: "watch" },
        { label: "Stillness duration", before: "68 min", after: "0 min", change: "Movement reset", device: "watch" },
        { label: "Screen distance", before: "34 cm", after: "51 cm", change: "+17 cm", device: "arduino" },
      ],
      contextualChanges: ["Work switching fell from 14 to 6 per 10 minutes", "Environmental movement remained elevated", "Phone remained out of a call"],
    },
  },
  {
    id: "event-2026-08-07-1108",
    occurredAt: "Today · 11:08 AM",
    title: "Load began rising",
    state: "Load rising",
    load: 64,
    confidence: 84,
    summary: "Low movement and a long screen session persisted while the workspace became warmer.",
    causes: [highContributors[0], highContributors[1], highContributors[4]],
    sensors: [
      { device: "watch", label: "Heart-rate vs baseline", value: "+12 bpm", kind: "Derived", quality: 88 },
      { device: "watch", label: "Activity level", value: "Low", kind: "Derived", quality: 93 },
      { device: "laptop", label: "Continuous session", value: "81 min", kind: "Measured", quality: 100 },
      { device: "arduino", label: "Screen distance", value: "38 cm", kind: "Measured", quality: 98 },
      { device: "arduino", label: "Temperature · humidity", value: "28.8°C · 56%", kind: "Measured", quality: 97 },
      { device: "rb3", label: "Scene movement", value: "Moderate", kind: "Derived", quality: 81 },
    ],
    actionOutcome: {
      name: "Two-minute movement break",
      duration: "2 minutes",
      beforeLoad: 64,
      afterLoad: 50,
      assessment: "The estimate moved toward the focused range after the break; several signals changed together.",
      userFeedback: "Somewhat helpful",
      physiologicalChanges: [
        { label: "Heart-rate vs baseline", before: "+12 bpm", after: "+6 bpm", change: "6 bpm closer", device: "watch" },
        { label: "Activity level", before: "Low", after: "Moderate", change: "Movement detected", device: "watch" },
      ],
      contextualChanges: ["A meaningful screen break was recorded", "Screen distance returned to 48 cm"],
    },
  },
  {
    id: "event-2026-08-07-0902",
    occurredAt: "Today · 9:02 AM",
    title: "Incomplete context",
    state: "Insufficient information",
    load: 41,
    confidence: 48,
    summary: "The watch was unavailable, so the system preserved the event but did not offer a proactive action.",
    causes: [highContributors[0], highContributors[2]],
    sensors: [
      { device: "watch", label: "Heart-rate trend", value: "Unavailable", kind: "Derived", quality: 0 },
      { device: "laptop", label: "Continuous session", value: "54 min", kind: "Measured", quality: 100 },
      { device: "phone", label: "Calendar load", value: "Heavy", kind: "Derived", quality: 90 },
      { device: "arduino", label: "Screen distance", value: "46 cm", kind: "Measured", quality: 98 },
    ],
    actionOutcome: null,
  },
];

export function rankContributors(items: Contributor[]): Contributor[] {
  const rank = { Strong: 3, Moderate: 2, Low: 1 };
  return [...items].sort((a, b) => rank[b.influence] - rank[a.influence] || b.quality - a.quality);
}

export function withDeviceStatus(state: ExperienceState, id: DeviceId, status: DeviceStatus): ExperienceState {
  const devices = state.devices.map(device => device.id === id ? { ...device, status, contribution: status === "connected" ? device.contribution : "Not contributing" } : device);
  const connected = devices.filter(device => device.status === "connected").length;
  return { ...state, devices, confidence: Math.max(42, state.confidence - (5 - connected) * 9), updatedAt: "Now" };
}

const liveDeviceTypes: Record<string, DeviceId> = {
  phone: "phone",
  watch: "watch",
  laptop: "laptop",
  rb3: "rb3",
  rb3_vision: "rb3",
  arduino: "arduino",
};

function recordValue(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : null;
}

function deviceIdFor(value: unknown): DeviceId | null {
  return typeof value === "string" ? liveDeviceTypes[value.toLowerCase()] ?? null : null;
}

function freshnessLabel(value: unknown): string {
  const seconds = Number(value);
  if (!Number.isFinite(seconds) || seconds < 0) return "Now";
  if (seconds < 1) return "Now";
  if (seconds < 60) return `${Math.round(seconds)} sec ago`;
  return `${Math.round(seconds / 60)} min ago`;
}

function normalizedConfidence(value: unknown, fallback: number): number {
  const raw = Number(value);
  if (!Number.isFinite(raw)) return fallback;
  return Math.max(0, Math.min(100, Math.round(raw <= 1 ? raw * 100 : raw)));
}

function liveMetricSignals(value: unknown, quality: number, deviceId: DeviceId): DeviceSignal[] {
  if (!Array.isArray(value)) return [];
  return value.map(recordValue).filter((item): item is Record<string, unknown> => item !== null).flatMap(item => {
    if (typeof item.label !== "string" || typeof item.value !== "string") return [];
    return [{ label: item.label, value: item.value, kind: deviceId === "arduino" ? "Measured" as const : "Derived" as const, quality, enabled: true }];
  });
}

function cognitiveStateForScore(score: number): CognitiveState {
  return score >= 72 ? "High cognitive load" : score >= 50 ? "Load rising" : score >= 25 ? "Focused" : "Balanced";
}

function normalizeContextEvents(value: unknown): EventSnapshot[] {
  if (!Array.isArray(value)) return [];
  return value.map(recordValue).filter((item): item is Record<string, unknown> => item !== null).flatMap(item => {
    if (typeof item.event_id !== "string" || typeof item.title !== "string") return [];
    const load = Math.max(0, Math.min(100, Math.round(Number(item.load_at_event) || 0)));
    const quality = normalizedConfidence(item.confidence, 80);
    const metrics = Array.isArray(item.metrics)
      ? item.metrics.map(recordValue).filter((metric): metric is Record<string, unknown> => metric !== null)
      : [];
    const summary = typeof item.summary === "string" ? item.summary : "RB3 recorded a local context change.";
    const occurred = typeof item.occurred_at === "string" ? new Date(item.occurred_at) : new Date();
    const occurredAt = Number.isNaN(occurred.getTime())
      ? "Just now"
      : `Today · ${occurred.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`;
    const valueLabel = metrics.find(metric => metric.tone === "attention")?.value;
    const cause: Contributor = {
      id: `context-${item.event_id}`,
      title: item.title,
      detail: summary,
      devices: ["rb3"],
      influence: "Moderate",
      freshness: "At event",
      quality,
      kind: "Derived",
      value: typeof valueLabel === "string" ? valueLabel : "Context changed",
      baseline: "Compared with the learned room pattern",
      direction: "raises",
    };
    return [{
      id: item.event_id,
      occurredAt,
      title: item.title,
      state: cognitiveStateForScore(load),
      load,
      confidence: quality,
      summary,
      causes: [cause],
      sensors: metrics.flatMap(metric => typeof metric.label === "string" && typeof metric.value === "string" ? [{
        device: "rb3" as const,
        label: metric.label,
        value: metric.value,
        kind: "Derived" as const,
        quality,
      }] : []),
      actionOutcome: null,
    } satisfies EventSnapshot];
  });
}

export function normalizeDashboardEnvelope(raw: unknown, current: ExperienceState): ExperienceState | null {
  if (!raw || typeof raw !== "object") return null;
  const envelope = raw as Record<string, unknown>;
  const payload = recordValue(envelope.payload);
  if (!payload) return null;

  if (envelope.topic === "device.state") {
    const target = deviceIdFor(payload.device_type);
    if (!target || typeof payload.connected !== "boolean") return null;
    const connected = payload.connected;
    return {
      ...current,
      mode: "Live",
      scenario: "Live backend",
      updatedAt: "Now",
      devices: current.devices.map(device => device.id === target ? {
        ...device,
        status: connected ? "connected" : "disconnected",
        mode: connected ? "Live" : device.mode,
        freshness: connected ? "Now" : device.freshness,
        contribution: connected ? "Contributing now" : "Not contributing",
      } : device),
    };
  }

  if (envelope.topic !== "dashboard.state") return null;
  const scoreValue = Number(payload.cognitive_load ?? payload.score ?? payload.load_score);
  if (!Number.isFinite(scoreValue)) return null;
  const score = Math.max(0, Math.min(100, Math.round(scoreValue)));
  const isRecovering = payload.recovery_status === "recovering" || payload.orchestration_phase === "support_active" || payload.orchestration_phase === "recovery_observed";
  const state: CognitiveState = isRecovering ? "Recovering" : score >= 72 ? "High cognitive load" : score >= 50 ? "Load rising" : score >= 25 ? "Focused" : "Balanced";
  const contributions = Array.isArray(payload.device_contributions)
    ? payload.device_contributions.map(recordValue).filter((item): item is Record<string, unknown> => item !== null)
    : [];
  const deviceUpdates = new Map<DeviceId, Record<string, unknown>>();
  for (const contribution of contributions) {
    const id = deviceIdFor(contribution.device_type);
    if (id) deviceUpdates.set(id, contribution);
  }
  const recommendation = recordValue(payload.support_recommendation);
  const payloadQuality = normalizedConfidence(payload.confidence, current.confidence);
  const liveEvidence = Array.isArray(payload.live_evidence)
    ? payload.live_evidence.map(recordValue).filter((item): item is Record<string, unknown> => item !== null)
    : [];
  const rb3Evidence = liveEvidence.filter(item => item.device_type === "rb3_vision" && item.tone === "attention").map((item, index): Contributor => ({
    id: `live-rb3-${String(item.category ?? index)}-${String(item.label ?? index)}`,
    title: typeof item.label === "string" ? item.label : "Workspace context",
    detail: typeof item.statement === "string" ? item.statement : "RB3 detected a local context change.",
    devices: ["rb3"],
    influence: "Moderate",
    freshness: freshnessLabel(item.freshness_seconds),
    quality: payloadQuality,
    kind: "Derived",
    value: typeof item.display_value === "string" ? item.display_value : "Changed",
    baseline: "Compared with the learned room pattern",
    direction: "raises",
  }));
  const incomingEvents = normalizeContextEvents(payload.context_events);
  const priorEvents = current.events ?? [];
  const incomingIds = new Set(incomingEvents.map(event => event.id));
  return {
    ...current, cognitiveState: state, score, mode: "Live", scenario: "Live backend", updatedAt: "Now",
    confidence: payloadQuality,
    summary: typeof recommendation?.message === "string" ? recommendation.message : "This estimate is updating from the local Seventh Sense fusion service.",
    contributors: rb3Evidence.length
      ? [...rb3Evidence, ...current.contributors.filter(item => !item.devices.includes("rb3"))].slice(0, 5)
      : current.contributors.filter(item => !item.id.startsWith("live-rb3-")),
    events: incomingEvents.length
      ? [...incomingEvents, ...priorEvents.filter(event => !incomingIds.has(event.id))].slice(0, 40)
      : priorEvents,
    devices: current.devices.map(device => {
      const update = deviceUpdates.get(device.id);
      if (!update) return device;
      const connected = update.connected === true;
      const signals = liveMetricSignals(update.metrics, payloadQuality, device.id);
      return {
        ...device,
        status: connected ? "connected" : "disconnected",
        mode: connected ? "Live" : device.mode,
        freshness: freshnessLabel(update.freshness_seconds),
        contribution: connected ? "Contributing now" : "Not contributing",
        signals: signals.length ? signals : device.signals,
      };
    }),
  };
}

export const deviceName = (id: DeviceId) => deviceNames[id];

export function recoveryActionsForMode(mode: RecoveryMode): Record<string, boolean> {
  return mode === "Quiet"
    ? { breathing: true, movement: false, lighting: true, music: false, social: false }
    : { breathing: false, movement: true, lighting: true, music: true, social: true };
}
