# Dashboard

The Windows control surface is the single Seventh Sense dashboard. RB3, watch,
phone, Arduino, models, and privacy evidence are integrated into this surface;
there is no separate RB3 dashboard.

## Live experience

The `/` route presents the Cognitive Clone as a coordinated device
constellation. It shows:

- the current orchestration phase from observation through recovery;
- cognitive-load proxy and explicitly contextual confidence;
- live/stale/offline status and contribution for every device;
- evidence statements grounded in currently present features;
- a confidence breakdown that reacts to freshness and baseline maturity;
- a user-consented support control synchronized across available surfaces;
- actual local inference latency and the raw-frame retention boundary;
- a Monday-Friday view with visible `live`, `research`, and `pending`
  provenance.

No device is treated as the permanent first trigger. Support is automatically
recommended only after cross-modal confirmation; deliberate user support is
always available.

## Routes

| Route | Purpose |
|---|---|
| `/` | Unified Cognitive Clone live experience |
| `/signals` | Auditable synchronized signal and model-input explorer |
| `/interventions` | Support outcomes and user feedback |
| `/system` | Runtime/device health and model status |
| `/watch` | Watch-specific diagnostics |
| `/rb3` | RB3-specific diagnostics and privacy controls |
| `/privacy` | Claims, retention, and limitations |
| `/training` | Research model training and evaluation |
| `/registry` | Versioned model registry and activation |

## Launch and validation

```powershell
cd apps/windows-control-surface
npm install
npm run dev

# Before committing a dashboard change
npm run lint
npm run build
```

Vite serves `http://127.0.0.1:5173` and proxies `/api` to the local FastAPI
backend at `http://127.0.0.1:8420`. Live WebSocket messages use the envelope
`{"topic":"...","payload":{...},"sent_at":"..."}`.

All simulated or benchmark data remains visibly labeled and cannot silently
masquerade as live personal data.
