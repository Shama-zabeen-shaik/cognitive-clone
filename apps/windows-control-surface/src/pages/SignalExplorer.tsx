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

export function SignalExplorer() {
  const [points, setPoints] = useState<SignalHistoryPoint[]>([]);
  const [deviceIds, setDeviceIds] = useState<string[]>([]);
  const [signalTypes, setSignalTypes] = useState<string[]>([]);
  const [deviceFilter, setDeviceFilter] = useState<string>("");
  const [signalFilter, setSignalFilter] = useState<string>("");
  const [minutes, setMinutes] = useState(60);

  const load = useCallback(() => {
    signalsService.history(minutes, deviceFilter || undefined, signalFilter || undefined).then(setPoints);
  }, [minutes, deviceFilter, signalFilter]);

  useEffect(() => {
    signalsService.availableTypes().then((r) => {
      setDeviceIds(r.device_ids);
      setSignalTypes(r.signal_types);
    });
  }, []);

  useEffect(() => {
    load();
    const interval = setInterval(load, 5000);
    return () => clearInterval(interval);
  }, [load]);

  const bySignal = useMemo(() => {
    const grouped: Record<string, SignalHistoryPoint[]> = {};
    for (const p of points) {
      (grouped[p.signal_type] ??= []).push(p);
    }
    return grouped;
  }, [points]);

  const signalsToShow = signalFilter ? [signalFilter] : KEY_SIGNALS.filter((s) => bySignal[s]?.length);

  return (
    <div className="page">
      <div className="page-header">
        <h1>Signal Explorer</h1>
      </div>

      <div className="panel">
        <div className="panel-title">Filters</div>
        <div className="sim-controls">
          <label>
            Device
            <select value={deviceFilter} onChange={(e) => setDeviceFilter(e.target.value)}>
              <option value="">All devices</option>
              {deviceIds.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </label>
          <label>
            Signal
            <select value={signalFilter} onChange={(e) => setSignalFilter(e.target.value)}>
              <option value="">Key signals</option>
              {signalTypes.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <label>
            Time range
            <select value={minutes} onChange={(e) => setMinutes(Number(e.target.value))}>
              <option value={15}>Last 15 min</option>
              <option value={60}>Last 60 min</option>
              <option value={240}>Last 4 hours</option>
            </select>
          </label>
        </div>
      </div>

      {points.length === 0 && (
        <div className="panel">
          <p className="hint">No signal events in this window yet — start a simulation scenario from Live State.</p>
        </div>
      )}

      {signalsToShow.map((signalType) => {
        const series = (bySignal[signalType] ?? []).map((p) => ({
          time: new Date(p.timestamp).toLocaleTimeString(),
          value: p.value,
        }));
        if (series.length === 0) return null;
        return (
          <div className="panel" key={signalType}>
            <div className="panel-title">{signalType}</div>
            <TrendChart data={series} lines={[{ key: "value", color: "#3d405b", label: signalType }]} height={180} />
          </div>
        );
      })}
    </div>
  );
}
