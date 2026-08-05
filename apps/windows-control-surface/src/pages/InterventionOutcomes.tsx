import { useEffect, useState } from "react";
import { SourceModeBadge } from "../components/SourceModeBadge";
import { interventionsService } from "../services/interventions";
import type { InterventionRecord } from "../types/api";

export function InterventionOutcomes() {
  const [interventions, setInterventions] = useState<InterventionRecord[]>([]);

  const load = () => interventionsService.list().then(setInterventions);
  useEffect(() => {
    load();
    const interval = setInterval(load, 5000);
    return () => clearInterval(interval);
  }, []);

  const respond = async (id: string, accepted: boolean) => {
    await interventionsService.feedback(id, { accepted, dismissed: !accepted, post_intervention_score: undefined });
    load();
  };

  const giveFeedback = async (id: string, helpful: boolean) => {
    await interventionsService.feedback(id, { helpful_feedback: helpful });
    load();
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1>Intervention Outcomes</h1>
      </div>
      <div className="panel">
        {interventions.length === 0 && <p className="hint">No interventions logged yet.</p>}
        <table className="data-table">
          <thead>
            <tr>
              <th>Time</th>
              <th>Category</th>
              <th>Trigger reason</th>
              <th>Contributors</th>
              <th>Pre score</th>
              <th>Post score</th>
              <th>Recovery (s)</th>
              <th>Status</th>
              <th>Feedback</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {interventions.map((iv) => (
              <tr key={iv.intervention_id}>
                <td>{new Date(iv.timestamp).toLocaleTimeString()}</td>
                <td>{iv.category}</td>
                <td>{iv.trigger_reason}</td>
                <td>{iv.probable_contributors.join(", ") || "—"}</td>
                <td>{iv.pre_intervention_score.toFixed(1)}</td>
                <td>{iv.post_intervention_score?.toFixed(1) ?? "—"}</td>
                <td>{iv.recovery_duration_seconds?.toFixed(0) ?? "—"}</td>
                <td>
                  {iv.accepted === null && iv.dismissed === null ? (
                    <span className="button-row">
                      <button onClick={() => respond(iv.intervention_id, true)}>Accept</button>
                      <button onClick={() => respond(iv.intervention_id, false)}>Dismiss</button>
                    </span>
                  ) : iv.accepted ? (
                    "accepted"
                  ) : (
                    "dismissed"
                  )}
                </td>
                <td>
                  {iv.helpful_feedback === null ? (
                    <span className="button-row">
                      <button onClick={() => giveFeedback(iv.intervention_id, true)}>👍</button>
                      <button onClick={() => giveFeedback(iv.intervention_id, false)}>👎</button>
                    </span>
                  ) : iv.helpful_feedback ? (
                    "helpful"
                  ) : (
                    "not helpful"
                  )}
                </td>
                <td>
                  <SourceModeBadge mode={iv.source_mode} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
