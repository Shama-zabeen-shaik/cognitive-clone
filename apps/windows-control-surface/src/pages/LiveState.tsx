import { useCallback, useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import { ScoreTile } from "../components/ScoreTile";
import { SourceModeBadge } from "../components/SourceModeBadge";
import { TrendChart } from "../components/TrendChart";
import { useLiveSocket } from "../hooks/useWebSocket";
import { dashboardService } from "../services/dashboard";
import { simulationService } from "../services/simulation";
import { systemService } from "../services/system";
import type { CurrentState, ModelInputSnapshot, ScenarioMeta, StateHistoryPoint, SystemStatus, WsEnvelope } from "../types/api";

const PROFILE_NAME = "Shama";

function sentenceCase(value: string | null | undefined) {
  if (!value) return "Building your baseline";
  return value.replace(/_/g, " ").replace(/^./, (character: string) => character.toUpperCase());
}

function stateNarrative(state: CurrentState) {
  if (state.intervention_urgency >= 70) {
    return {
      eyebrow: "A restorative moment is recommended",
      title: "Your system is asking for a softer pace.",
      body: "Several local signals are moving together. A brief reset now may help protect the focus you have left.",
      tone: "elevated",
    };
  }
  if (state.cognitive_load >= 45 || state.fatigue_risk >= 45) {
    return {
      eyebrow: "A meaningful shift is forming",
      title: "Your cognitive rhythm is changing.",
      body: "Seventh Sense is watching the pattern locally and will suggest support only if the signal becomes consistent.",
      tone: "attentive",
    };
  }
  return {
    eyebrow: "Your private baseline is steady",
    title: "You have room to do your best work.",
    body: "Your focus pattern looks balanced. Seventh Sense is quietly protecting the conditions that help you stay there.",
    tone: "steady",
  };
}

function deviceIsConnected(status: SystemStatus | null, type: string) {
  return status?.device_adapters.device_states.some(
    (device) => device.device_type === type && device.connected,
  ) ?? false;
}

function DeviceCard({
  number,
  name,
  role,
  active,
  mode,
}: {
  number: string;
  name: string;
  role: string;
  active: boolean;
  mode: "local" | "live" | "ready";
}) {
  return (
    <article className={`device-card ${active ? "device-card-active" : ""}`}>
      <div className="device-card-head">
        <span className="device-number">{number}</span>
        <span className={`device-pulse ${active ? "device-pulse-active" : ""}`} />
      </div>
      <div>
        <strong>{name}</strong>
        <p>{role}</p>
      </div>
      <div className="device-card-foot">
        <span>{active ? "Connected" : "Standing by"}</span>
        <small>{mode}</small>
      </div>
    </article>
  );
}

export function LiveState() {
  const [state, setState] = useState<CurrentState | null>(null);
  const [modelInputs, setModelInputs] = useState<ModelInputSnapshot>({ features: {} });
  const [history, setHistory] = useState<StateHistoryPoint[]>([]);
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioMeta[]>([]);
  const [selectedScenario, setSelectedScenario] = useState<string>("");
  const [simRunning, setSimRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const showDemoControls = new URLSearchParams(window.location.search).has("demo");

  const refresh = useCallback(async () => {
    try {
      const [current, recent, inputs, devices] = await Promise.all([
        dashboardService.currentState(),
        dashboardService.history(15),
        dashboardService.modelInputs(),
        systemService.status(),
      ]);
      setState(current);
      setHistory(recent.points);
      setModelInputs(inputs);
      setSystemStatus(devices);
      setError(null);
    } catch (refreshError) {
      setError(String(refreshError));
    }
  }, []);

  useEffect(() => {
    refresh();
    simulationService.scenarios().then((response) => {
      setScenarios(response.scenarios);
      setSelectedScenario(response.scenarios[0]?.key ?? "");
    });
    simulationService.status().then((status) => setSimRunning(status.running));
    const interval = setInterval(refresh, 5000);
    return () => clearInterval(interval);
  }, [refresh]);

  const onWsMessage = useCallback((envelope: WsEnvelope) => {
    if (envelope.topic === "signals.model-inputs") {
      setModelInputs(envelope.payload as ModelInputSnapshot);
      return;
    }
    if (envelope.topic !== "dashboard.state") return;
    const current = envelope.payload as CurrentState;
    setState(current);
    setHistory((previous) => [
      ...previous,
      {
        timestamp: current.generated_at,
        cognitive_load: current.cognitive_load,
        fatigue_risk: current.fatigue_risk,
        focus_stability: current.focus_stability,
        intervention_urgency: current.intervention_urgency,
        source_mode: current.source_mode,
      },
    ].slice(-200));
  }, []);
  const { connected } = useLiveSocket(onWsMessage);

  const startSim = async () => {
    if (!selectedScenario) return;
    await simulationService.start(selectedScenario);
    setSimRunning(true);
  };

  const stopSim = async () => {
    await simulationService.stop();
    setSimRunning(false);
  };

  const chartData = useMemo(() => history.map((point) => ({
    time: new Date(point.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    cognitive_load: point.cognitive_load,
    fatigue_risk: point.fatigue_risk,
    focus_stability: point.focus_stability,
    intervention_urgency: point.intervention_urgency,
  })), [history]);

  if (!state) {
    return (
      <div className="page premium-loading">
        <span className="loading-orbit" />
        <p>{error ? "The local companion is waiting for its private service." : "Preparing your private cognitive portrait…"}</p>
      </div>
    );
  }

  const narrative = stateNarrative(state);
  const laptopActive = true;
  const phoneActive = deviceIsConnected(systemStatus, "phone");
  const arduinoActive = deviceIsConnected(systemStatus, "arduino");
  const watchActive = deviceIsConnected(systemStatus, "watch");
  const freshness = Object.entries(state.signal_freshness_seconds).sort((a, b) => a[1] - b[1]);
  const distance = modelInputs.features.screen_distance_mean_cm;
  const distanceBaseline = modelInputs.features.screen_distance_baseline_cm;
  const distanceThreshold = modelInputs.features.screen_distance_personal_threshold_cm;
  const temperature = modelInputs.features.ambient_temperature_mean_c;
  const recoveryPreference = modelInputs.features.knob_self_report;

  return (
    <div className={`page today-page tone-${narrative.tone}`}>
      <header className="today-header">
        <div>
          <span className="overline">Wednesday · Your private intelligence</span>
          <h1>Good morning, {PROFILE_NAME}.</h1>
        </div>
        <div className="header-status">
          <SourceModeBadge mode={state.source_mode} />
          <span className={`connection-chip ${connected ? "is-connected" : ""}`}>
            <i /> {connected ? "Live locally" : "Your last reflection"}
          </span>
        </div>
      </header>

      {error && <div className="alert alert-error">Live refresh paused. Your last private state remains visible.</div>}

      <section className="state-hero">
        <div className="hero-copy">
          <span className="hero-eyebrow"><i /> {narrative.eyebrow}</span>
          <h2>{narrative.title}</h2>
          <p>{narrative.body}</p>
          <div className="hero-meta">
            <span><strong>{(state.confidence * 100).toFixed(0)}%</strong> signal confidence</span>
            <span><strong>{state.active_devices.length || 1}</strong> companions contributing</span>
            <span><strong>{new Date(state.generated_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</strong> last reflection</span>
          </div>
        </div>

        <div className="state-orb-wrap">
          <div className="state-orb" style={{ "--urgency": `${state.intervention_urgency * 3.6}deg` } as CSSProperties}>
            <div className="state-orb-inner">
              <span>Current rhythm</span>
              <strong>{sentenceCase(state.state_label)}</strong>
              <small>{state.intervention_urgency.toFixed(0)} intervention signal</small>
            </div>
          </div>
          <div className="orb-key"><i /> Calm capacity <span /> Rising demand</div>
        </div>
      </section>

      <section className="metric-section">
        <div className="section-heading">
          <div><span className="overline">Your cognitive portrait</span><h2>Four signals, one humane interpretation.</h2></div>
          <span className="section-note">Probabilistic wellness signals—not a diagnosis.</span>
        </div>
        <div className="score-grid">
          <ScoreTile label="Cognitive load" value={state.cognitive_load} caption="mental demand right now" />
          <ScoreTile label="Fatigue risk" value={state.fatigue_risk} caption="accumulated recovery need" />
          <ScoreTile label="Focus stability" value={state.focus_stability} invertColor caption="capacity to stay with the work" />
          <ScoreTile label="Intervention signal" value={state.intervention_urgency} caption="benefit of a timely reset" />
        </div>
      </section>

      <section className="constellation-section">
        <div className="section-heading light-heading">
          <div><span className="overline">The four-device constellation</span><h2>Each device knows less. Together, they understand more.</h2></div>
          <span className="local-proof"><i /> Cloud dependency: none</span>
        </div>
        <div className="device-flow" aria-hidden="true"><span /><i /><span /><i /><span /><i /><span /></div>
        <div className="device-grid">
          <DeviceCard number="01" name="Snapdragon X Elite" role="Private reasoning and orchestration" active={laptopActive} mode="local" />
          <DeviceCard number="02" name="Galaxy S25" role="Consent, context and recovery" active={phoneActive} mode={phoneActive ? "live" : "ready"} />
          <DeviceCard number="03" name="Arduino UNO Q" role="Physical sensing and ambient care" active={arduinoActive} mode={arduinoActive ? "live" : "ready"} />
          <DeviceCard number="04" name="WRD6100 Watch" role="Wearable rhythm and recovery cues" active={watchActive} mode={watchActive ? "live" : "ready"} />
        </div>
        <div className="live-context-strip" aria-label="Live Arduino context entering the local model">
          <div className="live-context-intro">
            <span className="overline">Live environment</span>
            <strong>{arduinoActive ? "Model-ready context is flowing" : "Waiting for your UNO Q"}</strong>
            <small>Normalized locally before it reaches your private model.</small>
          </div>
          <div className="live-context-reading">
            <span>Screen distance</span>
            <strong>{typeof distance === "number" ? `${distance.toFixed(0)} cm` : "—"}</strong>
            <small>{typeof distanceBaseline === "number" && typeof distanceThreshold === "number"
              ? `Personal baseline ${distanceBaseline.toFixed(0)} cm · gentle cue below ${distanceThreshold.toFixed(0)} cm`
              : "Press the third Arduino button while sitting comfortably to calibrate"}</small>
          </div>
          <div className="live-context-reading">
            <span>Room temperature</span>
            <strong>{typeof temperature === "number" ? `${temperature.toFixed(1)}°` : "—"}</strong>
          </div>
          <div className="live-context-reading">
            <span>Recovery preference</span>
            <strong>{typeof recoveryPreference === "number" ? `${recoveryPreference.toFixed(1)} / 10` : "—"}</strong>
          </div>
        </div>
      </section>

      <section className="insight-grid">
        <article className="insight-card insight-primary">
          <div className="section-heading compact-heading">
            <div><span className="overline">Signal story</span><h2>What shaped this moment</h2></div>
            <span className="confidence-mark">{(state.confidence * 100).toFixed(0)}%</span>
          </div>
          {state.top_contributing_factors.length === 0 ? (
            <p className="empty-copy">No single signal is dominating your state. That is often a good sign.</p>
          ) : (
            <ol className="signal-story">
              {state.top_contributing_factors.slice(0, 4).map((factor, index) => (
                <li key={factor.feature}>
                  <span>{String(index + 1).padStart(2, "0")}</span>
                  <div><strong>{factor.display_label}</strong><small>{factor.direction === "increases" ? "Adding cognitive demand" : "Supporting your capacity"}</small></div>
                  <i className={factor.direction === "increases" ? "signal-up" : "signal-down"}>{factor.direction === "increases" ? "↗" : "↘"}</i>
                </li>
              ))}
            </ol>
          )}
        </article>

        <article className="insight-card freshness-card">
          <span className="overline">Quietly current</span>
          <h2>Signal freshness</h2>
          <div className="freshness-list">
            {freshness.length === 0 && <p className="empty-copy">Waiting for your first device signal.</p>}
            {freshness.slice(0, 5).map(([device, seconds]) => (
              <div key={device}>
                <span><i className={seconds < 60 ? "fresh" : ""} />{sentenceCase(device)}</span>
                <strong>{seconds < 60 ? "Now" : `${Math.round(seconds / 60)}m`}</strong>
              </div>
            ))}
          </div>
          <p className="privacy-note">Only derived signals are held. Raw audio, video and message content never enter your profile.</p>
        </article>
      </section>

      <section className="panel trend-panel">
        <div className="section-heading compact-heading">
          <div><span className="overline">The last fifteen minutes</span><h2>Your rhythm, not just a score</h2></div>
          <span className="section-note">Every point calculated on this PC</span>
        </div>
        <TrendChart
          data={chartData}
          height={310}
          yDomain={[0, 100]}
          lines={[
            { key: "cognitive_load", color: "#9e4b36", label: "Cognitive load" },
            { key: "fatigue_risk", color: "#c7984f", label: "Fatigue risk" },
            { key: "focus_stability", color: "#728b7a", label: "Focus stability" },
            { key: "intervention_urgency", color: "#171815", label: "Intervention signal" },
          ]}
        />
      </section>

      {showDemoControls && <section className="simulation-drawer">
        <div>
          <span className="overline">Demonstration atelier</span>
          <h2>Rehearse a cognitive moment</h2>
          <p>Scenarios are always visibly labeled and never presented as live personal data.</p>
        </div>
        <div className="sim-controls">
          <label>
            <span>Scenario</span>
            <select value={selectedScenario} onChange={(event) => setSelectedScenario(event.target.value)} disabled={simRunning}>
              {scenarios.map((scenario) => <option key={scenario.key} value={scenario.key}>{scenario.label}</option>)}
            </select>
          </label>
          {!simRunning ? <button onClick={startSim}>Begin private rehearsal <span>→</span></button> : <button className="btn-danger" onClick={stopSim}>End rehearsal</button>}
        </div>
      </section>}

      <footer className="personal-footer">
        <span>Seventh Sense</span>
        <p>{state.disclaimer}</p>
        <strong>Private by architecture.</strong>
      </footer>
    </div>
  );
}
