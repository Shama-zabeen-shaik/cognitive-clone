# Watch Ingestion

Body/activity context ingestion from the WRD6100 SKU1 DVT1.1 watch —
activity level, stillness duration, motion variability, HR trend, and skin
temperature trend where accessible. No diagnosis, no medical claims.

**Status:** Mock ingestion implemented. Real WRD6100 access is not
configured until verified tooling is available (see
[`src/real_watch_adapter_stub.py`](src/real_watch_adapter_stub.py)).

## Layout

- `src/watch_types.py` — shared `WatchSample`/`WatchFeatureFrame`/`WatchAdapter` contract
- `src/mock_watch_stream.py` — synthetic sample stream (CSV replay or procedural)
- `src/baseline.py` — rolling personal HR/skin-temp baselines
- `src/feature_extractor.py` — `WatchSample` -> `WatchFeatureFrame`
- `src/exporter.py` — `WatchFeatureFrame` -> wire payloads (`SensorEvent`, feature-frame topic)
- `src/real_watch_adapter_stub.py` — placeholder for the future real adapter
- `mock/run_demo.py` — end-to-end demo runner
- `docs/hardware-notes.md` — target hardware and open items
- `docs/integration-contract.md` — allowed/forbidden outputs, wire formats

## Try it

```
python apps/watch-ingestion/mock/run_demo.py
```

## Tests

```
python -m unittest discover -s apps/watch-ingestion/tests
```

See [`../../docs/device-integration.md`](../../docs/device-integration.md)
and [`../../docs/device-fallback-plan.md`](../../docs/device-fallback-plan.md)
(mock data lives in `mock/`).
