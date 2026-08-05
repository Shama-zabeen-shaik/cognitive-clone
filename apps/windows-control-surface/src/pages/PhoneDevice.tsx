import { useCallback, useEffect, useState } from "react";
import { useLiveSocket } from "../hooks/useWebSocket";
import { phoneService } from "../services/phone";
import type {
  CommandType,
  DeviceCommandAckEvent,
  DeviceStateEvent,
  PhoneDeviceState,
  SignalHistoryPoint,
  WsEnvelope,
} from "../types/api";

interface TrackedCommand {
  command_id: string;
  command_type: CommandType;
  status: string;
  detail: string | null;
  dispatched_at: string;
}

const CAPABILITY_LABELS: Record<string, string> = {
  operational: "Operational",
  permission_denied: "Permission denied",
  disabled: "Disabled",
  unsupported: "Unsupported",
  failed: "Failed",
  temporarily_unavailable: "Temporarily unavailable",
  not_yet_validated_on_physical_device: "Not yet validated on physical device",
};

export function PhoneDevice() {
  const [state, setState] = useState<PhoneDeviceState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [commands, setCommands] = useState<TrackedCommand[]>([]);
  const [recentSignals, setRecentSignals] = useState<SignalHistoryPoint[] | null>(null);

  const refresh = useCallback(() => {
    phoneService
      .state()
      .then(setState)
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    refresh();
    const interval = setInterval(refresh, 4000);
    return () => clearInterval(interval);
  }, [refresh]);

  const onWsMessage = useCallback((envelope: WsEnvelope) => {
    if (envelope.topic === "device.state") {
      const evt = envelope.payload as DeviceStateEvent;
      if (evt.device_type === "phone") refresh();
    } else if (envelope.topic === "device.command_ack") {
      const evt = envelope.payload as DeviceCommandAckEvent;
      setCommands((prev) =>
        prev.map((c) => (c.command_id === evt.command_id ? { ...c, status: evt.status, detail: evt.detail } : c)),
      );
    }
  }, [refresh]);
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

  const dispatch = (label: string, commandType: CommandType) =>
    runAction(label, async () => {
      const res = await phoneService.dispatchCommand(commandType);
      setCommands((prev) =>
        [
          { command_id: res.command_id, command_type: res.command_type, status: "pending", detail: null, dispatched_at: res.dispatched_at },
          ...prev,
        ].slice(0, 20),
      );
    });

  const viewLatestContext = () =>
    runAction("View latest context", async () => {
      if (!state?.device_id) throw new Error("No phone has registered yet -- nothing to inspect.");
      const points = await phoneService.recentSignals(state.device_id, 15);
      setRecentSignals(points);
    });

  const simulateDisconnection = () =>
    runAction("Simulate disconnection", async () => {
      await phoneService.forceDisconnect();
      refresh();
    });

  const inspectSynchronization = () =>
    runAction("Inspect synchronization", async () => {
      refresh();
      const updated = await Promise.all(
        commands.map(async (c) => {
          try {
            const status = await phoneService.commandStatus(c.command_id);
            return { ...c, status: status.status, detail: status.detail };
          } catch {
            return c;
          }
        }),
      );
      setCommands(updated);
    });

  return (
    <div className="page">
      <div className="page-header">
        <h1>Phone Device</h1>
        <div className="page-header-right">
          <span className={`ws-dot ${wsConnected ? "ws-connected" : "ws-disconnected"}`} title={wsConnected ? "WebSocket connected" : "WebSocket disconnected"} />
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="panel-grid">
        <div className="panel">
          <div className="panel-title">Status</div>
          <div className="kv">
            <span>Connected</span>
            <strong className={state?.connected ? "status-pill status-completed" : "status-pill"}>
              {state?.connected ? "yes" : "no"}
            </strong>
          </div>
          <div className="kv"><span>Device ID</span><strong>{state?.device_id ?? "—"}</strong></div>
          <div className="kv"><span>Session ID</span><strong>{state?.session_id ?? "—"}</strong></div>
          <div className="kv"><span>Connection mode</span><strong>{state?.connection_mode ?? "—"}</strong></div>
          <p className="hint">
            No physical phone has been connected to this session yet unless the fields above are populated --
            see docs/protocol/android-device-protocol.md for the pairing flow.
          </p>
        </div>

        <div className="panel">
          <div className="panel-title">Synchronization</div>
          <div className="kv"><span>Last heartbeat</span><strong>{state?.last_heartbeat ? new Date(state.last_heartbeat).toLocaleTimeString() : "—"}</strong></div>
          <div className="kv"><span>Last event</span><strong>{state?.last_event_at ? new Date(state.last_event_at).toLocaleTimeString() : "—"}</strong></div>
          <div className="kv"><span>Last sequence number</span><strong>{state?.last_sequence_number ?? "—"}</strong></div>
          <div className="kv"><span>Phone-reported queue size</span><strong>{state?.queue_size_reported ?? "—"}</strong></div>
        </div>

        <div className="panel">
          <div className="panel-title">Capabilities</div>
          {(!state || state.capabilities.length === 0) && <p className="hint">No capability report received yet.</p>}
          {state?.capabilities.map((cap) => (
            <div className="kv" key={cap.name}>
              <span>{cap.name}</span>
              <strong>
                {CAPABILITY_LABELS[cap.state] ?? cap.state}
                {cap.required_user_action ? ` — ${cap.required_user_action}` : ""}
              </strong>
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">Developer Controls</div>
        <div className="button-row">
          <button disabled={busy !== null} onClick={() => dispatch("Ping phone", "PING")}>Ping phone</button>
          <button disabled={busy !== null} onClick={() => dispatch("Request check-in", "REQUEST_CHECKIN")}>Request check-in</button>
          <button disabled={busy !== null} onClick={() => dispatch("Show nudge", "SHOW_NUDGE")}>Show nudge</button>
          <button disabled={busy !== null} onClick={() => dispatch("Start breathing", "START_BREATHING")}>Start breathing</button>
          <button disabled={busy !== null} onClick={() => dispatch("Cancel intervention", "CANCEL_INTERVENTION")}>Cancel intervention</button>
          <button disabled={busy !== null} onClick={viewLatestContext}>View latest context</button>
          <button className="btn-danger" disabled={busy !== null} onClick={simulateDisconnection}>Simulate disconnection</button>
          <button disabled={busy !== null} onClick={inspectSynchronization}>Inspect synchronization</button>
        </div>
        {busy && <p className="hint">Running: {busy}…</p>}
        {!state?.connected && <p className="hint">No phone is connected -- command dispatch will return 409 until one registers.</p>}
      </div>

      <div className="panel">
        <div className="panel-title">Recent dispatched commands</div>
        {commands.length === 0 && <p className="hint">No commands dispatched this session yet.</p>}
        {commands.length > 0 && (
          <table className="data-table">
            <thead>
              <tr>
                <th>Command</th>
                <th>Status</th>
                <th>Detail</th>
                <th>Dispatched</th>
              </tr>
            </thead>
            <tbody>
              {commands.map((c) => (
                <tr key={c.command_id}>
                  <td>{c.command_type}</td>
                  <td>{c.status}</td>
                  <td>{c.detail ?? "—"}</td>
                  <td>{new Date(c.dispatched_at).toLocaleTimeString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {recentSignals && (
        <div className="panel">
          <div className="panel-title">Latest phone context (last 15 minutes)</div>
          {recentSignals.length === 0 && <p className="hint">No phone signals received in this window.</p>}
          {recentSignals.length > 0 && (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Signal</th>
                  <th>Value</th>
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
                      <td>{p.source_mode}</td>
                      <td>{new Date(p.timestamp).toLocaleTimeString()}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}
