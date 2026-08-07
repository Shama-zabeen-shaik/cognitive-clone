# Seventh Sense Experience

A separate, user-facing Seventh Sense application. It does not replace or modify `apps/windows-control-surface`. NOW shows continuous fused state, TRIGGERS preserves event-time evidence and outcomes, and INSIGHTS summarizes longer patterns.

## Run locally

```powershell
npm install
npm run dev:local
```

Open `http://127.0.0.1:4177`. The local command intentionally uses a standard Vite preview on Windows ARM64; `npm run dev` and `npm run build` retain the Sites/vinext production path.

## Live data

The client reconnects to `ws://<browser-host>:8420/api/v1/ws` and normalizes verified `dashboard.state` envelopes. Override it with `VITE_SEVENTH_SENSE_WS`. Until a valid live state arrives, the interface clearly labels deterministic production-shaped data as **Simulated**. Malformed events are ignored without replacing the last verified state.

## Validate

```powershell
npm run typecheck
npm run lint
npm test
npm run build
```

## Demo

Use NOW for continuous data. Open TRIGGERS to inspect the saved load, causes, sensor snapshot, action and physiological changes for an event. Open Settings to edit the local user profile and default actions, or choose **Open demo & developer controls** for deterministic state changes.

See [docs/demo-dashboard-flow.md](docs/demo-dashboard-flow.md) for the narrated flow and [docs/architecture.md](docs/architecture.md) for integration details.
