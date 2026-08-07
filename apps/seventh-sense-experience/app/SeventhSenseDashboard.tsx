"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  baseDevices,
  deviceName,
  normalizeDashboardEnvelope,
  rankContributors,
  recoveryActionsForMode,
  scenarios,
  eventSnapshots,
  withDeviceStatus,
  type CommandStatus,
  type Contributor,
  type Device,
  type DeviceId,
  type ExperienceState,
  type RecoveryMode,
  type EventSnapshot,
} from "./state-model";

type Tab = "now" | "events" | "insights";
type Sheet = "settings" | "reasoning" | "demo" | null;
type PrivacySettings = { watch: boolean; rb3: boolean; arduino: boolean; phone: boolean; proactive: boolean };
type UserProfile = { displayName: string; recoveryStyle: RecoveryMode; defaultActions: Record<string, boolean>; customizedActions?: boolean };
type SupportMode = "guided_breathing" | "clear";
type SupportTargetResult = { target: string; status: "dispatched" | "unavailable" | "failed" };

const defaultProfile: UserProfile = {
  displayName: "Seventh Sense user",
  recoveryStyle: "Quiet",
  defaultActions: recoveryActionsForMode("Quiet"),
};

function supportEndpoint(): string {
  const configured = (import.meta as ImportMeta & { env?: Record<string, string> }).env?.VITE_SEVENTH_SENSE_API;
  if (configured) return `${configured.replace(/\/$/, "")}/api/v1/dashboard/support`;
  const protocol = window.location.protocol === "https:" ? "https:" : "http:";
  return `${protocol}//${window.location.hostname}:8420/api/v1/dashboard/support`;
}

async function requestSupport(mode: SupportMode, durationSeconds: number): Promise<SupportTargetResult[]> {
  const response = await fetch(supportEndpoint(), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode, duration_seconds: durationSeconds, audio_allowed: false }),
  });
  if (!response.ok) throw new Error(`Support dispatch failed with HTTP ${response.status}`);
  const body = await response.json() as { results?: SupportTargetResult[] };
  return Array.isArray(body.results) ? body.results : [];
}

const iconPaths: Record<string, React.ReactNode> = {
  spark: <><path d="M12 3v4M12 17v4M3 12h4M17 12h4"/><path d="m5.6 5.6 2.8 2.8m7.2 7.2 2.8 2.8m0-12.8-2.8 2.8m-7.2 7.2-2.8 2.8"/></>,
  chevron: <path d="m9 18 6-6-6-6"/>,
  settings: <><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4V21a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 3 14H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3A1.7 1.7 0 0 0 10 3V2.8h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1Z"/></>,
  close: <path d="m6 6 12 12M18 6 6 18"/>,
  check: <path d="m5 12 4 4L19 6"/>,
  pause: <path d="M8 5v14M16 5v14"/>,
  arrow: <path d="M5 12h14m-5-5 5 5-5 5"/>,
};

function Icon({ name, size = 20 }: { name: keyof typeof iconPaths; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">{iconPaths[name]}</svg>;
}

function sourceLabel(ids: DeviceId[]) { return ids.map(deviceName).join(" + "); }

function useLiveAdapter(state: ExperienceState, setState: React.Dispatch<React.SetStateAction<ExperienceState>>) {
  const stateRef = useRef(state);
  const [connection, setConnection] = useState<"connecting" | "live" | "offline">("connecting");
  useEffect(() => { stateRef.current = state; }, [state]);
  useEffect(() => {
    const configured = (import.meta as ImportMeta & { env?: Record<string, string> }).env?.VITE_SEVENTH_SENSE_WS;
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.hostname || "127.0.0.1";
    const url = configured || `${protocol}//${host}:8420/api/v1/live`;
    let socket: WebSocket | null = null;
    let retry: ReturnType<typeof setTimeout> | null = null;
    let attempts = 0;
    let stopped = false;
    const connect = () => {
      if (stopped) return;
      setConnection(attempts === 0 ? "connecting" : "offline");
      try {
        socket = new WebSocket(url);
        socket.onopen = () => { attempts = 0; setConnection("live"); };
        socket.onmessage = event => {
          try {
            const normalized = normalizeDashboardEnvelope(JSON.parse(event.data), stateRef.current);
            if (normalized) setState(normalized);
          } catch { /* Malformed events are ignored and the last verified state remains. */ }
        };
        socket.onclose = () => {
          setConnection("offline");
          attempts += 1;
          retry = setTimeout(connect, Math.min(12000, 1000 * 2 ** Math.min(attempts, 4)));
        };
        socket.onerror = () => socket?.close();
      } catch { setConnection("offline"); }
    };
    connect();
    return () => { stopped = true; if (retry) clearTimeout(retry); socket?.close(); };
  }, [setState]);
  return connection;
}

export default function SeventhSenseDashboard() {
  const [tab, setTab] = useState<Tab>("now");
  const [state, setState] = useState<ExperienceState>(scenarios.high);
  const [sheet, setSheet] = useState<Sheet>(null);
  const [device, setDevice] = useState<Device | null>(null);
  const [activeRecovery, setActiveRecovery] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(60);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [paused, setPaused] = useState(false);
  const [privacy, setPrivacy] = useState({ watch: true, rb3: true, arduino: true, phone: true, proactive: true });
  const [profile, setProfile] = useState<UserProfile>(defaultProfile);
  const [commands, setCommands] = useState<Record<DeviceId, CommandStatus>>({ phone: "Preparing", watch: "Preparing", laptop: "Preparing", rb3: "Preparing", arduino: "Preparing" });
  const connection = useLiveAdapter(state, setState);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("seventh-sense-profile");
      if (saved) {
        const parsed = JSON.parse(saved) as Partial<UserProfile> & { recoveryStyle?: string };
        const recoveryStyle: RecoveryMode = parsed.recoveryStyle === "Quiet" ? "Quiet" : "Social & energizing";
        const restored: UserProfile = { ...defaultProfile, ...parsed, recoveryStyle, defaultActions: parsed.customizedActions && parsed.defaultActions ? parsed.defaultActions : recoveryActionsForMode(recoveryStyle) };
        const timer = window.setTimeout(() => setProfile(restored), 0);
        return () => window.clearTimeout(timer);
      }
    } catch { /* Keep safe defaults when local profile data is unavailable. */ }
  }, []);

  const contributors = useMemo(() => rankContributors(state.contributors).slice(0, 3), [state.contributors]);
  const connectedCount = state.devices.filter(item => item.status === "connected").length;

  const loadScenario = useCallback((key: keyof typeof scenarios) => {
    setState(structuredClone(scenarios[key])); setActiveRecovery(false); setFeedback(null);
  }, []);

  const startRecovery = () => {
    setActiveRecovery(true); setSecondsLeft(state.recommendation.duration); setSheet(null);
    const actionTargets = new Set(state.recommendation.actions.map(action => action.device));
    setCommands(current => Object.fromEntries(Object.keys(current).map(id => [
      id,
      actionTargets.has(id as DeviceId) ? (id === "laptop" ? "Started" : "Preparing") : current[id as DeviceId],
    ])) as Record<DeviceId, CommandStatus>);
    void requestSupport("guided_breathing", state.recommendation.duration).then(results => {
      const byTarget = new Map(results.map(result => [result.target, result.status]));
      setCommands(current => Object.fromEntries(Object.keys(current).map(id => {
        if (!actionTargets.has(id as DeviceId) || id === "laptop") return [id, current[id as DeviceId]];
        return [id, byTarget.get(id) === "dispatched" ? "Sent" : "Failed"];
      })) as Record<DeviceId, CommandStatus>);
    }).catch(() => {
      setCommands(current => Object.fromEntries(Object.keys(current).map(id => [
        id,
        actionTargets.has(id as DeviceId) && id !== "laptop" ? "Failed" : current[id as DeviceId],
      ])) as Record<DeviceId, CommandStatus>);
    });
  };

  useEffect(() => {
    if (!activeRecovery) return;
    const timer = setInterval(() => setSecondsLeft(current => {
      if (current <= 1) { clearInterval(timer); setActiveRecovery(false); void requestSupport("clear", 15); setState(structuredClone(scenarios.recovery)); setCommands(statuses => Object.fromEntries(Object.keys(statuses).map(id => [id, "Completed"])) as Record<DeviceId, CommandStatus>); return 0; }
      return current - 1;
    }), 1000);
    return () => clearInterval(timer);
  }, [activeRecovery]);

  const completeRecovery = () => {
    void requestSupport("clear", 15);
    setActiveRecovery(false); setState(structuredClone(scenarios.recovery));
    setCommands(statuses => Object.fromEntries(Object.keys(statuses).map(id => [id, "Completed"])) as Record<DeviceId, CommandStatus>);
  };

  return (
    <main className={`app-shell state-${state.cognitiveState.toLowerCase().replaceAll(" ", "-")}`}>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="topbar">
        <button className="brand" onClick={() => setTab("now")} aria-label="Seventh Sense home">
          <span className="brand-mark"><span /><span /><span /></span>
          <span><strong>Seventh Sense</strong><small>Your cognitive environment</small></span>
        </button>
        <nav aria-label="Primary navigation">
          <button className={tab === "now" ? "active" : ""} aria-current={tab === "now" ? "page" : undefined} onClick={() => setTab("now")}>Now</button>
          <button className={tab === "events" ? "active" : ""} aria-current={tab === "events" ? "page" : undefined} onClick={() => setTab("events")}>Events</button>
          <button className={tab === "insights" ? "active" : ""} aria-current={tab === "insights" ? "page" : undefined} onClick={() => setTab("insights")}>Insights</button>
        </nav>
        <div className="top-actions">
          <span className={`mode-pill ${connection === "live" ? "live" : state.mode.toLowerCase()}`} title={connection === "live" ? "Local backend connected" : "Using deterministic demo data"}><i />{connection === "live" ? "Live link" : state.mode}</span>
          <button className="icon-button" aria-label="Open settings" onClick={() => setSheet("settings")}><Icon name="settings" /></button>
        </div>
      </header>

      <div className="status-line" role="status" aria-live="polite">
        {paused ? <span><Icon name="pause" size={15}/> Sensing is paused</span> : connection === "live" ? <span><i className="status-dot live" /> Local fusion service connected</span> : <span><i className="status-dot" /> Deterministic demo data · backend {connection}</span>}
        <span>{connectedCount} of 5 devices available</span>
      </div>

      <div id="main-content" className="content" tabIndex={-1}>
        {tab === "now" ? (
          <NowView
            state={paused ? { ...state, cognitiveState: "Sensing paused", summary: "Sensing is paused. No new information is being used." } : state}
            contributors={contributors}
            feedback={feedback}
            onReasoning={() => setSheet("reasoning")}
            onDevice={setDevice}
            onFeedback={setFeedback}
            onStartRecovery={startRecovery}
          />
        ) : tab === "events" ? <EventsView events={state.events?.length ? state.events : eventSnapshots} onRepeat={startRecovery} /> : <InsightsView />}
      </div>

      {activeRecovery && <RecoveryMode state={state} seconds={secondsLeft} commands={commands} onCancel={() => { void requestSupport("clear", 15); setActiveRecovery(false); }} onComplete={completeRecovery} />}
      {sheet === "reasoning" && <ReasoningSheet state={state} onClose={() => setSheet(null)} />}
      {sheet === "settings" && <SettingsSheet paused={paused} setPaused={setPaused} privacy={privacy} setPrivacy={setPrivacy} profile={profile} setProfile={setProfile} onDemo={() => setSheet("demo")} onClose={() => setSheet(null)} />}
      {sheet === "demo" && <DemoSheet state={state} onScenario={loadScenario} onState={setState} onClose={() => setSheet(null)} />}
      {device && <DeviceSheet device={device} onClose={() => setDevice(null)} />}
    </main>
  );
}

function NowView({ state, contributors, feedback, onReasoning, onDevice, onFeedback, onStartRecovery }: {
  state: ExperienceState; contributors: Contributor[]; feedback: string | null;
  onReasoning: () => void; onDevice: (device: Device) => void; onFeedback: (feedback: string) => void; onStartRecovery: () => void;
}) {
  const circumference = 2 * Math.PI * 70;
  const hasRecovery = state.beforeScore !== undefined;
  return <>
    <section className="state-hero" aria-labelledby="current-state-title">
      <div className="hero-copy">
        <p className="eyebrow">Current state</p>
        <h1 id="current-state-title">{state.cognitiveState === "Focused" ? "You’re in a focused rhythm." : state.cognitiveState === "Recovering" ? "Your pattern is settling." : state.cognitiveState === "High cognitive load" ? "A pause may help." : state.cognitiveState === "Sensing paused" ? "Sensing is paused." : "Your cognitive load is rising."}</h1>
        <p className="hero-summary">{state.summary}</p>
        <div className="hero-meta"><span><b>{state.confidence}%</b> confidence</span><span><b>{state.trend === "rising" ? "Rising" : state.trend === "falling" ? "Easing" : "Steady"}</b> trend</span><span>Updated {state.updatedAt.toLowerCase()}</span></div>
      </div>
      <div className="state-visuals">
        <div className="load-orbit" aria-label={`Estimated cognitive load ${state.score} out of 100`}>
          <svg viewBox="0 0 168 168" role="img" aria-hidden="true"><circle className="orbit-track" cx="84" cy="84" r="70"/><circle className="orbit-progress" cx="84" cy="84" r="70" strokeDasharray={circumference} strokeDashoffset={circumference * (1 - state.score / 100)}/></svg>
          <div><strong>{state.score}</strong><span>estimated load</span></div>
        </div>
        <StateAvatar score={state.score} state={state.cognitiveState} />
      </div>
    </section>

    {hasRecovery && <RecoveryComparison state={state} />}

    <section className="section-block" aria-labelledby="why-title">
      <div className="section-heading"><div><p className="eyebrow">Why</p><h2 id="why-title">What is influencing this?</h2></div><button className="text-button" onClick={onReasoning}>See how this was calculated <Icon name="chevron" size={16}/></button></div>
      <div className="contributors-grid">
        {contributors.map(item => <article className="contributor-card compact" key={item.id}>
          <div className="card-kicker"><span>{sourceLabel(item.devices)}</span><span>{item.kind}</span></div><strong className="contributor-value">{item.value}</strong><h3>{item.title}</h3><p>{item.detail}</p><div className="chips"><span className={`influence ${item.influence.toLowerCase()}`}>{item.influence}</span><span>{item.freshness}</span><span>{item.quality}%</span></div>
        </article>)}
      </div>
    </section>

    {!hasRecovery && <section className="recommendation" aria-labelledby="support-title">
      <div className="recommendation-lead">
        <p className="eyebrow">Available whenever you want it</p>
        <span className="duration">{state.recommendation.duration} sec</span>
        <h2 id="support-title">{state.recommendation.name}</h2>
        <p className="purpose">{state.recommendation.purpose}</p>
        <p className="reason">{state.recommendation.reason}</p>
        <div className="recommendation-actions"><button className="primary-button" onClick={onStartRecovery}>Breathe with Nori <Icon name="arrow" size={17}/></button></div>
      </div>
      <div className="orchestration" aria-label="Devices used for this reset">
        <p className="eyebrow">Local orchestration</p>
        {state.recommendation.actions.map(action => <div className="action-row" key={action.device}><span className="device-glyph">{deviceName(action.device).slice(0, 1)}</span><span><strong>{deviceName(action.device)}</strong><small>{action.label}</small></span><span className="ready-dot">Ready</span></div>)}
      </div>
    </section>}

    {hasRecovery && <FeedbackCard feedback={feedback} onFeedback={onFeedback} noImprovement={state.noImprovement} />}

    <section className="section-block ecosystem" aria-labelledby="ecosystem-title">
      <div className="section-heading"><div><p className="eyebrow">Connected ecosystem</p><h2 id="ecosystem-title">Five views. One careful estimate.</h2></div><p className="section-note">Each device sees only part of the situation.</p></div>
      <div className="device-strip">{state.devices.map(item => <button className={`device-card ${item.status} ${item.id === "arduino" ? "arduino-card" : ""}`} key={item.id} onClick={() => onDevice(item)}><div className="device-top"><span className="device-glyph large">{item.name.slice(0, 1)}</span><span className={`connection-dot ${item.status}`} /></div><strong>{item.name}</strong><small>{item.status === "connected" ? `${item.mode} · ${item.freshness}` : item.status}</small><p>{item.role}</p>{item.id === "arduino" && <div className="device-card-signals">{item.signals.slice(0, 3).map(signal => <span key={signal.label}><small>{signal.label}</small><b>{signal.value}</b></span>)}</div>}<span className="contribution">{item.contribution}</span></button>)}</div>
    </section>

    <footer><span>Seventh Sense offers observations, not diagnoses.</span><span>Raw camera and content data are not retained.</span></footer>
  </>;
}

function StateAvatar({ score, state }: { score: number; state: ExperienceState["cognitiveState"] }) {
  const expression = state === "Recovering" ? "relieved" : score >= 72 ? "concerned" : score >= 52 ? "alert" : "calm";
  const label = expression === "concerned" ? "Nori looks gently concerned" : expression === "alert" ? "Nori is attentive" : expression === "relieved" ? "Nori looks relieved" : "Nori looks calm";
  const message = expression === "concerned" ? "A small pause could help." : expression === "alert" ? "Let’s make a little room." : expression === "relieved" ? "Nice — things are easing." : "You’re in a steady rhythm.";
  return <div className={`state-avatar mascot ${expression}`}>
    <span className={`nori-callout ${expression}`} key={expression} aria-live="polite"><b>Nori says</b><strong>{message}</strong></span>
    <span className="mascot-sprite" role="img" aria-label={`${label} based on the current estimated load`} />
    <small>Nori</small>
  </div>;
}

function EventsView({ events, onRepeat }: { events: EventSnapshot[]; onRepeat: () => void }) {
  const [selectedId, setSelectedId] = useState(events[0].id);
  const selected = events.find(event => event.id === selectedId) ?? events[0];
  const outcome = selected.actionOutcome;
  const reduction = outcome ? outcome.beforeLoad - outcome.afterLoad : 0;
  return <div className="triggers-view">
    <section className="triggers-intro events-intro">
      <div><p className="eyebrow">Events</p><p>Each event preserves the estimated load, contributing evidence, and available sensor values at that time. It does not change as the live NOW view updates.</p></div>
      <div className="trigger-count"><strong>{events.length}</strong><span>captured today</span></div>
    </section>
    <div className="trigger-layout">
      <aside className="trigger-list" aria-label="Captured events">
        {events.map(event => <button key={event.id} className={selected.id === event.id ? "active" : ""} onClick={() => setSelectedId(event.id)}>
          <span>{event.occurredAt}</span><strong>{event.title}</strong><small>{event.state}</small><b>{event.load}</b>
        </button>)}
      </aside>
      <section className="trigger-detail" aria-live="polite">
        <header className="trigger-detail-header"><div><p className="eyebrow">{selected.occurredAt}</p><h2>{selected.title}</h2><p>{selected.summary}</p></div><div className="snapshot-load"><strong>{selected.load}</strong><span>load at event</span><small>{selected.confidence}% confidence</small></div></header>

        <div className="trigger-section"><div className="trigger-section-title"><div><p className="eyebrow">Why this event was recorded</p><h3>Evidence present at that moment</h3></div><span>Top {selected.causes.length} factors</span></div><div className="cause-blocks">{selected.causes.map(cause => <article key={cause.id}><span>{sourceLabel(cause.devices)}</span><strong>{cause.value}</strong><h4>{cause.title}</h4><p>{cause.detail}</p><small>{cause.influence} influence · {cause.quality}% quality</small></article>)}</div></div>

        <div className="trigger-section"><div className="trigger-section-title"><div><p className="eyebrow">Captured sensor data</p><h3>The available snapshot</h3></div><span>{selected.sensors.length} signals</span></div><div className="sensor-snapshot">{selected.sensors.map(sensor => <div key={`${sensor.device}-${sensor.label}`}><span className="device-glyph">{deviceName(sensor.device).slice(0,1)}</span><span><strong>{sensor.label}</strong><small>{deviceName(sensor.device)} · {sensor.kind}</small></span><b>{sensor.value}</b><em className={sensor.quality === 0 ? "unavailable" : ""}>{sensor.quality === 0 ? "Unavailable" : `${sensor.quality}% quality`}</em></div>)}</div></div>

        <div className="trigger-section action-outcome"><div className="trigger-section-title"><div><p className="eyebrow">Action & observed change</p><h3>{outcome ? outcome.name : "No action was suggested"}</h3></div>{outcome && <span className="helpful-badge">{outcome.userFeedback}</span>}</div>
          {outcome ? <><div className="outcome-summary"><div><small>Load at event</small><strong>{outcome.beforeLoad}</strong></div><Icon name="arrow"/><div><small>After observation</small><strong>{outcome.afterLoad}</strong></div><div className="reduction"><strong>−{reduction}</strong><span>estimated-load points</span></div></div><p className="causality-note">{outcome.assessment}</p><div className="physiology-grid">{outcome.physiologicalChanges.map(change => <article key={change.label}><span>{deviceName(change.device)}</span><h4>{change.label}</h4><div><small>{change.before}</small><Icon name="arrow" size={15}/><strong>{change.after}</strong></div><b>{change.change}</b></article>)}</div><ul className="contextual-changes">{outcome.contextualChanges.map(change => <li key={change}><Icon name="check" size={15}/>{change}</li>)}</ul><button className="secondary-button repeat-action" onClick={onRepeat}>Use this action again</button></> : <div className="empty-outcome"><p>Confidence was too low to support a proactive recommendation. The event remains available for review without filling in missing watch data.</p></div>}
        </div>
      </section>
    </div>
  </div>;
}

function RecoveryMode({ state, seconds, commands, onCancel, onComplete }: { state: ExperienceState; seconds: number; commands: Record<DeviceId, CommandStatus>; onCancel: () => void; onComplete: () => void }) {
  const elapsed = state.recommendation.duration - seconds;
  const phase = elapsed % 10 < 4 ? "Inhale" : "Exhale";
  return <div className="recovery-overlay" role="dialog" aria-modal="true" aria-labelledby="recovery-title">
    <div className="recovery-top"><span className="brand compact"><span className="brand-mark"><span/><span/><span/></span><strong>Seventh Sense</strong></span><button className="secondary-button" onClick={onCancel}>Cancel reset</button></div>
    <div className="breathing-stage"><p className="eyebrow">Guided quiet reset</p><h2 id="recovery-title">Let this moment be simple.</h2><div className={`breathing-orb ${phase.toLowerCase()}`}><span>{phase}</span></div><p className="breathing-cue">{phase === "Inhale" ? "Breathe in gently" : "Let your breath out slowly"}</p><strong className="timer">0:{seconds.toString().padStart(2, "0")}</strong><button className="text-button ready-control" onClick={onComplete}>I feel ready</button></div>
    <div className="recovery-devices">{state.recommendation.actions.map(action => <div key={action.device}><span className="device-glyph">{deviceName(action.device).slice(0, 1)}</span><span><strong>{deviceName(action.device)}</strong><small>{commands[action.device]}</small></span><Icon name="check" size={16}/></div>)}</div>
  </div>;
}

function RecoveryComparison({ state }: { state: ExperienceState }) {
  const changed = (state.beforeScore ?? state.score) - state.score;
  return <section className={`recovery-comparison ${state.noImprovement ? "unchanged" : ""}`}><div><p className="eyebrow">Recovery progress</p><h2>{state.noImprovement ? "No meaningful change yet." : "Let’s see whether that helped."}</h2><p>{state.summary}</p></div><div className="score-comparison"><span><small>Before</small><strong>{state.beforeScore}</strong><em>High load</em></span><Icon name="arrow"/><span><small>Now</small><strong>{state.score}</strong><em>{state.cognitiveState}</em></span><b>{changed > 5 ? `−${changed} points` : "Within range"}</b></div><ul>{state.recoverySignals?.map(signal => <li key={signal}><Icon name="check" size={16}/>{signal}</li>)}</ul></section>;
}

function FeedbackCard({ feedback, onFeedback, noImprovement }: { feedback: string | null; onFeedback: (value: string) => void; noImprovement?: boolean }) {
  if (feedback) return <section className="feedback-card"><Icon name="spark"/><div><h3>Thanks — your preference is noted.</h3><p>Seventh Sense will use this as one signal when choosing future suggestions. One response does not define your profile.</p></div></section>;
  return <section className="feedback-card"><div><p className="eyebrow">Your feedback</p><h3>{noImprovement ? "What might fit better right now?" : "Was this reset useful?"}</h3></div><div className="feedback-options">{["Helpful", "Somewhat helpful", "Not helpful", "Poor timing", "False alarm"].map(value => <button key={value} onClick={() => onFeedback(value)}>{value}</button>)}</div></section>;
}

function InsightsView() {
  const [range, setRange] = useState("Today");
  return <div className="insights-view"><section className="insights-intro"><p className="eyebrow">Insights</p><h1>Your patterns, without the surveillance story.</h1><p>These summaries combine estimated state changes and your feedback. They show associations, not proof of cause.</p><div className="range-tabs" aria-label="Time range">{["Today", "7 days", "30 days"].map(item => <button key={item} className={range === item ? "active" : ""} onClick={() => setRange(item)}>{item}</button>)}</div></section>
    <div className="insight-grid"><article className="chart-card wide"><div className="card-heading"><div><p className="eyebrow">Load & recovery · {range}</p><h2>Focused work, two recovery moments</h2></div><span className="trend-good">12% lower after resets</span></div><div className="timeline-chart" role="img" aria-label="Estimated cognitive load began at 32, rose to 78 around 2 PM, then decreased to 52 after a guided reset."><svg viewBox="0 0 720 240" preserveAspectRatio="none"><defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="var(--accent)" stopOpacity=".22"/><stop offset="1" stopColor="var(--accent)" stopOpacity="0"/></linearGradient></defs><path className="grid" d="M0 48H720M0 120H720M0 192H720"/><path className="area" d="M0 170 C80 162 110 142 170 150 S250 95 320 110 S385 40 445 58 S500 140 560 132 S640 108 720 122 V240H0Z"/><path className="line" d="M0 170 C80 162 110 142 170 150 S250 95 320 110 S385 40 445 58 S500 140 560 132 S640 108 720 122"/><circle cx="445" cy="58" r="5"/><circle cx="560" cy="132" r="5"/></svg><div className="axis"><span>9 AM</span><span>12 PM</span><span>3 PM</span><span>Now</span></div></div><p className="chart-alt">Estimated load rose during a long focus block and often decreased after a quiet reset. This is an observed association.</p></article>
      <article className="insight-card"><p className="eyebrow">Common pattern</p><h2>Long focus blocks without movement</h2><p>Rising load appears more often after 75–90 minutes of continuous screen time.</p><div className="pattern-bars"><span><i style={{width:"86%"}}/>Screen time</span><span><i style={{width:"68%"}}/>Low movement</span><span><i style={{width:"51%"}}/>Work switching</span></div></article>
      <article className="insight-card"><p className="eyebrow">What has felt useful</p><h2>Quiet resets</h2><strong className="big-stat">4 <small>of 5</small></strong><p>Quiet breathing interventions were marked helpful four times. Movement produced the largest estimated change this week.</p></article>
      <article className="chart-card wide completeness"><div className="card-heading"><div><p className="eyebrow">Data completeness</p><h2>Enough context for a careful estimate</h2></div><span>87% overall</span></div><div className="completeness-grid">{baseDevices.map((item, index) => <div key={item.id}><span>{item.name}</span><div><i style={{width:`${[92,88,100,76,96][index]}%`}}/></div><b>{[92,88,100,76,96][index]}%</b></div>)}</div></article>
    </div></div>;
}

function SheetShell({ title, eyebrow, onClose, children, wide = false }: { title: string; eyebrow: string; onClose: () => void; children: React.ReactNode; wide?: boolean }) {
  return <div className="sheet-backdrop"><button className="sheet-dismiss" onClick={onClose} aria-label="Close panel"/><aside className={`sheet ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-labelledby="sheet-title"><div className="sheet-header"><div><p className="eyebrow">{eyebrow}</p><h2 id="sheet-title">{title}</h2></div><button className="icon-button" onClick={onClose} aria-label="Close panel"><Icon name="close"/></button></div>{children}</aside></div>;
}

function ReasoningSheet({ state, onClose }: { state: ExperienceState; onClose: () => void }) {
  return <SheetShell title="How this estimate was reached" eyebrow="Transparent reasoning" onClose={onClose} wide><p className="sheet-intro">No single signal proves cognitive load. Seventh Sense checks freshness and quality, compares patterns with your baseline, then combines only the available evidence.</p><div className="fusion-flow" aria-label="Input features, quality checks, baseline comparison, multi-device fusion, state estimate, recommendation"><span>Device features</span><Icon name="arrow"/><span>Quality & freshness</span><Icon name="arrow"/><span>Your baseline</span><Icon name="arrow"/><span>Combined estimate</span></div><div className="reasoning-list">{rankContributors(state.contributors).map(item => <article key={item.id}><div><span className={`influence ${item.influence.toLowerCase()}`}>{item.influence}</span><span>{item.kind}</span></div><h3>{item.title}</h3><p>{item.detail}</p><dl><div><dt>Devices</dt><dd>{sourceLabel(item.devices)}</dd></div><div><dt>Current</dt><dd>{item.value}</dd></div><div><dt>Your reference</dt><dd>{item.baseline}</dd></div><div><dt>Freshness</dt><dd>{item.freshness}</dd></div><div><dt>Quality</dt><dd>{item.quality}%</dd></div></dl></article>)}</div><div className="explanation-callout"><Icon name="spark"/><p>An elevated heart-rate trend alone is ambiguous. Because activity remained low while screen time and work switching increased, the combined estimate rose. Missing or lower-quality signals reduce confidence.</p></div></SheetShell>;
}

function DeviceSheet({ device, onClose }: { device: Device; onClose: () => void }) {
  const [enabled, setEnabled] = useState(Object.fromEntries(device.signals.map(item => [item.label, item.enabled])));
  return <SheetShell title={device.name} eyebrow="Device detail" onClose={onClose}><div className="device-detail-status"><span className={`connection-dot ${device.status}`}/><div><strong>{device.status} · {device.mode}</strong><small>Updated {device.freshness}</small></div></div><p className="sheet-intro">{device.role}. {device.privacy}.</p><h3 className="subheading">Available signals</h3><div className="signal-list">{device.signals.map(signal => <div key={signal.label}><div><strong>{signal.label}</strong><small>{signal.kind} · {signal.quality}% quality</small></div><span>{signal.value}</span><button className={`switch ${enabled[signal.label] ? "on" : ""}`} aria-label={`${enabled[signal.label] ? "Disable" : "Enable"} ${signal.label}`} aria-pressed={enabled[signal.label]} onClick={() => setEnabled(current => ({...current,[signal.label]:!current[signal.label]}))}><i/></button></div>)}</div><div className="privacy-note"><strong>Privacy state</strong><p>{device.privacy}. You can pause individual derived signals above without disconnecting the device.</p></div></SheetShell>;
}

function SettingsSheet({ paused, setPaused, privacy, setPrivacy, profile, setProfile, onDemo, onClose }: { paused: boolean; setPaused: (v: boolean) => void; privacy: PrivacySettings; setPrivacy: React.Dispatch<React.SetStateAction<PrivacySettings>>; profile: UserProfile; setProfile: React.Dispatch<React.SetStateAction<UserProfile>>; onDemo: () => void; onClose: () => void }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(profile);
  const permissionRows: Array<{ id: keyof PrivacySettings; label: string; hint: string }> = [{id:"watch",label:"Watch haptics",hint:"Gentle breathing and movement cues"},{id:"arduino",label:"Arduino lighting",hint:"Ambient pixel interventions"},{id:"phone",label:"Phone suggestions",hint:"Never calls without confirmation"},{id:"rb3",label:"RB3 camera features",hint:"On-device processing; no raw video retained"}];
  const actionRows = [{id:"breathing",label:"Guided breathing",hint:"Watch haptics and an optional visual guide"},{id:"movement",label:"Movement break",hint:"A short stand, stretch or walk"},{id:"lighting",label:"Ambient lighting",hint:"Arduino pixels follow your preferred pattern"},{id:"music",label:"Music",hint:"Offer a user-selected playlist"},{id:"social",label:"Social support",hint:"Offer a trusted-contact suggestion; never auto-call"}];
  const saveProfile = () => {
    const saved = { ...draft, customizedActions: true };
    setDraft(saved);
    setProfile(saved);
    try { window.localStorage.setItem("seventh-sense-profile", JSON.stringify(saved)); } catch { /* Preferences remain available for this session. */ }
    setEditing(false);
  };
  const selectRecoveryStyle = (recoveryStyle: UserProfile["recoveryStyle"]) => {
    const defaultActions = recoveryActionsForMode(recoveryStyle);
    const next = { ...draft, recoveryStyle, defaultActions, customizedActions: false };
    setDraft(next);
    setProfile(next);
    try { window.localStorage.setItem("seventh-sense-profile", JSON.stringify(next)); } catch { /* Preferences remain available for this session. */ }
  };
  return <SheetShell title="Your controls" eyebrow="Profile, privacy & preferences" onClose={onClose}>
    <section className="profile-card">
      <div className="profile-heading"><span className="profile-avatar">{draft.displayName.slice(0,1).toUpperCase()}</span><div><p className="eyebrow">User profile</p><h3>{editing ? "Edit your defaults" : draft.displayName}</h3></div><button className="text-button" onClick={() => editing ? saveProfile() : setEditing(true)}>{editing ? "Save profile" : "Edit"}</button></div>
      <label><span>Display name</span><input value={draft.displayName} disabled={!editing} onChange={event => setDraft(current => ({...current,displayName:event.target.value}))}/></label>
      <label><span>Preferred recovery mode · choose anytime</span><select value={draft.recoveryStyle} onChange={event => selectRecoveryStyle(event.target.value as UserProfile["recoveryStyle"])}>{["Quiet","Social & energizing"].map(option => <option key={option}>{option}</option>)}</select></label>
      <div className="profile-actions"><span>Actions included with {draft.recoveryStyle} mode</span>{actionRows.map(action => <button key={action.id} disabled={!editing} className={draft.defaultActions[action.id] ? "selected" : ""} aria-pressed={draft.defaultActions[action.id]} onClick={() => setDraft(current => ({...current,defaultActions:{...current.defaultActions,[action.id]:!current.defaultActions[action.id]}}))}><span><strong>{action.label}</strong><small>{action.hint}</small></span><Icon name={draft.defaultActions[action.id] ? "check" : "close"} size={16}/></button>)}</div>
      <p className="profile-note">You can change these choices at any time. Potentially intrusive actions still require confirmation.</p>
    </section>
    <button className={`pause-control ${paused ? "paused" : ""}`} onClick={() => setPaused(!paused)}><Icon name={paused ? "spark" : "pause"}/><span><strong>{paused ? "Resume sensing" : "Pause sensing"}</strong><small>{paused ? "Continue receiving privacy-safe features" : "Stop new signals and estimates"}</small></span></button>
    <h3 className="subheading">Device permissions</h3><div className="settings-list">{permissionRows.map(item => <div key={item.id}><span><strong>{item.label}</strong><small>{item.hint}</small></span><button className={`switch ${privacy[item.id] ? "on" : ""}`} aria-pressed={privacy[item.id]} aria-label={`Toggle ${item.label}`} onClick={() => setPrivacy(current => ({...current,[item.id]:!current[item.id]}))}><i/></button></div>)}</div>
    <div className="settings-links"><button>Data retention <span>30 days</span></button><button>Trusted contacts <span>Maya · user selected</span></button><button>Download derived data <Icon name="chevron" size={15}/></button><button>Delete local data <Icon name="chevron" size={15}/></button></div><button className="developer-link" onClick={onDemo}>Open demo & developer controls</button>
  </SheetShell>;
}

function DemoSheet({ state, onScenario, onState, onClose }: { state: ExperienceState; onScenario: (key: keyof typeof scenarios) => void; onState: React.Dispatch<React.SetStateAction<ExperienceState>>; onClose: () => void }) {
  const [target, setTarget] = useState<DeviceId>("watch");
  const controls: Array<[string, keyof typeof scenarios]> = [["Reset demo", "balanced"],["Begin rising load", "rising"],["Trigger high load", "high"],["Quiet-user intervention", "high"],["Social-user intervention", "social"],["Simulate recovery", "recovery"],["Simulate no improvement", "unchanged"]];
  const selected = state.devices.find(item => item.id === target)!;
  return <SheetShell title="Deterministic demo" eyebrow="Developer controls" onClose={onClose}><p className="sheet-intro">These controls use production-shaped normalized data. They do not claim that a physical device produced the signal.</p><div className="demo-state"><span>Current scene</span><strong>{state.scenario}</strong><small>{state.cognitiveState} · score {state.score}</small></div><div className="demo-controls">{controls.map(([label,key]) => <button key={label} onClick={() => onScenario(key)}>{label}<Icon name="chevron" size={16}/></button>)}</div><h3 className="subheading">Device condition</h3><select value={target} onChange={event => setTarget(event.target.value as DeviceId)}>{state.devices.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select><div className="choice-grid three"><button className={selected.status === "connected" ? "selected" : ""} onClick={() => onState(current => withDeviceStatus(current,target,"connected"))}>Connected</button><button className={selected.status === "disconnected" ? "selected" : ""} onClick={() => onState(current => withDeviceStatus(current,target,"disconnected"))}>Disconnected</button><button className={selected.status === "paused" ? "selected" : ""} onClick={() => onState(current => withDeviceStatus(current,target,"paused"))}>Paused</button></div><button className="secondary-button full" onClick={() => onState(current => ({...current, updatedAt:"12 min ago", confidence:Math.max(40,current.confidence-18)}))}>Mark state stale</button><p className="developer-footnote">Live data: {state.mode === "Live" ? "verified backend state received" : "safe simulation active"}<br/>Contract: /api/v1/live · dashboard.state · device.state · device.command_ack</p></SheetShell>;
}
