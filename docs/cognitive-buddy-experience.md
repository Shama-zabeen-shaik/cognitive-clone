# Cognitive Buddy experience

The Cognitive Buddy is a local, consent-first support layer around the existing
guided breathing exercise. It is not a medical device, therapy application, or
emotion detector.

## Interaction contract

1. Derived device signals can recommend a short reset.
2. The phone offers it with gentle copy and waits for the user.
3. Guided breathing starts only after the user explicitly accepts.
4. In meeting-safe mode, audio and buzzer cues are disabled by default.
5. If the user dismisses or cannot interact, permitted Arduino pixels provide
   ambient-only support without forcing an exercise.

Raw audio, video, chats, meetings, notification content, and coworker identity
are outside this flow. The watch/RB3/Arduino contribute derived, privacy-safe
signals only.

## Demo proof points

- **Meeting-safe:** offer → user accepts → silent phone breathing + blue pixels.
- **Dismissed:** offer → Not now → `BUDDY:AMBIENT_ONLY` + dashboard status.
- **Audio opt-in:** only after the user starts and has enabled audio outside
  meeting-safe mode may a short local cue play.
- **Hardware unavailable:** phone breathing continues; the decision policy emits
  no Arduino command.

`POST /api/v1/cognitive-buddy/decide` exposes the same transparent policy to
the dashboard and mock-mode scripts. It is a recommendation endpoint, not an
automatic intervention endpoint.
