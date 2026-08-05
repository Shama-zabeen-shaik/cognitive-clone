import type { CSSProperties } from "react";

export function ScoreTile({
  label,
  value,
  suffix = "",
  invertColor = false,
  caption,
}: {
  label: string;
  value: number;
  suffix?: string;
  invertColor?: boolean;
  caption?: string;
}) {
  const effective = invertColor ? 100 - value : value;
  const level = effective >= 70 ? "high" : effective >= 40 ? "medium" : "low";
  return (
    <div className={`score-tile score-tile-${level}`}>
      <div className="score-tile-topline">
        <div className="score-tile-label">{label}</div>
        <span className="score-tile-level">{level}</span>
      </div>
      <div className="score-tile-content">
        <div className="score-tile-value">
          {value.toFixed(0)}
          <span className="score-tile-suffix">{suffix}</span>
        </div>
        <div className="mini-orbit" style={{ "--score": `${Math.min(100, Math.max(0, value)) * 3.6}deg` } as CSSProperties}>
          <span />
        </div>
      </div>
      <div className="score-tile-bar">
        <div className="score-tile-bar-fill" style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
      </div>
      <div className="score-tile-caption">{caption ?? "calibrated local signal"}</div>
    </div>
  );
}
