# Windows Control Surface

Local scoring, local reasoning/orchestration, performance metrics, and the
privacy dashboard for Seventh Sense, running on the Snapdragon X Elite
laptop. (Native `.EXE` packaging is a later step — see "Status" below.)

**Status:** Backend (FastAPI ML/inference API) and dashboard (React + Vite)
implemented and runnable locally. Not yet packaged as a native `.EXE`.

```
apps/windows-control-surface/
  backend/          FastAPI ML training + inference + simulation API
    app/            api/, core/, data/, features/, inference/, models/,
                     schemas/, services/, simulation/, storage/
    configs/        versioned YAML config (schema, mapping, training, ...)
    tests/          pytest suite
  src/              React + TypeScript + Vite dashboard
  packaging/        Windows packaging assets (not yet used)
```

See the root [`README.md`](../../README.md) for exact setup/run commands,
[`../../docs/ml-workflow.md`](../../docs/ml-workflow.md) for the ML pipeline,
[`../../docs/dashboard.md`](../../docs/dashboard.md) for the dashboard, and
[`../../docs/architecture.md`](../../docs/architecture.md) /
[`../../docs/edge-first-architecture.md`](../../docs/edge-first-architecture.md)
for the system-level design this app implements.
