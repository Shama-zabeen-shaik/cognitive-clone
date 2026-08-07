# Architecture

## Isolation

This app lives entirely in `apps/seventh-sense-experience`. The validated original dashboard remains in `apps/windows-control-surface` and is not imported, replaced, or rewritten.

## Data flow

`SeventhSenseDashboard` owns presentation state. `state-model.ts` is the sole interpretation layer for normalized user state, contributors, devices, recommendations, intervention status, recovery outcome, and deterministic scenarios. Components consume this view model and do not interpret raw events independently.

The lightweight live adapter connects with exponential backoff to `/api/v1/live`, accepts verified `dashboard.state` and `device.state` envelopes, clamps score and confidence to safe ranges, and retains the last verified state when events are malformed. `device.command_ack` remains available for future command-status rendering. High-frequency raw sensor events are intentionally not rendered or retained.

## Production and local preview

The project is a Sites/vinext application. `vite.config.ts` remains the production Cloudflare configuration. `vite.local.config.ts` and `local-preview/` provide an ARM-native React preview because the local Cloudflare workerd package is x64-only on Windows. Both paths render the same dashboard component and CSS.

## Known integration boundary

The browser adapter consumes live fused-state updates. Deterministic command acknowledgments drive the complete demo when the physical lab is unavailable. Real multi-device command dispatch remains owned by the existing backend and must be connected with its authenticated REST/command contracts before this new app can claim physical action success.
