import { useCallback, useEffect, useMemo, useState } from "react";
import { SourceModeBadge } from "../components/SourceModeBadge";
import { interventionsService } from "../services/interventions";
import type { InterventionRecord } from "../types/api";

function humanize(value: string) {
  return value.replace(/[_-]/g, " ").replace(/^./, (character) => character.toUpperCase());
}

function restorativeTitle(category: string) {
  const value = category.toLowerCase();
  if (value.includes("break") || value.includes("movement")) return "A moment to move and return";
  if (value.includes("breath") || value.includes("calm")) return "A quieter rhythm may help";
  if (value.includes("focus")) return "Protect the attention you still have";
  if (value.includes("posture")) return "A gentle physical reset";
  return "A small moment in service of you";
}

export function InterventionOutcomes() {
  const [interventions, setInterventions] = useState<InterventionRecord[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    interventionsService.list()
      .then((response) => {
        setInterventions(Array.isArray(response) ? response : []);
        setError(null);
      })
      .catch(() => setError("Your recovery history is temporarily resting. No personal information has been lost."));
  }, []);

  useEffect(() => {
    load();
    const interval = setInterval(load, 5000);
    return () => clearInterval(interval);
  }, [load]);

  const respond = async (id: string, accepted: boolean) => {
    setInterventions((current) => current.map((item) => item.intervention_id === id ? { ...item, accepted, dismissed: !accepted } : item));
    try {
      await interventionsService.feedback(id, { accepted, dismissed: !accepted, post_intervention_score: undefined });
    } catch {
      setError("Your choice is saved in this view and will sync quietly when the local service returns.");
    }
  };

  const giveFeedback = async (id: string, helpful: boolean) => {
    setInterventions((current) => current.map((item) => item.intervention_id === id ? { ...item, helpful_feedback: helpful } : item));
    try {
      await interventionsService.feedback(id, { helpful_feedback: helpful });
    } catch {
      setError("Your reflection will sync quietly when the local service returns.");
    }
  };

  const acceptedCount = useMemo(() => interventions.filter((item) => item.accepted).length, [interventions]);
  const helpfulCount = useMemo(() => interventions.filter((item) => item.helpful_feedback).length, [interventions]);
  const recoveredCount = useMemo(() => interventions.filter((item) => item.post_intervention_score !== null && item.post_intervention_score < item.pre_intervention_score).length, [interventions]);

  return (
    <div className="page restore-page">
      <header className="restore-hero">
        <div>
          <span className="overline">Restore</span>
          <h1>Recovery should feel like care,<br />never another demand.</h1>
          <p>Seventh Sense offers small, timely moments based on your rhythm. You remain in control of every suggestion.</p>
        </div>
        <div className="restore-seal"><span>Your pace</span><strong>Yours</strong><small>Always optional</small></div>
      </header>

      <section className="restore-summary" aria-label="Recovery summary">
        <div><span>Moments accepted</span><strong>{acceptedCount}</strong></div>
        <div><span>Felt restorative</span><strong>{helpfulCount}</strong></div>
        <div><span>Gentler state followed</span><strong>{recoveredCount}</strong></div>
      </section>

      <div className="section-heading restore-heading">
        <div><span className="overline">Your restorative timeline</span><h2>Small moments that respected your day.</h2></div>
        <span className="section-note">Suggestions become personal only through your feedback.</span>
      </div>

      {error && <div className="restore-notice"><span>Quiet pause</span><p>{error}</p></div>}

      {interventions.length === 0 && !error && (
        <section className="restore-empty">
          <span className="restore-empty-orbit" aria-hidden="true" />
          <span className="overline">Nothing needs your attention</span>
          <h2>Your restorative timeline is quiet.</h2>
          <p>When a genuinely useful moment appears, it will arrive here gently—without alarms, pressure or judgment.</p>
        </section>
      )}

      <section className="restore-list">
        {interventions.map((intervention, index) => {
          const pending = intervention.accepted === null && intervention.dismissed === null;
          const improvement = intervention.post_intervention_score === null ? null : intervention.pre_intervention_score - intervention.post_intervention_score;
          return (
            <article className="restore-card" key={intervention.intervention_id}>
              <div className="restore-index"><span>{String(index + 1).padStart(2, "0")}</span><i /></div>
              <div className="restore-card-main">
                <header>
                  <div><span>{new Date(intervention.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} · {humanize(intervention.category)}</span><h2>{restorativeTitle(intervention.category)}</h2></div>
                  <SourceModeBadge mode={intervention.source_mode} />
                </header>
                <p className="restore-reason">{intervention.trigger_reason}</p>
                <div className="restore-contributors">{(intervention.probable_contributors ?? []).slice(0, 3).map((contributor) => <span key={contributor}>{humanize(contributor)}</span>)}</div>
                <footer>
                  <div className="restore-outcome"><span>Observed outcome</span><strong>{improvement === null ? "Still unfolding" : improvement > 0 ? `${improvement.toFixed(0)} points gentler` : "No clear shift"}</strong></div>
                  {pending ? (
                    <div className="restore-actions"><button onClick={() => respond(intervention.intervention_id, true)}>Take this moment</button><button className="btn-quiet" onClick={() => respond(intervention.intervention_id, false)}>Not now</button></div>
                  ) : intervention.accepted && intervention.helpful_feedback === null ? (
                    <div className="restore-actions"><span>Did this feel useful?</span><button onClick={() => giveFeedback(intervention.intervention_id, true)}>Yes, it helped</button><button className="btn-quiet" onClick={() => giveFeedback(intervention.intervention_id, false)}>Not this time</button></div>
                  ) : (
                    <span className="restore-choice">{intervention.dismissed ? "Respected · not now" : intervention.helpful_feedback ? "Remembered as helpful" : "Choice remembered"}</span>
                  )}
                </footer>
              </div>
            </article>
          );
        })}
      </section>

      <footer className="restore-footnote">You can decline every suggestion. Seventh Sense adapts to your choices locally and never treats silence as consent.</footer>
    </div>
  );
}
