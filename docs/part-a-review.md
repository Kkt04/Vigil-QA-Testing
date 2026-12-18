# Part A — Review of AI-written test cases

**Source of truth:** Vigil exam client specification v1.4 in the assignment PDF. Verdicts below are based on the written spec, not assumptions about typical exam products.

| Case | Verdict | Spec section | What's wrong | Corrected case or expected result |
|---|---|---|---|---|
| TC-01 | OK | 2.3.2, 2.3.3, 2.5.3 b | | |
| TC-02 | DUPLICATE | 2.3.3, 2.5.3 | Repeats TC-01. Timing is keyed only by `X-Client-Version`, not OS, so macOS follows the exact same 4.2.0 rejoin-within-window rule; worth keeping only as a low-priority `device.os: "macos"` smoke check. | |
| TC-03 | WRONG | 2.2.1, 2.5.1 | Join condition is `server time < S + late_join_grace`; the upper boundary is exclusive. Exactly 10:15:00 IST is outside the window. | 403 JOIN_WINDOW_CLOSED at 10:15:00 IST. |
| TC-04 | WRONG | 2.2.2–2.2.3 | `late_join_policy` is FIXED_END. A 10:12 join sets clock_started_at to 10:12, but does not extend the common end time. | 201; clock_started_at `2027-01-20T04:42:00Z`; ends_at `2027-01-20T05:30:00Z` (11:00 IST), not 05:42Z. |
| TC-05 | WRONG | 2.5.1 | The spec explicitly says an identical body with the same Idempotency-Key within 24 hours returns HTTP 200 and the same attempt_id, not 201. | First request 201; identical retry 200 with identical attempt_id; no duplicate attempt. |
| TC-06 | WRONG | 2.3.2–2.3.5 | The 300-second rejoin window starts at the server's DISCONNECTED mark, which occurs after 30 seconds without an accepted heartbeat. It does not start at the last heartbeat. With last heartbeat 10:30:00, mark is 10:30:30; rejoin at 10:35:10 is within the window. | Rejoin 200; ACTIVE; rejoin_count 1; new token. The window ends at 10:35:30; its whole last second is included. |
| TC-07 | WRONG | 2.3.3, 2.3.5 | Version 4.1.3 has a 45-second disconnect threshold and a 120-second rejoin window, not five minutes. From last heartbeat 10:40:00, DISCONNECTED is marked at 10:40:45 and the window ends at 10:42:45. A 10:44 rejoin is too late. | 409 ATTEMPT_CLOSED with details.state AUTO_SUBMITTED (attempt auto-submitted one second after the window ends, unless ends_at occurs first). |
| TC-08 | WRONG | 2.3.4, 2.2.2 | The exam clock continues during disconnect. Lost time is not refunded, and ends_at never changes due to disconnect/rejoin. FIXED_END also fixes the end at 11:00 IST. | Rejoin 200 if within window and before ends_at; ends_at remains `2027-01-20T05:30:00Z`. Time remaining is reduced by outage duration. |
| TC-09 | WRONG | 2.5.3(a), Note 2 | Successful rejoin rotates the token and invalidates the previous token. The replay-safe exception lasts only 10 seconds after successful use. This second use is at 10:25, three minutes after the 10:22 use. | 401 REJOIN_TOKEN_INVALID; use the newly returned token for the next rejoin. |
| TC-10 | WRONG | 2.5.3(a), Note 2 | The same token/device retried four seconds after a successful rejoin is inside the explicit 10-second replay-safe window. It returns the same 200 response; the count does not increment. | 200 with the same response as the first successful request; rejoin_count increments only once. The proposed UI message is not specified and should not be asserted. |
| TC-11 | OK | 2.4, 2.5.3 Note 3 | | |
| TC-12 | OK | 2.3.2, 2.5.3 b | | |
| TC-13 | WRONG | 2.5.3(d) | Device mismatch does not increment rejoin_count. The spec explicitly says state and count do not change, and the rejoin window keeps running. | 403 DEVICE_MISMATCH; state remains DISCONNECTED; rejoin_count and rejoins_remaining unchanged (initially 0 and 3 in the standard setup). |
| TC-14 | WRONG | 2.3.2, 2.3.3 | A 40-second network outage exceeds the 30-second disconnect threshold for 4.2.0. A heartbeat sent after the attempt has become DISCONNECTED returns RESUME_REQUIRED; it cannot reactivate the attempt. | 409 RESUME_REQUIRED; state remains DISCONNECTED; client must call rejoin. |
| TC-15 | OK | 2.5 Note 1, 2.5.3 | | |
| TC-16 | WRONG | 2.3.5 | `ends_at` is 11:00 IST and takes precedence over a still-open rejoin window. The attempt becomes AUTO_SUBMITTED at 11:00. Rejoin at 11:00:20 is at/after ends_at. | 409 ATTEMPT_CLOSED with details.state AUTO_SUBMITTED. |
| TC-17 | WEAK | 2.3.6 | “Slow network”, “a few times”, “gracefully” and “no data is lost” are not measurable. The steps do not specify outage duration, event sequence, expected overlay timing, disabled inputs, retry cadence, or saved-answer checks. | Rewrite with a defined outage timeline and assert overlay within 5 seconds, all answer inputs disabled while shown, automatic rejoin attempts every 10 seconds, Retry now availability, and server-saved answer preservation where observable. |
| TC-18 | OK | 2.4, 2.5.3 c | | |
| TC-19 | UNCLEAR | 2.3.2–2.3.3 | The spec says DISCONNECTED is marked when no accepted heartbeat has been received “for the disconnect threshold”, but does not define event ordering for a heartbeat received at the exact same instant as the threshold. | Ask the team: “At exactly threshold time, does an arriving higher-sequence heartbeat get accepted before the disconnect transition, or does DISCONNECTED take precedence?” Do not assert either outcome until clarified. |
| TC-20 | UNCLEAR | 2.4, 2.5.3 d | Spec 2.4 says “Lets the next rejoin come from a different X-Device-Id. Applies once,” but does not define whether a rejoin from the original device consumes/clears the pending approval or preserves it until a different device rejoins. | Ask the team: “If a proctor approves a device change and the candidate's next rejoin uses the original X-Device-Id, does that consume the one-time approval or does it stay active for a later different-device rejoin?” Do not assert either outcome until clarified. |

## Up to three missing test cases (priority order)

### TC-21 — Duplicate or stale heartbeat sequence is ignored
- **Precondition:** ACTIVE attempt; last accepted heartbeat sequence is 41.
- **Steps:** Send heartbeat with `seq: 41`, then with `seq: 40`, each with valid auth and a simulated time before disconnect.
- **Expected:** Each returns HTTP 200 with `accepted: false`; neither updates the last accepted heartbeat nor counts as an accepted heartbeat for disconnect timing.
- **Spec:** 2.3.2.
- **Priority:** High — prevents replayed/out-of-order heartbeats from keeping an attempt alive.

### TC-22 — Rejoin at the final included second versus after expiry
- **Precondition:** 4.2.0 attempt becomes DISCONNECTED at a controlled simulated timestamp; `ends_at` is later than the rejoin-window boundary.
- **Steps:** In isolated reset scenarios, rejoin once exactly at the 300-second window endpoint and once one second after the window has ended (after the specified one-second auto-submit transition).
- **Expected:** Rejoin exactly at the end is accepted; attempt auto-submits one second after the window ends; subsequent rejoin returns 409 ATTEMPT_CLOSED with state AUTO_SUBMITTED.
- **Spec:** 2.3.3, 2.3.5.
- **Priority:** High — verifies a precise boundary with direct impact on candidate access.

### TC-23 — `ends_at` wins over an otherwise-open rejoin window
- **Precondition:** ACTIVE attempt with known `ends_at`; arrange a disconnect close enough to exam end that the 300-second rejoin window would extend beyond `ends_at`.
- **Steps:** Cause DISCONNECTED; advance simulated server time to `ends_at`; then attempt rejoin at exactly `ends_at` in a controlled scenario.
- **Expected:** At `ends_at`, state becomes AUTO_SUBMITTED. Rejoin at or after `ends_at` returns 409 ATTEMPT_CLOSED with details.state AUTO_SUBMITTED, even though the rejoin window would otherwise remain open.
- **Spec:** 2.3.5.
- **Priority:** High — protects exam end-time enforcement and prevents post-exam access.
