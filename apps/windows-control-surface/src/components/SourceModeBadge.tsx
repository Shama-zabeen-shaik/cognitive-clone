import type { SourceMode } from "../types/api";

export function SourceModeBadge({ mode }: { mode: SourceMode | null | undefined }) {
  if (!mode) return null;
  const cls = mode === "simulated" ? "badge badge-simulated" : mode === "live" ? "badge badge-live" : "badge badge-recorded";
  const label = mode === "simulated" ? "SIMULATED DATA" : mode === "live" ? "LIVE" : "RECORDED";
  return <span className={cls}>{label}</span>;
}
