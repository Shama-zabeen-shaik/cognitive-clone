import { useEffect, useState } from "react";
import { systemService } from "../services/system";
import type { SystemStatus as SystemStatusType } from "../types/api";

export function SystemStatus() {
  const [status, setStatus] = useState<SystemStatusType | null>(null);

  useEffect(() => {
    const load = () => systemService.status().then(setStatus);
    load();
    const interval = setInterval(load, 4000);
    return () => clearInterval(interval);
  }, []);

  if (!status) return <div className="page">Loading…</div>;

  return (
    <div className="page">
      <div className="page-header">
        <h1>System &amp; Device Status</h1>
      </div>

      <div className="panel-grid">
        <div className="panel">
          <div className="panel-title">Backend</div>
          <div className="kv"><span>Status</span><strong>{status.backend_status}</strong></div>
          <div className="kv"><span>Database</span><strong>{status.database.status}</strong></div>
          <div className="kv"><span>WebSocket</span><strong>{status.websocket.status} ({status.websocket.connection_count} client(s))</strong></div>
          <div className="kv"><span>Latest signal</span><strong>{status.latest_signal_timestamp ? new Date(status.latest_signal_timestamp).toLocaleTimeString() : "none"}</strong></div>
        </div>

        <div className="panel">
          <div className="panel-title">Active models</div>
          {Object.entries(status.active_models).map(([target, modelId]) => (
            <div className="kv" key={target}>
              <span>{target}</span>
              <strong>{modelId ?? "none active"}</strong>
            </div>
          ))}
        </div>

        <div className="panel">
          <div className="panel-title">Simulation</div>
          <div className="kv"><span>Running</span><strong>{status.simulation.running ? "yes" : "no"}</strong></div>
          <div className="kv"><span>Scenario</span><strong>{status.simulation.scenario ?? "—"}</strong></div>
          <div className="kv"><span>Elapsed</span><strong>{status.simulation.elapsed_seconds}s</strong></div>
        </div>

        <div className="panel">
          <div className="panel-title">Missing sensors</div>
          {status.missing_sensors.length === 0 ? (
            <p className="hint">All known device types have reported recently.</p>
          ) : (
            <ul className="factor-list">
              {status.missing_sensors.map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="panel">
        <div className="panel-title">Devices</div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Device ID</th>
              <th>Type</th>
              <th>Connected</th>
              <th>Mode</th>
              <th>Last event</th>
            </tr>
          </thead>
          <tbody>
            {status.device_adapters.device_states.map((d) => (
              <tr key={d.device_id}>
                <td>{d.device_id}</td>
                <td>{d.device_type}</td>
                <td>{d.connected ? "✔" : "—"}</td>
                <td>{d.mode}</td>
                <td>{d.last_event_timestamp ? new Date(d.last_event_timestamp).toLocaleTimeString() : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {status.device_adapters.device_states.length === 0 && <p className="hint">No devices have reported yet.</p>}
      </div>

      <div className="panel">
        <div className="panel-title">Runtime diagnostics (inference backends)</div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Provider</th>
              <th>Functional</th>
              <th>Avg latency (ms)</th>
              <th>Last latency (ms)</th>
              <th>Note</th>
            </tr>
          </thead>
          <tbody>
            {status.runtime_diagnostics.available_providers.map((p) => (
              <tr key={p.name} className={p.name === status.runtime_diagnostics.selected_provider.name ? "row-selected" : ""}>
                <td>{p.name}{p.name === status.runtime_diagnostics.selected_provider.name ? " (selected)" : ""}</td>
                <td>{p.functional ? "yes" : "no"}</td>
                <td>{p.average_inference_latency_ms?.toFixed(2) ?? "—"}</td>
                <td>{p.last_inference_latency_ms?.toFixed(2) ?? "—"}</td>
                <td>{p.reason ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="hint">No NPU execution is claimed unless a provider above is both selected and verified functional.</p>
      </div>
    </div>
  );
}
