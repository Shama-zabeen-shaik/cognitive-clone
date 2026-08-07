import { useCallback, useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import { SourceModeBadge } from "../components/SourceModeBadge";
import { TrendChart } from "../components/TrendChart";
import { useLiveSocket } from "../hooks/useWebSocket";
import { dashboardService } from "../services/dashboard";
import { simulationService } from "../services/simulation";
import type {
  CurrentState,
  DeviceContribution,
  ScenarioMeta,
  StateHistoryPoint,
  SupportActionResponse,
  WorkweekOverview,
  WsEnvelope,
} from "../types/api";

const PHASE_COPY: Record<CurrentState["orchestration_phase"], { eyebrow: string; title: string; body: string }> = {
  observing: {
    eyebrow: "Quiet observation",
    title: "Your environment is holding steady.",
    body: "The Cognitive Clone is listening across every available surface without interrupting your work.",
  },
  context_assembling: {
    eyebrow: "A shift was noticed",
    title: "Gathering context before speaking.",
    body: "One pattern changed. Other devices are being consulted before any support is suggested.",
  },
  pattern_confirmed: {
    eyebrow: "Cross-device pattern",
    title: "More than one signal is moving together.",
    body: "The pattern is consistent across independent devices. A gentle response is available, never imposed.",
  },
  support_ready: {
    eyebrow: "Support is ready",
    title: "One quiet minute could create more room.",
    body: "Fresh body, posture, workspace or digital-context signals align strongly enough to offer support.",
  },
  support_active: {
    eyebrow: "Multiverse in motion",
    title: "Your devices are breathing together.",
    body: "Phone guidance, watch haptics and the physical workspace are synchronized around one private moment.",
  },
  recovery_observed: {
    eyebrow: "Recovery observed",
    title: "The pattern is returning toward baseline.",
    body: "The system is watching the response without assuming how you feel.",
  },
};

const DEVICE_GLYPHS: Record<string, string> = {
  laptop: "X",
  watch: "W",
  rb3_vision: "R",
  arduino: "A",
  phone: "P",
};

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning.";
  if (hour < 18) return "Good afternoon.";
  return "Good evening.";
}

function formatFreshness(seconds: number | null) {
  if (seconds === null) return "No signal";
  if (seconds < 10) return "Now";
  if (seconds < 60) return `${Math.round(seconds)}s ago`;
  return `${Math.round(seconds / 60)}m ago`;
}

function formatPhase(value: string) {
  return value.replace(/_/g, " ").replace(/^./, (letter) => letter.toUpperCase());
}

function DeviceNode({ device, index }: { device: DeviceContribution; index: number }) {
  return (
    <article className={`multiverse-device multiverse-device-${index} status-${device.status}`}>
      <div className="device-glyph">
        <span>{DEVICE_GLYPHS[device.device_type] ?? "•"}</span>
        <i />
      </div>
      <div className="multiverse-device-copy">
        <header>
          <strong>{device.device_name}</strong>
          <small>{device.status === "local" ? "Local" : formatFreshness(device.freshness_seconds)}</small>
        </header>
        <p>{device.role}</p>
        <dl>
          {device.metrics.slice(0, 2).map((metric) => (
            <div key={metric.label} className={`metric-${metric.tone}`}>
              <dt>{metric.label}</dt>
              <dd>{metric.value}</dd>
            </div>
          ))}
        </dl>
      </div>
    </article>
  );
}

export function LiveState() {
  const [state, setState] = useState<CurrentState | null>(null);
  const [history, setHistory] = useState<StateHistoryPoint[]>([]);
  const [workweek, setWorkweek] = useState<WorkweekOverview | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioMeta[]>([]);
  const [selectedScenario, setSelectedScenario] = useState("");
  const [simRunning, setSimRunning] = useState(false);
  const [supportBusy, setSupportBusy] = useState(false);
  const [supportResult, setSupportResult] = useState<SupportActionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const showDemoControls = new URLSearchParams(window.location.search).has("demo");

  const refresh = useCallback(async () => {
    try {
      const [current, recent, week] = await Promise.all([
        dashboardService.currentState(),
        dashboardService.history(15),
        dashboardService.workweek(),
      ]);
      setState(current);
      setHistory(recent.points);
      setWorkweek(week);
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

  const chartData = useMemo(() => history.map((point) => ({
    time: new Date(point.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    cognitive_load: point.cognitive_load,
    fatigue_risk: point.fatigue_risk,
    focus_stability: point.focus_stability,
    intervention_urgency: point.intervention_urgency,
  })), [history]);

  const startSupport = async () => {
    setSupportBusy(true);
    try {
      const result = await dashboardService.support("guided_breathing", 60);
      setSupportResult(result);
      await refresh();
    } catch (supportError) {
      setError(String(supportError));
    } finally {
      setSupportBusy(false);
    }
  };

  const clearSupport = async () => {
    setSupportBusy(true);
    try {
      const result = await dashboardService.support("clear", 60);
      setSupportResult(result);
      await refresh();
    } catch (supportError) {
      setError(String(supportError));
    } finally {
      setSupportBusy(false);
    }
  };

  const startSim = async () => {
    if (!selectedScenario) return;
    await simulationService.start(selectedScenario);
    setSimRunning(true);
  };

  const stopSim = async () => {
    await simulationService.stop();
    setSimRunning(false);
  };

  if (!state) {
    return (
      <div className="page premium-loading">
        <span className="loading-orbit" />
        <p>{error ? "The local intelligence is waiting for its private service." : "Assembling your cognitive multiverse…"}</p>
      </div>
    );
  }

  const phaseCopy = PHASE_COPY[state.orchestration_phase] ?? PHASE_COPY.observing;
  const devices = state.device_contributions ?? [];
  const evidence = state.live_evidence ?? [];
  const confidence = state.confidence_breakdown;
  const freshDevices = devices.filter((device) => device.status === "live" || device.status === "local").length;
  const externalDevices = devices.filter((device) => device.device_type !== "laptop");
  const liveExternalDevices = externalDevices.filter((device) => device.status === "live").length;
  const supportActive = state.orchestration_phase === "support_active";

  return (
    <div className={`page multiverse-page phase-${state.orchestration_phase}`}>
      <header className="multiverse-header">
        <div>
          <span className="overline">Cognitive Clone · Local multiverse</span>
          <h1>{greeting()}</h1>
        </div>
        <div className="header-status">
          <SourceModeBadge mode={state.source_mode} />
          <span className={`connection-chip ${connected ? "is-connected" : ""}`}>
            <i /> {connected ? "Live locally" : "Reconnecting"}
          </span>
          <span className="privacy-chip">Cloud calls {state.edge_proof?.cloud_calls ?? 0}</span>
        </div>
      </header>

      {error && <div className="alert alert-error">{error}</div>}

      <section className="multiverse-stage">
        <div className="stage-ambient stage-ambient-one" />
        <div className="stage-ambient stage-ambient-two" />
        <div className="stage-introduction">
          <span className="phase-index">{String(["observing", "context_assembling", "pattern_confirmed", "support_ready", "support_active", "recovery_observed"].indexOf(state.orchestration_phase) + 1).padStart(2, "0")}</span>
          <span className="hero-eyebrow"><i /> {phaseCopy.eyebrow}</span>
          <h2>{phaseCopy.title}</h2>
          <p>{phaseCopy.body}</p>
          <div className="stage-state-line">
            <span>{formatPhase(state.orchestration_phase)}</span>
            <i />
            <span>{liveExternalDevices}/{externalDevices.length || 4} external companions live</span>
          </div>
        </div>

        <div className="clone-constellation" aria-label="Live Cognitive Clone device constellation">
          <div className="constellation-rings" aria-hidden="true"><i /><i /><i /></div>
          <div className="clone-core" style={{ "--confidence": `${state.confidence * 360}deg` } as CSSProperties}>
            <div className="clone-core-glow" />
            <div className="clone-core-content">
              <span>Cognitive load proxy</span>
              <strong>{Math.round(state.cognitive_load)}</strong>
              <small>{Math.round(state.confidence * 100)}% contextual confidence</small>
            </div>
          </div>
          <div className="constellation-signal" aria-hidden="true"><i /><i /><i /><i /><i /></div>
          {devices.map((device, index) => <DeviceNode key={device.device_type} device={device} index={index} />)}
        </div>

        <aside className="support-portal">
          <span className="overline">Cognitive buddy</span>
          <h3>{state.support_recommendation.title}</h3>
          <p>{state.support_recommendation.message}</p>
          {supportActive ? (
            <button className="support-button support-button-active" onClick={clearSupport} disabled={supportBusy}>
              <span>{supportBusy ? "Synchronizing…" : "Complete this moment"}</span><i>×</i>
            </button>
          ) : (
            <button className={`support-button ${state.support_recommendation.available ? "" : "support-button-quiet"}`} onClick={startSupport} disabled={supportBusy}>
              <span>{supportBusy ? "Synchronizing…" : state.support_recommendation.available ? "Start one guided breath" : "Choose a guided breath"}</span><i>→</i>
            </button>
          )}
          <small>User controlled · Audio off · Meeting safe</small>
          {supportResult && (
            <div className="support-result">
              {supportResult.results.map((result) => (
                <span key={result.target} className={`result-${result.status}`}><i />{result.target} {result.status}</span>
              ))}
            </div>
          )}
        </aside>
      </section>

      <section className="experience-proof-strip">
        <div><span>Local inference</span><strong>{state.edge_proof?.inference_latency_ms == null ? "Warming" : `${state.edge_proof.inference_latency_ms.toFixed(1)} ms`}</strong></div>
        <div><span>Fresh companions</span><strong>{freshDevices}/{devices.length}</strong></div>
        <div><span>Modality coverage</span><strong>{Math.round((confidence?.modality_coverage ?? 0) * 100)}%</strong></div>
        <div><span>Raw camera retained</span><strong>Never</strong></div>
        <div><span>Processing boundary</span><strong>Local</strong></div>
      </section>

      <section className="evidence-section">
        <div className="section-heading">
          <div><span className="overline">Shared cognitive state</span><h2>What the multiverse knows right now.</h2></div>
          <span className="section-note">Observations, not diagnoses or emotion claims.</span>
        </div>
        <div className="evidence-layout">
          <div className="evidence-stream">
            {evidence.length === 0 && <div className="evidence-empty"><i /><p>Waiting for fresh cross-device evidence.</p></div>}
            {evidence.map((item, index) => (
              <article key={`${item.device_type}-${item.label}`} className={`evidence-item tone-${item.tone}`}>
                <span className="evidence-index">{String(index + 1).padStart(2, "0")}</span>
                <div>
                  <header><span>{item.category.replace(/_/g, " ")}</span><small>{formatFreshness(item.freshness_seconds)}</small></header>
                  <h3>{item.label}</h3>
                  <p>{item.statement}</p>
                </div>
                <strong>{item.display_value}</strong>
              </article>
            ))}
          </div>

          <aside className="confidence-panel">
            <span className="overline">Trust architecture</span>
            <div className="confidence-number"><strong>{Math.round(state.confidence * 100)}</strong><span>%</span></div>
            <h3>Contextual confidence</h3>
            <p>Confidence falls automatically when devices become stale, signals weaken, or personal baselines are immature.</p>
            <dl>
              <div><dt>Fresh modalities</dt><dd>{confidence?.fresh_modalities ?? 0}/{confidence?.expected_modalities ?? 4}</dd></div>
              <div><dt>Signal quality</dt><dd>{Math.round((confidence?.signal_quality ?? 0) * 100)}%</dd></div>
              <div><dt>Cross-modal support</dt><dd>{Math.round((confidence?.cross_modal_support ?? 0) * 100)}%</dd></div>
              <div><dt>Baseline maturity</dt><dd>{Math.round((confidence?.baseline_maturity ?? 0) * 100)}%</dd></div>
            </dl>
          </aside>
        </div>
      </section>

      <section className="cognitive-spectrum">
        <div className="spectrum-heading"><span className="overline">Current cognitive spectrum</span><p>Model outputs remain probabilistic wellness signals.</p></div>
        <div><span>Cognitive load</span><strong>{Math.round(state.cognitive_load)}</strong><i style={{ width: `${state.cognitive_load}%` }} /></div>
        <div><span>Focus stability</span><strong>{Math.round(state.focus_stability)}</strong><i style={{ width: `${state.focus_stability}%` }} /></div>
        <div><span>Fatigue research signal</span><strong>{Math.round(state.fatigue_risk)}</strong><i style={{ width: `${state.fatigue_risk}%` }} /></div>
        <div><span>Support readiness</span><strong>{Math.round(state.intervention_urgency)}</strong><i style={{ width: `${state.intervention_urgency}%` }} /></div>
      </section>

      <section className="panel trend-panel multiverse-trend">
        <div className="section-heading compact-heading">
          <div><span className="overline">The last fifteen minutes</span><h2>A living pattern, not a verdict.</h2></div>
          <span className="section-note">Calculated on this Snapdragon PC</span>
        </div>
        <TrendChart
          data={chartData}
          height={300}
          yDomain={[0, 100]}
          lines={[
            { key: "cognitive_load", color: "#d9b57a", label: "Cognitive load" },
            { key: "focus_stability", color: "#91ad99", label: "Focus stability" },
            { key: "intervention_urgency", color: "#eae3d7", label: "Support readiness" },
          ]}
        />
      </section>

      {workweek && <section className="workweek-section refined-workweek">
        <div className="section-heading">
          <div><span className="overline">Monday through Friday</span><h2>Five days, with provenance visible.</h2></div>
          <span className="section-note">Live is personal. Research is benchmark. Pending is unknown.</span>
        </div>
        <div className="workweek-grid">
          {workweek.days.map((day) => <article key={day.date} className={`workweek-day workweek-${day.provenance}`}>
            <header><span>{day.day_label}</span><i>{day.provenance}</i></header>
            <strong>{day.primary_score === null ? "—" : Math.round(day.primary_score)}</strong>
            <small>{day.primary_label}</small>
            <h3>{day.status_label}</h3>
            <p>{day.source_label}</p>
          </article>)}
        </div>
        <div className="workweek-provenance">
          <p>{workweek.disclaimer}</p>
          {workweek.research_source && <a href={`https://doi.org/${workweek.research_source.doi}`} target="_blank" rel="noreferrer">
            {workweek.research_source.title} · v{workweek.research_source.version} · {workweek.research_source.license}
          </a>}
        </div>
      </section>}

      {showDemoControls && <section className="simulation-drawer">
        <div><span className="overline">Demonstration studio</span><h2>Rehearse a clearly labeled cognitive moment.</h2><p>Scenarios never masquerade as personal live data.</p></div>
        <div className="sim-controls">
          <label><span>Scenario</span><select value={selectedScenario} onChange={(event) => setSelectedScenario(event.target.value)} disabled={simRunning}>{scenarios.map((scenario) => <option key={scenario.key} value={scenario.key}>{scenario.label}</option>)}</select></label>
          {!simRunning ? <button onClick={startSim}>Begin rehearsal <span>→</span></button> : <button className="btn-danger" onClick={stopSim}>End rehearsal</button>}
        </div>
      </section>}

      <footer className="personal-footer">
        <span>Seventh Sense</span>
        <p>{state.disclaimer}</p>
        <strong>One intelligence. Many embodied surfaces.</strong>
      </footer>
    </div>
  );
}
