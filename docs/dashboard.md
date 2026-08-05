# Dashboard

React + TypeScript + Vite operator dashboard for the Windows control surface,
at [`apps/windows-control-surface/`](../apps/windows-control-surface/) (source
under `src/`). Talks to the FastAPI backend
(`apps/windows-control-surface/backend/`) over REST + `WS /api/v1/live`.

## Launch

```powershell
cd apps/windows-control-surface
npm install
npm run dev
```

Opens on `http://localhost:5173`; `vite.config.ts` proxies `/api/*` to the
backend on `http://127.0.0.1:8420` (start the backend first — see the root
[`README.md`](../README.md)).

## Pages

| Route | Page | Purpose |
|---|---|---|
| `/` | Live State | Current cognitive load/fatigue/focus/urgency scores, state label, top contributing factors, 15-minute trend, simulation controls |
| `/signals` | Signal Explorer | Synchronized raw signal trends, filterable by device/signal/time range |
| `/training` | ML Training | Dataset/adapter/target/algorithm/split selection, validation summary, training run status + logs, model comparison table, confusion matrix, feature importance |
| `/registry` | Model Registry | All registered models with metrics, schema version, dataset fingerprint; activate any model |
| `/interventions` | Intervention Outcomes | Logged interventions with accept/dismiss + helpful/not-helpful feedback, pre/post scores, recovery duration |
| `/system` | System & Device Status | Backend/DB/WebSocket status, active models per target, device connection states, runtime inference-backend diagnostics |
| `/privacy` | Privacy & Limitations | Static disclaimers mirroring `docs/privacy-and-limitations.md` |

## Real-time updates

`src/hooks/useWebSocket.ts` connects to `WS /api/v1/live` and auto-reconnects.
Messages are `{"topic": "...", "payload": {...}, "sent_at": "..."}` envelopes;
the Live State page listens for `dashboard.state` and `intervention.dispatch`.

## Source-mode badge

Every page that renders live/recorded/simulated data shows a
`SourceModeBadge` (`src/components/SourceModeBadge.tsx`) — simulated data is
always visibly labeled "SIMULATED DATA", never presented as real.

## Build / typecheck

```powershell
npm run typecheck
npm run build
npm run lint
```
