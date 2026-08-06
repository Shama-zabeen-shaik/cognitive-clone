import { useCallback, useEffect, useState } from "react";
import { useLiveSocket } from "../hooks/useWebSocket";
import { rb3Service } from "../services/rb3";
import type {
  DeviceCommandAckEvent,
  DeviceStateEvent,
  SignalHistoryPoint,
  WsEnvelope,
} from "../types/api";

// ---------------------------------------------------------------------------
// Local types (RB3-specific)
// ---------------------------------------------------------------------------

interface Rb3DeviceState {
  connected: boolean;
  device_id: string | null;
  session_id: string | null;
  transport_mode: string | null;
  capabilities: Array<{ name: string; state: string; notes?: string }>;
  last_heartbeat: string | null;
  last_feature_at: string | null;
  last_sequence_number: number | null;
  queue_size_reported: number | null;
  capture_paused: boolean;
  baseline_maturity: number | null;
  source_mode: string;
}

interface TrackedCommand {
  command_id: string;
  control_type: string;
  status: string;
  detail: string | null;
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
  direct_backend: "Direct backend",
  stub: "Real hardware stub",
};

function maturityBar(maturity: number | null): string {
  if (maturity === null) return "—";
  const pct = Math.round(maturity * 100);
  const bar = "█".repeat(Math.round(maturity * 10)) + "░".repeat(10 - Math.round(maturity * 10));
  return `${bar} ${pct}%`;
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export function Rb3Device() {
  const [state, setState] = useState<Rb3DeviceState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [commands, setCommands] = useState<TrackedCommand[]>([]);
  const [recentSignals, setRecentSignals] = useState<SignalHistoryPoint[] | null>(null);

  const refresh = useCallback(() => {
    rb3Service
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
        if (evt.device_type === "rb3_vision") refresh();
      } else if (envelope.topic === "device.command_ack") {
        const evt = envelope.payload as DeviceCommandAckEvent & { device_type?: string };
        if (evt.device_type === "rb3_vision") {
          setCommands((prev: TrackedCommand[]) =>
            prev.map((c: TrackedCommand) =>
              c.command_id === evt.command_id
                ? { ...c, status: evt.status, detail: evt.detail }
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

  const dispatch = (label: string, controlType: string, extra?: object) =>
    runAction(label, async () => {
      const res = await rb3Service.dispatchCommand(controlType, extra);
      setCommands((prev) =>
        [
          {
            command_id: res.command_id,
            control_type: res.control_type,
            status: "pending",
            detail: null,
            issued_at: res.issued_at,
          },
          ...prev,
        ].slice(0, 20),
      );
    });

  const viewLatestSignals = () =>
    runAction("View latest signals", async () => {
      if (!state?.device_id) throw new Error("No RB3 device has registered yet.");
      const points = await rb3Service.recentSignals(state.device_id, 15);
      setRecentSignals(points);
    });

  const simulateDisconnection = () =>
    runAction("Simulate disconnection", async () => {
      await rb3Service.forceDisconnect();
      refresh();
    });

  const isSimulated = state?.source_mode === "simulated" || state?.transport_mode === "mock";

  return (
    <div className="page">
      <div className="page-header">
        <h1>RB3 Vision Kit</h1>
        <div className="page-header-right">
          {isSimulated && (
            <span className="status-pill" style={{ background: "#1e40af", color: "#fff", marginRight: 8 }}>
              SIMULATED — physical RB3 device NOT connected
            </span>
          )}
          <span
            className={`ws-dot ${wsConnected ? "ws-connected" : "ws-disconnected"}`}
            title={wsConnected ? "WebSocket connected" : "WebSocket disconnected"}
          />
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* ---- Privacy banner ---- */}
      <div className="panel" style={{ background: "#0b3d2e", borderColor: "#166534" }}>
        <div className="panel-title" style={{ color: "#bbf7d0" }}>Privacy architecture</div>
        <p style={{ fontSize: "0.85em", color: "#bbf7d0" }}>
          CAPTURE → DERIVE → DISCARD: every frame is captured, reduced to non-identifying derived
          features, and discarded on-device before anything leaves it. No face recognition, no raw
          video, no biometric identification, no employee-surveillance framing, no emotion/mood
          inference, no productivity scoring.
        </p>
      </div>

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
          <div className="kv">
            <span>Capture paused</span>
            <strong className={state?.capture_paused ? "status-pill" : "status-pill status-completed"}>
              {state?.capture_paused ? "yes" : "no"}
            </strong>
          </div>
          {!state?.connected && (
            <p className="hint">
              No RB3 device is connected. Run the mock stream to connect a simulated device:
              <br />
              <code>python -m apps.rb3-vision-context.src.cli run --scenario stable_desk_work</code>
            </p>
          )}
        </div>

        <div className="panel">
          <div className="panel-title">Synchronization</div>
          <div className="kv"><span>Last heartbeat</span><strong>{state?.last_heartbeat ? new Date(state.last_heartbeat).toLocaleTimeString() : "—"}</strong></div>
          <div className="kv"><span>Last feature event</span><strong>{state?.last_feature_at ? new Date(state.last_feature_at).toLocaleTimeString() : "—"}</strong></div>
          <div className="kv"><span>Last sequence number</span><strong>{state?.last_sequence_number ?? "—"}</strong></div>
          <div className="kv"><span>Device-reported queue size</span><strong>{state?.queue_size_reported ?? "—"}</strong></div>
        </div>

        <div className="panel">
          <div className="panel-title">Environmental baseline</div>
          <div className="kv">
            <span>Baseline maturity</span>
            <strong style={{ fontFamily: "monospace" }}>{maturityBar(state?.baseline_maturity ?? null)}</strong>
          </div>
          <p className="hint">
            Baseline maturity 0–100%: features relative to environmental baseline are only emitted
            once maturity is sufficient. No diagnosis, no medical claims.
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
          <button disabled={busy !== null} onClick={() => dispatch("Pause capture", "PAUSE_CAPTURE")}>
            Pause capture
          </button>
          <button disabled={busy !== null} onClick={() => dispatch("Resume capture", "RESUME_CAPTURE")}>
            Resume capture
          </button>
          <button disabled={busy !== null} onClick={() => dispatch("Recalibrate baseline", "RECALIBRATE_BASELINE")}>
            Recalibrate baseline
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
          <p className="hint">No RB3 device is connected — command dispatch will return 409 until one registers.</p>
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
                <th>Control type</th>
                <th>Status</th>
                <th>Detail</th>
                <th>Issued</th>
              </tr>
            </thead>
            <tbody>
              {commands.map((c) => (
                <tr key={c.command_id}>
                  <td>{c.control_type}</td>
                  <td>{c.status}</td>
                  <td>{c.detail ?? "—"}</td>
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
          <div className="panel-title">Latest RB3 signals (last 15 minutes)</div>
          {recentSignals.length === 0 && <p className="hint">No RB3 signals received in this window.</p>}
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
          <li>No real RB3 Gen 2 Vision Kit hardware is connected. All data is simulated unless transport_mode = direct_backend with verified tooling.</li>
          <li>No camera device path, QIM/QNN SDK invocation, or NPU execution has been verified against this repository.</li>
          <li>No face recognition, no raw video/image storage or transmission, no biometric identification.</li>
          <li>Posture-proxy scores (slouch, head-forward) are coarse derived signals, not verified pose-estimation output.</li>
          <li>No diagnosis, no medical claims. These are early-warning environmental/wellness estimates based on recent patterns.</li>
          <li>Baseline maturity must reach sufficient sample count before relative-to-baseline features are emitted.</li>
        </ul>
      </div>
    </div>
  );
}
