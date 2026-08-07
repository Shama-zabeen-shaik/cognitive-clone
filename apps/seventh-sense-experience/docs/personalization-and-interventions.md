# Personalization and interventions

Recommendations are selected from explicit recovery preferences, prior lightweight feedback, and observed post-intervention estimate changes. The demo includes quiet and social/energizing profiles; it never infers personality from demographic, occupational, or health data.

An intervention has user-facing states: Preparing, Sent, Accepted by device, Started, Completed, Cancelled, Device unavailable, Failed, and Timed out. The interface does not claim success before an acknowledgment. Intrusive actions—calls, audio, focus changes, lighting, and haptics—require enabled permissions, and contact actions always require final confirmation.

Quiet reset defaults to roughly four seconds inhale and six seconds exhale with no mandatory hold. Timing remains state-model configuration. Reduced-motion preferences stop scale animation while retaining text instructions and time.

Feedback is intentionally brief. One response updates a preference signal but never triggers a claim that the model has fully learned the user.

The Settings profile stores display name, one of two directly selectable recovery modes (Quiet or Social & energizing), and user-selected default actions locally in the browser. Changing the mode immediately updates the actions shown below it: Quiet selects guided breathing and ambient lighting; Social & energizing selects movement, lighting, music and social support. The user can then enter edit mode to customize that action set. Potentially intrusive execution still requires confirmation.
