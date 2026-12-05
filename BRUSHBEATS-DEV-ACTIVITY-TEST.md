# BrushBeats DEV activity test

Run one timestamped activity sequence on `https://dev.brushbeats.ca/` with analytics consent granted. Query only property `567114852` and stream `16472964422` using the read-only provider. Use America/Toronto for action and retrieval times. Keep report rows, counts, song choices, reminder text, and any user or device identifiers private.

The expectations below were traced to BrushBeats `origin/develop` at [8efc9cf](https://github.com/fitzgr/BrushBeats/commit/8efc9cf52af19388feca8945732708ab01b5bd98). The public DEV JavaScript bundle contained the core names below and the YouTube JS API setting. The public HTML did not identify its exact source commit.

| Action | Exact event name | Trigger to verify |
| --- | --- | --- |
| Open DEV with consent and allow analytics to initialize | `page_view` | App sends an initial page view after initialization. [Analytics source](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/lib/analytics.js) |
| Change a valid brushing input or duration | `bpm_calculated` | Successful BPM calculation. Restoring a cached result can skip the calculation. [Source](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/App.jsx#L1899) |
| Select a playable YouTube song | `song_selected` | Explicitly queue a playable selection. A stored-song selection can also emit `stored_song_queued`. [Source](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/App.jsx#L2140) |
| Open routine reminder settings and add or configure a reminder | `routine_reminder_settings_opened`, `routine_reminder_added`, `routine_reminder_enabled_changed`, `routine_reminder_frequency_changed`, `routine_reminder_message_set` | Each name corresponds to its own action. The message event requires an empty-to-nonempty change. Set one reminder to appear after every brush. [Source](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/components/RoutineReminderSettings.jsx#L28) |
| Start a new flossing timer and let it finish | `flossing_started`, `flossing_completed` | A fresh start and natural timer completion are separate. Pause/resume and reset use their own events. [Start](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/App.jsx#L2378) · [Completion](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/App.jsx#L2083) |
| Start a new brushing timer and let it finish | `brushing_started`, `brushing_completed` | Verify both actions independently of the player. [Start](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/App.jsx#L2378) · [Completion](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/App.jsx#L2083) |
| Confirm the reminder actually appears after brushing | `routine_reminders_shown` | Requires an eligible enabled reminder with text and a completion flow that reaches the reminder display. [Completion](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/App.jsx#L2085) · [Eligibility](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/lib/routineReminder.js#L27) |
| Watch a playable embedded video pass 10%, 25%, 50%, and 75% | Primary: `video_progress`. Optional inventory check: `en.video_progress`. | GA4 documents the unprefixed name for eligible YouTube embeds with Enhanced Measurement. BrushBeats has no explicit emitter for either name in the reviewed source. [Player](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/components/Player.jsx#L154) · [Google documentation](https://support.google.com/analytics/answer/9216061) |
| Let the video reach its natural end | Primary: `video_complete`. Optional inventory check: `en.video_complete`. The active timer can also emit `song_playback_finished_during_flossing` or `song_playback_finished_during_brushing`. | GA4 documents unprefixed completion for eligible embeds. BrushBeats explicitly tracks the activity-specific player callback. If the timer interrupts playback, repeat the video separately. [Source](https://github.com/fitzgr/BrushBeats/blob/8efc9cf52af19388feca8945732708ab01b5bd98/frontend/src/App.jsx#L2637) · [Google documentation](https://support.google.com/analytics/answer/9216061) |

Capture a pre-run baseline, then note the start and end times and any interrupted actions. Check Realtime promptly before the rolling 30-minute window expires. Check Today after the run and revisit the corresponding daily report after processing. Report windows aggregate accepted stream traffic, so timing supports correlation and does not identify an individual session.

| Observation | Interpretation |
| --- | --- |
| Exact event name returned with a positive count | Observed in that report window. Record Realtime and Today separately. |
| Observed in Realtime and absent from the first Today result | Possible processing delay. Confirm later appearance in the corresponding report before calling it delayed. |
| Exact event name absent from a complete returned inventory | Missing from that inventory. Activity and instrumentation status remain unknown. |
| Thresholding, truncation, or a provider failure | Coverage is limited or unavailable. Leave the affected result indeterminate. |
| Exact event explicitly returned with a zero count | Zero in that returned row and window only. |
| No explicit source emitter found | Potentially not emitted by BrushBeats. Separately investigate provider-collected events or configuration when authorized. |

## December 5 acceptance

The operator completed all 15 planned actions from 16:12 to 16:17 EST. The 16:18 stream-filtered Realtime response covered the run and returned 13 of the 15 expected event names, including both starts and completions for brushing and flossing, music selection, BPM calculation, and both primary video events. This is aggregate event-name coverage. It cannot certify delivery for each operator action or identify the source session. The optional namespaced video names are outside the 15-event denominator. No provider counts or raw reports are stored here.

## Reminder follow-up

Both setting-change events remain unverified. Capture a new baseline immediately before the run, since a prior snapshot outside the rolling window cannot serve as its before comparison.

1. Use the DEV browser with analytics consent enabled. Open settings for an existing reminder and privately note the current switch and frequency. Use a separate timestamped run so the changes can be compared with its own Realtime baseline.
2. Flip the enabled switch to its opposite value. Confirm the UI shows the new value and note the Toronto time. Expect `routine_reminder_enabled_changed`. If the switch disables the frequency control, enable it again before the next step and note that second transition.
3. Choose a frequency different from the currently displayed choice, such as Every brush to Morning. Confirm the displayed choice changed and note the time. Expect `routine_reminder_frequency_changed`. Opening the editor, adding a reminder with defaults, or reselecting its current value does not establish either transition.
4. Check the approved stream in Realtime before the first transition rolls out of its 30-minute window. If either row remains absent, record whether the transition was visible and whether the request succeeded, then check the completed-day report before proposing any instrumentation change.

## December 5 historical comparison

On December 8 Toronto time or later, read the exact December 5 completed day using a stream-filtered Core report. Use December 5 as both start and end and verify the returned stream on every row. Capture the actual retrieval time and check for thresholding, row loss, or truncation. Compare exact event names with the private 16:18 Realtime and Today snapshots.

- Present in Realtime, absent in the 16:18 Today snapshot, and present in the processed December 5 report confirms later availability in Core reporting at the day level. The comparison cannot attribute that row to a particular action.
- Present in Realtime but still absent in the processed complete-day inventory means observed in Realtime and missing from the Core inventory. Absence in both remains unresolved.
- Present only in the completed-day inventory means observed for the day. It may include activity outside the test window.
- Report limited or unavailable coverage separately. Treat an explicit zero as a returned value for its window only. Compare the two optional namespaced video rows separately from the primary video events.
