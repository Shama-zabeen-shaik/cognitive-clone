# Seventh Sense Experience

A separate, user-facing Seventh Sense application. It does not replace or modify `apps/windows-control-surface`.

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

Open Settings → **Open demo & developer controls**. Run Balanced baseline, Begin rising load, Trigger high load, Quiet-user intervention, Start now, I feel ready, and then submit feedback. Use Social-user intervention to show explicit preference adaptation and Simulate no improvement for the honest alternate outcome.

See [docs/demo-dashboard-flow.md](docs/demo-dashboard-flow.md) for the narrated flow and [docs/architecture.md](docs/architecture.md) for integration details.
