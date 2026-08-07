import { useCallback, useEffect, useMemo, useState } from "react";
import { TrendChart } from "../components/TrendChart";
import { signalsService, type SignalHistoryPoint } from "../services/datasets";

const KEY_SIGNALS = [
  "context_switch_rate",
  "continuous_work_minutes",
  "slouch_score_mean",
  "head_forward_score_mean",
  "screen_distance_mean_cm",
  "heart_rate_delta_from_baseline",
  "ambient_temperature_mean_c",
];

const SIGNAL_COLORS = ["#728b7a", "#c5a16a", "#9e4b36", "#5f7066", "#a98755"];

function humanize(value: string) {
  return value.replace(/_/g, " ").replace(/^./, (character) => character.toUpperCase());
}

function signalMeaning(signal: string) {
  if (signal.includes("context_switch")) return "How often your attention moved between tasks";
  if (signal.includes("work_minutes")) return "The natural length of your focused sessions";
  if (signal.includes("slouch") || signal.includes("head_forward")) return "A gentle posture pattern, never a judgment";
  if (signal.includes("screen_distance")) return "Your comfortable working distance";
  if (signal.includes("heart_rate")) return "Change from your own private baseline";
  if (signal.includes("temperature")) return "The atmosphere around your workspace";
  return "One contributor to your evolving personal rhythm";
}

export function SignalExplorer() {
  const [points, setPoints] = useState<SignalHistoryPoint[]>([]);
  const [deviceIds, setDeviceIds] = useState<string[]>([]);
  const [signalTypes, setSignalTypes] = useState<string[]>([]);
  const [deviceFilter, setDeviceFilter] = useState("");
  const [signalFilter, setSignalFilter] = useState("");
  const [minutes, setMinutes] = useState(60);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    signalsService.history(minutes, deviceFilter || undefined, signalFilter || undefined)
      .then((response) => {
        setPoints(Array.isArray(response) ? response : []);
        setError(null);
      })
      .catch(() => setError("Your pattern history is temporarily resting. Your private profile remains safe."));
  }, [minutes, deviceFilter, signalFilter]);

  useEffect(() => {
    signalsService.availableTypes()
      .then((response) => {
        setDeviceIds(Array.isArray(response?.device_ids) ? response.device_ids : []);
        setSignalTypes(Array.isArray(response?.signal_types) ? response.signal_types : []);
      })
      .catch(() => {
        setDeviceIds([]);
        setSignalTypes([]);
      });
  }, []);

  useEffect(() => {
    load();
    const interval = setInterval(load, 5000);
    return () => clearInterval(interval);
  }, [load]);

  const bySignal = useMemo(() => {
    const grouped: Record<string, SignalHistoryPoint[]> = {};
    for (const point of points) {
      if (!point?.signal_type) continue;
      (grouped[point.signal_type] ??= []).push(point);
    }
    return grouped;
  }, [points]);

  const signalsToShow = signalFilter ? [signalFilter] : KEY_SIGNALS.filter((signal) => bySignal[signal]?.length);
  const latestPoint = points.length > 0 ? points[points.length - 1] : undefined;
  const contributingDevices = new Set(points.map((point) => point.device_id).filter(Boolean)).size;

  return (
    <div className="page patterns-page">
      <header className="patterns-header">
        <div>
          <span className="overline">Your patterns</span>
          <h1>Understand your rhythm,<br />without reducing yourself to a score.</h1>
          <p>Private signals become gentle observations over time. Look for direction and context—not perfection.</p>
        </div>
        <div className="pattern-summary">
          <span>Current window</span>
          <strong>{minutes < 60 ? `${minutes} min` : minutes === 60 ? "1 hour" : "4 hours"}</strong>
          <small>{points.length} private observations</small>
        </div>
      </header>

      <section className="pattern-trust-row">
        <div><span>Latest reflection</span><strong>{latestPoint ? new Date(latestPoint.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "Gathering gently"}</strong></div>
        <div><span>Companions contributing</span><strong>{contributingDevices || "—"}</strong></div>
        <div><span>Raw content retained</span><strong>None</strong></div>
      </section>

      <section className="pattern-controls" aria-label="Pattern view controls">
        <div><span className="overline">Shape the view</span><h2>See what matters to you.</h2></div>
        <div className="pattern-selects">
          <label><span>Companion</span><select value={deviceFilter} onChange={(event) => setDeviceFilter(event.target.value)}><option value="">All companions</option>{deviceIds.map((device) => <option key={device} value={device}>{humanize(device)}</option>)}</select></label>
          <label><span>Pattern</span><select value={signalFilter} onChange={(event) => setSignalFilter(event.target.value)}><option value="">Essential patterns</option>{signalTypes.map((signal) => <option key={signal} value={signal}>{humanize(signal)}</option>)}</select></label>
          <label><span>Time</span><select value={minutes} onChange={(event) => setMinutes(Number(event.target.value))}><option value={15}>15 minutes</option><option value={60}>1 hour</option><option value={240}>4 hours</option></select></label>
        </div>
      </section>

      {error && <div className="pattern-resting"><span>Quiet pause</span><p>{error}</p></div>}

      {signalsToShow.length === 0 && !error && (
        <section className="pattern-empty"><span className="overline">A thoughtful beginning</span><h2>Your patterns will emerge here.</h2><p>There is not enough history in this window yet. Seventh Sense will build the view quietly as your companions contribute.</p></section>
      )}

      <section className="pattern-chart-grid">
        {signalsToShow.map((signalType, index) => {
          const series = (bySignal[signalType] ?? []).map((point) => ({
            time: new Date(point.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
            value: point.value,
          }));
          if (series.length === 0) return null;
          return (
            <article className="pattern-chart-card" key={signalType}>
              <header><div><span>{String(index + 1).padStart(2, "0")}</span><h2>{humanize(signalType)}</h2><p>{signalMeaning(signalType)}</p></div><strong>{series.length > 0 ? series[series.length - 1].value.toFixed(1) : "—"}</strong></header>
              <TrendChart data={series} lines={[{ key: "value", color: SIGNAL_COLORS[index % SIGNAL_COLORS.length], label: humanize(signalType) }]} height={210} />
            </article>
          );
        })}
      </section>

      <footer className="pattern-footnote">Patterns are personal wellness observations, not medical conclusions. Everything shown here is interpreted locally on this PC.</footer>
    </div>
  );
}
