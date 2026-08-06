# Watch Recovery Modes

All recovery modes are command-driven: the backend selects the intervention,
the watch renders it. No diagnosis, no medical claims.

## 1. GUIDED_BREATHING (default)

- Inhale 4s → exhale 6s (no breath hold by default)
- Configurable: inhale, hold, exhale, rest, cycles
- Breath hold disabled by default; user must explicitly enable
- Each phase uses a distinguishable haptic pattern
- User can cancel immediately
- Reports: ACCEPTED → STARTED → COMPLETED / CANCELLED

## 2. BOX_BREATHING

- Equal inhale / hold / exhale / rest phases (default 4s each)
- Optional; user can disable breath-hold patterns
- Not the only breathing mode available

## 3. MOVEMENT_RESET

- Subtle double haptic cue
- Prompts user to stand, stretch, or walk briefly
- Motion features used to detect whether a movement reset occurred
- Reports observed outcome without judging the user

## 4. GROUNDING_RESET

- Short, non-alarming haptic sequence (3 gentle pulses)
- Companion phone or watch display may guide a brief sensory check-in
- No mental-health diagnosis language

## 5. QUIET_CHECK_IN

- Single discreet haptic cue
- Options: I'm okay / Start recovery / Snooze / False alarm
- Feedback propagates to backend and dashboard in real time

## 6. RECOVERY_COMPLETE

- One subtle confirmation pattern
- No celebratory or disruptive repeated vibration

## 7. MANUAL_RECOVERY

- User can start breathing or a movement reset directly from the watch
- Creates a canonical intervention event so the ecosystem knows the watch initiated it
- Uses GUIDED_BREATHING pattern by default

## Haptic Simulator

No real haptic API is invoked. The `HapticSimulator`:
- Produces a deterministic pulse timeline
- Logs each pulse with label, type, intensity, and offset
- Labels all output as `[SIMULATED]`
- Does NOT claim the physical watch vibrated
- Pulse timeline is available for dashboard display

## User Controls

- Start breathing (manual)
- Start movement reset (manual)
- Cancel (immediate)
- Snooze (configurable duration, default 5 minutes)
- Mark helpful / not helpful / false alarm
- Change haptic intensity (via command `intensity` field)
- Disable breath holds (via `allowBreathHold: false`)

## Rules

- No alarming language
- No repeated buzzing
- No forced intervention
- No intervention that cannot be cancelled
- Configurable cooldowns between interventions
- One active intervention at a time
