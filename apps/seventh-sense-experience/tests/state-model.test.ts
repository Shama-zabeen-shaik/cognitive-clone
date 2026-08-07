import assert from "node:assert/strict";
import test from "node:test";
import { eventSnapshots, normalizeDashboardEnvelope, rankContributors, recoveryActionsForMode, scenarios, withDeviceStatus } from "../app/state-model.ts";

test("ranks the strongest, highest-quality contributors first", () => {
  const ranked = rankContributors(scenarios.high.contributors);
  assert.deepEqual(ranked.slice(0, 2).map(item => item.id), ["session", "hr-stillness"]);
  assert.equal(ranked.at(-1)?.influence, "Low");
});

test("reduces confidence and contribution when a device disconnects", () => {
  const next = withDeviceStatus(scenarios.high, "watch", "disconnected");
  assert.equal(next.devices.find(item => item.id === "watch")?.contribution, "Not contributing");
  assert.equal(next.confidence, 80);
});

test("recovers a disconnected device without changing the source scenario", () => {
  const disconnected = withDeviceStatus(scenarios.high, "arduino", "disconnected");
  const restored = withDeviceStatus(disconnected, "arduino", "connected");
  assert.equal(restored.devices.find(item => item.id === "arduino")?.status, "connected");
  assert.equal(scenarios.high.devices.find(item => item.id === "arduino")?.status, "connected");
});

test("normalizes valid live dashboard envelopes", () => {
  const next = normalizeDashboardEnvelope({
    topic: "dashboard.state",
    payload: {
      cognitive_load: 74.4,
      confidence: 0.82,
      device_contributions: [
        { device_type: "watch", connected: true, freshness_seconds: 3 },
        { device_type: "arduino", connected: false, freshness_seconds: 95 },
      ],
    },
  }, scenarios.balanced);
  assert.equal(next?.mode, "Live");
  assert.equal(next?.cognitiveState, "High cognitive load");
  assert.equal(next?.score, 74);
  assert.equal(next?.confidence, 82);
  assert.equal(next?.devices.find(device => device.id === "watch")?.mode, "Live");
  assert.equal(next?.devices.find(device => device.id === "watch")?.freshness, "3 sec ago");
  assert.equal(next?.devices.find(device => device.id === "arduino")?.status, "disconnected");
});

test("shows each live Arduino workspace measurement as its own signal", () => {
  const next = normalizeDashboardEnvelope({
    topic: "dashboard.state",
    payload: {
      cognitive_load: 31,
      confidence: 0.91,
      device_contributions: [{
        device_type: "arduino",
        connected: true,
        freshness_seconds: 1.2,
        metrics: [
          { label: "Distance from screen", value: "51 cm" },
          { label: "Room temperature", value: "23.4°C" },
          { label: "Relative humidity", value: "49% RH" },
        ],
      }],
    },
  }, scenarios.balanced);
  const signals = next?.devices.find(device => device.id === "arduino")?.signals;

  assert.deepEqual(signals?.map(signal => [signal.label, signal.value]), [
    ["Distance from screen", "51 cm"],
    ["Room temperature", "23.4°C"],
    ["Relative humidity", "49% RH"],
  ]);
  assert.ok(signals?.every(signal => signal.kind === "Measured"));
});

test("applies live device connection envelopes", () => {
  const disconnected = withDeviceStatus(scenarios.high, "rb3", "disconnected");
  const next = normalizeDashboardEnvelope({ topic: "device.state", payload: { device_type: "rb3_vision", connected: true } }, disconnected);
  assert.equal(next?.mode, "Live");
  assert.equal(next?.devices.find(device => device.id === "rb3")?.status, "connected");
  assert.equal(next?.devices.find(device => device.id === "rb3")?.freshness, "Now");
});

test("ignores malformed and unrelated websocket messages", () => {
  assert.equal(normalizeDashboardEnvelope({ topic: "device.state", payload: {} }, scenarios.high), null);
  assert.equal(normalizeDashboardEnvelope({ topic: "dashboard.state", payload: { cognitive_load: "not-a-score" } }, scenarios.high), null);
  assert.equal(normalizeDashboardEnvelope(null, scenarios.high), null);
});

test("keeps recovery and no-improvement outcomes honest", () => {
  assert.equal(scenarios.recovery.cognitiveState, "Recovering");
  assert.ok((scenarios.recovery.beforeScore ?? 0) > scenarios.recovery.score);
  assert.equal(scenarios.unchanged.noImprovement, true);
  assert.ok((scenarios.unchanged.beforeScore ?? 0) - scenarios.unchanged.score < 5);
});

test("uses explicit preferences for different intervention profiles", () => {
  assert.equal(scenarios.high.recommendation.profile, "quiet");
  assert.equal(scenarios.social.recommendation.profile, "social");
  assert.match(scenarios.social.recommendation.actions[0].label, /confirmation required/i);
});

test("all deterministic stories retain all five ecosystem devices", () => {
  for (const scenario of Object.values(scenarios)) {
    assert.equal(scenario.devices.length, 5);
    assert.deepEqual(scenario.devices.map(item => item.id), ["phone", "watch", "laptop", "rb3", "arduino"]);
  }
});

test("event snapshots preserve load, causes, and sensor data at event time", () => {
  const event = eventSnapshots[0];
  assert.equal(event.load, 78);
  assert.equal(event.causes.length, 3);
  assert.ok(event.sensors.some(sensor => sensor.device === "arduino" && sensor.label === "Screen distance"));
  assert.ok(event.sensors.some(sensor => sensor.device === "watch" && sensor.label === "Heart-rate vs baseline"));
});

test("action outcomes quantify observed physiological change without inventing success", () => {
  const helped = eventSnapshots[0].actionOutcome;
  assert.equal((helped?.beforeLoad ?? 0) - (helped?.afterLoad ?? 0), 26);
  assert.ok((helped?.physiologicalChanges.length ?? 0) >= 3);
  assert.match(helped?.assessment ?? "", /association/i);
  assert.equal(eventSnapshots[2].actionOutcome, null);
  assert.equal(eventSnapshots[2].confidence, 48);
});

test("the two recovery modes select different default action sets", () => {
  assert.deepEqual(recoveryActionsForMode("Quiet"), { breathing: true, movement: false, lighting: true, music: false, social: false });
  assert.deepEqual(recoveryActionsForMode("Social & energizing"), { breathing: false, movement: true, lighting: true, music: true, social: true });
});
