import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { systemService } from "../services/system";
import type { SignalHistoryPoint, SystemStatus as SystemStatusType } from "../types/api";

function deviceName(type: string, id: string) {
  const value = `${type} ${id}`.toLowerCase();
  if (value.includes("phone") || value.includes("android") || value.includes("galaxy")) return "Your phone";
  if (value.includes("arduino") || value.includes("uno")) return "Ambient companion";
  if (value.includes("watch")) return "Your watch";
  if (value.includes("laptop") || value.includes("windows") || value.includes("snapdragon")) return "This PC";
  return type.replace(/[_-]/g, " ").replace(/^./, (character) => character.toUpperCase());
}

function deviceTypeLabel(type: string) {
  if (type === "phone") return "Phone companion";
  if (type === "arduino") return "Ambient companion";
  if (type === "watch") return "Wearable companion";
  if (type === "laptop") return "Private home";
  return type.replace(/[_-]/g, " ");
}

function deviceRole(type: string, id: string) {
  const value = `${type} ${id}`.toLowerCase();
  if (value.includes("phone") || value.includes("android") || value.includes("galaxy")) return "Context, consent and gentle recovery support";
  if (value.includes("arduino") || value.includes("uno")) return "Ambient awareness of your physical environment";
  if (value.includes("watch")) return "Private body rhythm and recovery cues";
  return "Private intelligence and personal orchestration";
}

function signalLabel(signalType: string) {
  return signalType.replace(/[._-]/g, " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function signalValue(point: SignalHistoryPoint) {
  if (point.signal_type.includes("temperature")) return `${point.value.toFixed(1)}°`;
  if (point.signal_type.includes("distance")) return `${point.value.toFixed(0)} cm`;
  if (point.signal_type.includes("light") || point.signal_type.includes("lux")) return `${point.value.toFixed(0)} lux`;
  if (point.signal_type.includes("movement") || point.signal_type.includes("activity")) return `${Math.round(point.value * 100)}%`;
  return Number.isInteger(point.value) ? String(point.value) : point.value.toFixed(2);
}

function detailRoute(type: string) {
  if (type === "phone") return "/phone";
  if (type === "watch") return "/watch";
  if (type === "arduino") return "/signals";
  return "/";
}

function loadDeviceNames(): Record<string, string> {
  try {
    const stored = window.localStorage.getItem("seventh-sense-device-names");
    return stored ? JSON.parse(stored) as Record<string, string> : {};
  } catch {
    return {};
  }
}

export function SystemStatus() {
  const [status, setStatus] = useState<SystemStatusType | null>(null);
  const [deviceNames, setDeviceNames] = useState<Record<string, string>>(loadDeviceNames);
  const [signalsByDevice, setSignalsByDevice] = useState<Record<string, SignalHistoryPoint[]>>({});
  const [editingDeviceId, setEditingDeviceId] = useState<string | null>(null);
  const [nameDraft, setNameDraft] = useState("");

  useEffect(() => {
    let active = true;
    const load = async () => {
      const nextStatus = await systemService.status();
      if (!active) return;
      setStatus(nextStatus);
      const signals = await Promise.all(
        nextStatus.device_adapters.device_states.map(async (device) => [
          device.device_id,
          await systemService.recentDeviceSignals(device.device_id),
        ] as const),
      );
      if (active) setSignalsByDevice(Object.fromEntries(signals));
    };
    load();
    const interval = setInterval(load, 4000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  const beginRename = (deviceId: string, currentName: string) => {
    setEditingDeviceId(deviceId);
    setNameDraft(deviceNames[deviceId] ?? currentName);
  };

  const saveName = (event: FormEvent, deviceId: string) => {
    event.preventDefault();
    const name = nameDraft.trim().slice(0, 40);
    const nextNames = { ...deviceNames };
    if (name) nextNames[deviceId] = name;
    else delete nextNames[deviceId];
    setDeviceNames(nextNames);
    window.localStorage.setItem("seventh-sense-device-names", JSON.stringify(nextNames));
    setEditingDeviceId(null);
  };

  const devices = useMemo(() => status?.device_adapters.device_states ?? [], [status]);
  const connectedCount = devices.filter((device) => device.connected).length;
  const isCurrent = status?.websocket.status.toLowerCase() === "connected" || status?.websocket.status.toLowerCase() === "healthy";

  if (!status) {
    return <div className="page premium-loading"><span className="loading-orbit" /><p>Gathering your connected world…</p></div>;
  }

  return (
    <div className="page devices-page">
      <header className="devices-hero">
        <div>
          <span className="overline">Your private constellation</span>
          <h1>Your devices move as one.</h1>
          <p>Seventh Sense brings nearby signals together privately, then turns them into one calm, coherent understanding of your day.</p>
        </div>
        <div className={`harmony-seal ${isCurrent ? "is-live" : ""}`}>
          <span>{isCurrent ? "In harmony" : "Quietly reconnecting"}</span>
          <strong>{connectedCount || devices.length}</strong>
          <small>{(connectedCount || devices.length) === 1 ? "companion" : "companions"}</small>
        </div>
      </header>

      <section className="trust-strip" aria-label="Privacy and connection summary">
        <div><span>Private home</span><strong>This PC</strong></div>
        <div><span>Cloud sharing</span><strong>Off</strong></div>
        <div><span>Last shared moment</span><strong>{status.latest_signal_timestamp ? new Date(status.latest_signal_timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "Waiting gently"}</strong></div>
      </section>

      <section className="connected-section">
        <div className="section-heading">
          <div><span className="overline">Connected with purpose</span><h2>Every companion has one clear role.</h2></div>
          <span className="section-note">Name each device, then inspect only the derived signals it shares.</span>
        </div>

        <div className="connected-device-grid">
          {devices.map((device, index) => {
            const defaultName = deviceName(device.device_type, device.device_id);
            const signals = signalsByDevice[device.device_id] ?? [];
            return (
              <article className={`connected-device-card ${device.connected ? "is-connected" : ""}`} key={device.device_id}>
                <div className="connected-device-topline"><span>{String(index + 1).padStart(2, "0")}</span><i /></div>
                <div>
                  <span className="device-type-label">{deviceTypeLabel(device.device_type)}</span>
                  <h3>{deviceNames[device.device_id] || defaultName}</h3>
                  <p>{deviceRole(device.device_type, device.device_id)}</p>
                </div>
                {editingDeviceId === device.device_id ? (
                  <form className="device-name-form" onSubmit={(event) => saveName(event, device.device_id)}>
                    <input value={nameDraft} onChange={(event) => setNameDraft(event.target.value)} maxLength={40} aria-label="Device name" autoFocus />
                    <button type="submit">Save name</button>
                    <button type="button" className="text-button" onClick={() => setEditingDeviceId(null)}>Cancel</button>
                  </form>
                ) : (
                  <button className="text-button device-name-button" onClick={() => beginRename(device.device_id, defaultName)}>
                    {deviceNames[device.device_id] ? "Edit name" : "Name this device"}
                  </button>
                )}
                <div className="device-signal-summary">
                  <span>Latest private signals</span>
                  {signals.length === 0 ? (
                    <small>{device.connected ? "Connected — waiting for the first signal" : "No recent signal retained"}</small>
                  ) : (
                    <ul>
                      {signals.slice(-3).reverse().map((point) => (
                        <li key={`${point.timestamp}-${point.signal_type}`}><span>{signalLabel(point.signal_type)}</span><strong>{signalValue(point)}</strong></li>
                      ))}
                    </ul>
                  )}
                </div>
                <footer>
                  <span>{device.connected ? "Present now" : "Ready when you are"}</span>
                  <Link to={detailRoute(device.device_type)}>View details</Link>
                </footer>
              </article>
            );
          })}
          {devices.length === 0 && (
            <article className="connected-device-card invitation-card">
              <div className="connected-device-topline"><span>01</span><i /></div>
              <div><h3>Your first companion is ready to join.</h3><p>Seventh Sense will recognize it here without exposing technical connection details.</p></div>
              <footer><span>Discovery is private</span><strong>Standing by</strong></footer>
            </article>
          )}
        </div>
      </section>

      <section className="privacy-promise">
        <span className="overline">The promise beneath the experience</span>
        <h2>Close enough to understand. Private enough to trust.</h2>
        <p>Raw audio, video, messages and identity content stay outside your cognitive profile. Your devices share only the minimum derived signals needed to support you.</p>
      </section>
    </div>
  );
}
