export function ScoreTile({
  label,
  value,
  suffix = "",
  invertColor = false,
}: {
  label: string;
  value: number;
  suffix?: string;
  invertColor?: boolean;
}) {
  const effective = invertColor ? 100 - value : value;
  const level = effective >= 70 ? "high" : effective >= 40 ? "medium" : "low";
  return (
    <div className={`score-tile score-tile-${level}`}>
      <div className="score-tile-label">{label}</div>
      <div className="score-tile-value">
        {value.toFixed(0)}
        <span className="score-tile-suffix">{suffix}</span>
      </div>
      <div className="score-tile-bar">
        <div className="score-tile-bar-fill" style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
      </div>
    </div>
  );
}
