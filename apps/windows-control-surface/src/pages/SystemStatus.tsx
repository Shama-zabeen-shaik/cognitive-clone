import { useEffect, useMemo, useState } from "react";
import { systemService } from "../services/system";
import type { SystemStatus as SystemStatusType } from "../types/api";

function deviceName(type: string, id: string) {
  const value = `${type} ${id}`.toLowerCase();
  if (value.includes("phone") || value.includes("android") || value.includes("galaxy")) return "Your phone";
  if (value.includes("arduino") || value.includes("uno")) return "Ambient companion";
  if (value.includes("laptop") || value.includes("windows") || value.includes("snapdragon")) return "This PC";
  return type.replace(/[_-]/g, " ").replace(/^./, (character) => character.toUpperCase());
}

function deviceRole(type: string, id: string) {
  const value = `${type} ${id}`.toLowerCase();
  if (value.includes("phone") || value.includes("android") || value.includes("galaxy")) return "Context, consent and gentle recovery support";
  if (value.includes("arduino") || value.includes("uno")) return "Ambient awareness of your physical environment";
  return "Private intelligence and personal orchestration";
}

export function SystemStatus() {
  const [status, setStatus] = useState<SystemStatusType | null>(null);

  useEffect(() => {
    const load = () => systemService.status().then(setStatus);
    load();
    const interval = setInterval(load, 4000);
    return () => clearInterval(interval);
  }, []);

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
          <span className="section-note">Communication is encrypted and coordinated quietly in the background.</span>
        </div>

        <div className="connected-device-grid">
          {devices.map((device, index) => (
            <article className={`connected-device-card ${device.connected ? "is-connected" : ""}`} key={device.device_id}>
              <div className="connected-device-topline"><span>{String(index + 1).padStart(2, "0")}</span><i /></div>
              <div><h3>{deviceName(device.device_type, device.device_id)}</h3><p>{deviceRole(device.device_type, device.device_id)}</p></div>
              <footer><span>{device.connected ? "Present now" : "Ready when you are"}</span><strong>{device.last_event_timestamp ? new Date(device.last_event_timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "Private"}</strong></footer>
            </article>
          ))}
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
