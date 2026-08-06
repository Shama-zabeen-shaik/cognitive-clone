import { useCallback, useEffect, useState } from "react";
import { useLiveSocket } from "../hooks/useWebSocket";
import { watchService } from "../services/watch";
import type {
  DeviceCommandAckEvent,
  DeviceStateEvent,
  SignalHistoryPoint,
  WsEnvelope,
} from "../types/api";

// ---------------------------------------------------------------------------
// Local types (watch-specific)
// ---------------------------------------------------------------------------

interface WatchDeviceState {
  connected: boolean;
  device_id: string | null;
  session_id: string | null;
  transport_mode: string | null;
  capabilities: Array<{ name: string; state: string; notes?: string }>;
  last_heartbeat: string | null;
  last_feature_at: string | null;
  last_sequence_number: number | null;
  queue_size_reported: number | null;
  battery_level: number | null;
  baseline_maturity: number | null;
  source_mode: string;
}

interface TrackedCommand {
  command_id: string;
  intervention_type: string;
  status: string;
  detail: string | null;
  user_feedback: string | null;
  issued_at: string;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const CAPABILITY_STATE_LABELS: Record<string, string> = {
  verified_available: "✅ Verified available",
  verified_unavailable: "❌ Verified unavailable",
  permission_denied: "🔒 Permission denied",
  temporarily_unavailable: "⏳ Temporarily unavailable",
  unsupported: "🚫 Unsupported",
  unknown: "❓ Unknown",
  simulated: "🔵 Simulated",
};

const TRANSPORT_LABELS: Record<string, string> = {
  mock: "Mock (simulated)",
  mobile_relay: "Mobile relay (simulated)",
  direct_backend: "Direct backend",
  stub: "Real hardware stub",
};

function batteryBar(level: number | null): string {
  if (level === null) return "—";
  const pct = Math.round(level * 100);
  const bar = "█".repeat(Math.round(level * 10)) + "░".repeat(10 - Math.round(level * 10));
  return `${bar} ${pct}%`;
}

function maturityBar(maturity: number | null): string {
  if (maturity === null) return "—";
  const pct = Math.round(maturity * 100);
  const bar = "█".repeat(Math.round(maturity * 10)) + "░".repeat(10 - Math.round(maturity * 10));
  return `${bar} ${pct}%`;
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export function WatchDevice() {
  const [state, setState] = useState<WatchDeviceState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [commands, setCommands] = useState<TrackedCommand[]>([]);
  const [recentSignals, setRecentSignals] = useState<SignalHistoryPoint[] | null>(null);

  const refresh = useCallback(() => {
    watchService
      .state()
      .then(setState)
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, 4000);
    return () => clearInterval(interval);
  }, [refresh]);

  const onWsMessage = useCallback(
    (envelope: WsEnvelope) => {
      if (envelope.topic === "device.state") {
        const evt = envelope.payload as DeviceStateEvent;
        if (evt.device_type === "watch") refresh();
      } else if (envelope.topic === "device.command_ack") {
        const evt = envelope.payload as DeviceCommandAckEvent & { user_feedback?: string };
        if (evt.device_type === "watch") {
          setCommands((prev) =>
            prev.map((c) =>
              c.command_id === evt.command_id
                ? { ...c, status: evt.status, detail: evt.detail, user_feedback: evt.user_feedback ?? null }
                : c,
            ),
          );
        }
      }
    },
    [refresh],
  );
  const { connected: wsConnected } = useLiveSocket(onWsMessage);

  const runAction = async (label: string, action: () => Promise<void>) => {
    setBusy(label);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(null);
    }
  };

  const dispatch = (label: string, interventionType: string, extra?: object) =>
    runAction(label, async () => {
      const res = await watchService.dispatchCommand(interventionType, extra);
      setCommands((prev) =>
        [
          {
            command_id: res.command_id,
            intervention_type: res.intervention_type,
            status: "pending",
            detail: null,
            user_feedback: null,
            issued_at: res.issued_at,
          },
          ...prev,
        ].slice(0, 20),
      );
    });

  const viewLatestSignals = () =>
    runAction("View latest signals", async () => {
      if (!state?.device_id) throw new Error("No watch has registered yet.");
      const points = await watchService.recentSignals(state.device_id, 15);
      setRecentSignals(points);
    });

  const simulateDisconnection = () =>
    runAction("Simulate disconnection", async () => {
      await watchService.forceDisconnect();
      refresh();
    });

  const isSimulated = state?.source_mode === "simulated" || state?.transport_mode === "mock";

  return (
    <div className="page">
      <div className="page-header">
        <h1>Watch Device</h1>
        <div className="page-header-right">
          {isSimulated && (
            <span className="status-pill" style={{ background: "#1e40af", color: "#fff", marginRight: 8 }}>
              SIMULATED — physical watch NOT connected
            </span>
          )}
          <span
            className={`ws-dot ${wsConnected ? "ws-connected" : "ws-disconnected"}`}
            title={wsConnected ? "WebSocket connected" : "WebSocket disconnected"}
          />
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* ---- Status + Sync ---- */}
      <div className="panel-grid">
        <div className="panel">
          <div className="panel-title">Status</div>
          <div className="kv">
            <span>Connected</span>
            <strong className={state?.connected ? "status-pill status-completed" : "status-pill"}>
              {state?.connected ? "yes" : "no"}
            </strong>
          </div>
          <div className="kv">
            <span>Source mode</span>
            <strong className={isSimulated ? "status-pill" : "status-pill status-completed"}>
              {state?.source_mode ?? "—"}
            </strong>
          </div>
          <div className="kv"><span>Transport</span><strong>{TRANSPORT_LABELS[state?.transport_mode ?? ""] ?? state?.transport_mode ?? "—"}</strong></div>
          <div className="kv"><span>Device ID</span><strong>{state?.device_id ?? "—"}</strong></div>
          <div className="kv"><span>Session ID</span><strong>{state?.session_id ?? "—"}</strong></div>
          {!state?.connected && (
            <p className="hint">
              No watch is connected. Run the mock stream to connect a simulated watch:
              <br />
              <code>python -m apps.watch-ingestion.src.cli run --scenario stable_focus</code>
            </p>
          )}
        </div>

        <div className="panel">
          <div className="panel-title">Synchronization</div>
          <div className="kv"><span>Last heartbeat</span><strong>{state?.last_heartbeat ? new Date(state.last_heartbeat).toLocaleTimeString() : "—"}</strong></div>
          <div className="kv"><span>Last feature event</span><strong>{state?.last_feature_at ? new Date(state.last_feature_at).toLocaleTimeString() : "—"}</strong></div>
          <div className="kv"><span>Last sequence number</span><strong>{state?.last_sequence_number ?? "—"}</strong></div>
          <div className="kv"><span>Watch-reported queue size</span><strong>{state?.queue_size_reported ?? "—"}</strong></div>
        </div>

        <div className="panel">
          <div className="panel-title">Body Signals</div>
          <div className="kv">
            <span>Battery</span>
            <strong style={{ fontFamily: "monospace" }}>{batteryBar(state?.battery_level ?? null)}</strong>
          </div>
          <div className="kv">
            <span>Baseline maturity</span>
            <strong style={{ fontFamily: "monospace" }}>{maturityBar(state?.baseline_maturity ?? null)}</strong>
          </div>
          <p className="hint">
            Baseline maturity 0–100%: features relative to personal baseline are only emitted once maturity ≥ 30%.
            No diagnosis, no medical claims.
          </p>
        </div>
      </div>

      {/* ---- Capabilities ---- */}
      <div className="panel">
        <div className="panel-title">Capabilities</div>
        {(!state || state.capabilities.length === 0) && (
          <p className="hint">No capability report received yet.</p>
        )}
        {state && state.capabilities.length > 0 && (
          <table className="data-table">
            <thead>
              <tr>
                <th>Capability</th>
                <th>State</th>
                <th>Notes</th>
              </tr>
            </thead>
            <tbody>
              {state.capabilities.map((cap) => (
                <tr key={cap.name}>
                  <td>{cap.name}</td>
                  <td>{CAPABILITY_STATE_LABELS[cap.state] ?? cap.state}</td>
                  <td style={{ fontSize: "0.8em", color: "#6b7280" }}>{cap.notes ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* ---- Developer Controls ---- */}
      <div className="panel">
        <div className="panel-title">
          Developer Controls
          <span style={{ fontSize: "0.75em", color: "#6b7280", marginLeft: 8 }}>
            (dev mode only — hidden in production)
          </span>
        </div>
        <div className="button-row">
          <button disabled={busy !== null} onClick={() => dispatch("Guided breathing", "GUIDED_BREATHING")}>
            Guided breathing
          </button>
          <button disabled={busy !== null} onClick={() => dispatch("Movement reset", "MOVEMENT_RESET")}>
            Movement reset
          </button>
          <button disabled={busy !== null} onClick={() => dispatch("Grounding reset", "GROUNDING_RESET")}>
            Grounding reset
          </button>
          <button disabled={busy !== null} onClick={() => dispatch("Quiet check-in", "QUIET_CHECK_IN")}>
            Quiet check-in
          </button>
          <button disabled={busy !== null} onClick={() => dispatch("Cancel", "CANCEL")}>
            Cancel intervention
          </button>
          <button disabled={busy !== null} onClick={viewLatestSignals}>
            View latest signals
          </button>
          <button className="btn-danger" disabled={busy !== null} onClick={simulateDisconnection}>
            Simulate disconnection
          </button>
        </div>
        {busy && <p className="hint">Running: {busy}…</p>}
        {!state?.connected && (
          <p className="hint">No watch is connected — command dispatch will return 409 until one registers.</p>
        )}
      </div>

      {/* ---- Recent commands ---- */}
      <div className="panel">
        <div className="panel-title">Recent dispatched commands</div>
        {commands.length === 0 && <p className="hint">No commands dispatched this session yet.</p>}
        {commands.length > 0 && (
          <table className="data-table">
            <thead>
              <tr>
                <th>Intervention</th>
                <th>Status</th>
                <th>Detail</th>
                <th>User feedback</th>
                <th>Issued</th>
              </tr>
            </thead>
            <tbody>
              {commands.map((c) => (
                <tr key={c.command_id}>
                  <td>{c.intervention_type}</td>
                  <td>{c.status}</td>
                  <td>{c.detail ?? "—"}</td>
                  <td>{c.user_feedback ?? "—"}</td>
                  <td>{new Date(c.issued_at).toLocaleTimeString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* ---- Recent signals ---- */}
      {recentSignals && (
        <div className="panel">
          <div className="panel-title">Latest watch signals (last 15 minutes)</div>
          {recentSignals.length === 0 && <p className="hint">No watch signals received in this window.</p>}
          {recentSignals.length > 0 && (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Signal</th>
                  <th>Value</th>
                  <th>Quality</th>
                  <th>Source</th>
                  <th>Time</th>
                </tr>
              </thead>
              <tbody>
                {recentSignals
                  .slice()
                  .reverse()
                  .map((p) => (
                    <tr key={`${p.timestamp}-${p.signal_type}-${p.value}`}>
                      <td>{p.signal_type}</td>
                      <td>{p.value.toFixed(3)}</td>
                      <td>{(p as any).quality?.toFixed(2) ?? "—"}</td>
                      <td>{p.source_mode}</td>
                      <td>{new Date(p.timestamp).toLocaleTimeString()}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* ---- Limitations ---- */}
      <div className="panel">
        <div className="panel-title">Limitations</div>
        <ul style={{ fontSize: "0.85em", color: "#6b7280", paddingLeft: "1.2em" }}>
          <li>No real WRD6100 hardware is connected. All data is simulated unless transport_mode = direct_backend or mobile_relay with verified tooling.</li>
          <li>Haptic actuator: simulated only — physical watch NOT vibrated.</li>
          <li>HR, skin temperature, and wear detection: simulated only.</li>
          <li>No diagnosis, no medical claims. These are early-warning wellness estimates based on recent patterns.</li>
          <li>Baseline maturity must reach ≥ 30% before relative-to-baseline features are emitted.</li>
        </ul>
      </div>
    </div>
  );
}
