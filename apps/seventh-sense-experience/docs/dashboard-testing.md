# Dashboard testing

Run `npm test`, `npm run typecheck`, `npm run lint`, and `npm run build` from this app directory.

Automated model tests cover contributor ranking, disconnected-device confidence, reconnect behavior, valid live-envelope normalization, malformed events, distinct preference profiles, recovery, no-improvement behavior, and five-device completeness.

Manual acceptance checklist:

- Complete the narrated demo in `demo-dashboard-flow.md` with keyboard only.
- Verify focus outlines, sheet close controls, ARIA dialog labels, live status copy, and reduced motion.
- At desktop, tablet, and 390px widths, verify current state and recommendation remain ahead of device detail and that no page-level horizontal scroll occurs.
- Disconnect Watch, pause RB3, and mark state stale.
- Start and cancel recovery; repeat and complete it.
- Confirm the Phone/Maya social recommendation says confirmation is required.
- Leave the backend off and confirm Simulated is persistent; then connect a valid backend and confirm Live appears only after a verified `dashboard.state` envelope.

Limitations: the current unit suite validates the normalized model and deterministic outcomes. Browser automation, long-run memory profiling, and physical-device command verification require the full local device lab.
