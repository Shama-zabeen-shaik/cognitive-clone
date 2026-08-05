import { useCallback, useEffect, useState } from "react";
import { ScoreTile } from "../components/ScoreTile";
import { SourceModeBadge } from "../components/SourceModeBadge";
import { TrendChart } from "../components/TrendChart";
import { useLiveSocket } from "../hooks/useWebSocket";
import { dashboardService } from "../services/dashboard";
import { simulationService } from "../services/simulation";
import type { CurrentState, ScenarioMeta, StateHistoryPoint, WsEnvelope } from "../types/api";

export function LiveState() {
  const [state, setState] = useState<CurrentState | null>(null);
  const [history, setHistory] = useState<StateHistoryPoint[]>([]);
  const [scenarios, setScenarios] = useState<ScenarioMeta[]>([]);
  const [selectedScenario, setSelectedScenario] = useState<string>("");
  const [simRunning, setSimRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [cs, hist] = await Promise.all([dashboardService.currentState(), dashboardService.history(15)]);
      setState(cs);
      setHistory(hist.points);
    } catch (e) {
      setError(String(e));
    }
  }, []);

  useEffect(() => {
    refresh();
    simulationService.scenarios().then((r) => {
      setScenarios(r.scenarios);
      setSelectedScenario(r.scenarios[0]?.key ?? "");
    });
    simulationService.status().then((s) => setSimRunning(s.running));
    const interval = setInterval(refresh, 5000);
    return () => clearInterval(interval);
  }, [refresh]);

  const onWsMessage = useCallback((envelope: WsEnvelope) => {
    if (envelope.topic === "dashboard.state") {
      const cs = envelope.payload as CurrentState;
      setState(cs);
      setHistory((prev) =>
        [
          ...prev,
          {
            timestamp: cs.generated_at,
            cognitive_load: cs.cognitive_load,
            fatigue_risk: cs.fatigue_risk,
            focus_stability: cs.focus_stability,
            intervention_urgency: cs.intervention_urgency,
            source_mode: cs.source_mode,
          },
        ].slice(-200),
      );
    }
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

  const chartData = history.map((p) => ({
    time: new Date(p.timestamp).toLocaleTimeString(),
    cognitive_load: p.cognitive_load,
    fatigue_risk: p.fatigue_risk,
    focus_stability: p.focus_stability,
    intervention_urgency: p.intervention_urgency,
  }));

  return (
    <div className="page">
      <div className="page-header">
        <h1>Live State</h1>
        <div className="page-header-right">
          <SourceModeBadge mode={state?.source_mode} />
          <span className={`ws-dot ${connected ? "ws-connected" : "ws-disconnected"}`} title={connected ? "WebSocket connected" : "WebSocket disconnected"} />
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">Simulation</div>
        <div className="sim-controls">
          <select value={selectedScenario} onChange={(e) => setSelectedScenario(e.target.value)} disabled={simRunning}>
            {scenarios.map((s) => (
              <option key={s.key} value={s.key}>
                {s.label}
              </option>
            ))}
          </select>
          {!simRunning ? (
            <button onClick={startSim}>Start scenario</button>
          ) : (
            <button className="btn-danger" onClick={stopSim}>
              Stop
            </button>
          )}
          <span className="hint">{scenarios.find((s) => s.key === selectedScenario)?.description}</span>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {state && (
        <>
          <div className="score-grid">
            <ScoreTile label="Cognitive load" value={state.cognitive_load} />
            <ScoreTile label="Fatigue risk" value={state.fatigue_risk} />
            <ScoreTile label="Focus stability" value={state.focus_stability} invertColor />
            <ScoreTile label="Intervention urgency" value={state.intervention_urgency} />
          </div>

          <div className="panel-grid">
            <div className="panel">
              <div className="panel-title">Current state</div>
              <div className="kv"><span>State label</span><strong>{state.state_label}</strong></div>
              <div className="kv"><span>Confidence</span><strong>{(state.confidence * 100).toFixed(0)}%</strong></div>
              <div className="kv"><span>Active devices</span><strong>{state.active_devices.join(", ") || "none"}</strong></div>
              <div className="kv"><span>Current intervention</span><strong>{state.current_intervention_id ?? "none"}</strong></div>
              <div className="kv"><span>Recovery status</span><strong>{state.recovery_status ?? "n/a"}</strong></div>
              <p className="disclaimer">{state.disclaimer}</p>
            </div>

            <div className="panel">
              <div className="panel-title">Top contributing factors</div>
              {state.top_contributing_factors.length === 0 && <p className="hint">No dominant signals identified yet.</p>}
              <ul className="factor-list">
                {state.top_contributing_factors.map((f) => (
                  <li key={f.feature}>
                    <span className={`factor-dir factor-${f.direction}`}>{f.direction === "increases" ? "▲" : "▼"}</span>
                    {f.display_label}
                  </li>
                ))}
              </ul>
            </div>

            <div className="panel">
              <div className="panel-title">Signal freshness</div>
              {Object.entries(state.signal_freshness_seconds).map(([device, secs]) => (
                <div className="kv" key={device}>
                  <span>{device}</span>
                  <strong>{secs.toFixed(0)}s ago</strong>
                </div>
              ))}
              {Object.keys(state.signal_freshness_seconds).length === 0 && <p className="hint">No signals received yet.</p>}
            </div>
          </div>

          <div className="panel">
            <div className="panel-title">15-minute trend</div>
            <TrendChart
              data={chartData}
              yDomain={[0, 100]}
              lines={[
                { key: "cognitive_load", color: "#e07a5f", label: "Cognitive load" },
                { key: "fatigue_risk", color: "#f2cc8f", label: "Fatigue risk" },
                { key: "focus_stability", color: "#81b29a", label: "Focus stability" },
                { key: "intervention_urgency", color: "#3d405b", label: "Intervention urgency" },
              ]}
            />
          </div>
        </>
      )}
    </div>
  );
}
