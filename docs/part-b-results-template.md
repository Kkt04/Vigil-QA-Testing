# Part B — Sandbox execution results

**Status:** Not executed in this prepared project. Run the harness with your own personal sandbox key and replace this note with the generated evidence. Never fill actual-status fields from expected behaviour.

| Case | Requests sent (method, path, X-Sim-Time) | Expected from spec | Actual status / key fields | Result |
|---|---|---|---|---|
| TC03 | POST /sandbox/reset; POST /sandbox/session; POST /v2/exams/MOCK-101/attempts at `2027-01-20T04:45:00Z` | 403 JOIN_WINDOW_CLOSED | Pending personal run | BLOCKED / pending |
| TC04 | POST /sandbox/reset; POST /sandbox/session; POST /v2/exams/MOCK-101/attempts at `2027-01-20T04:42:00Z` | 201; clock_started_at 04:42Z; ends_at 05:30Z | Pending personal run | BLOCKED / pending |
| TC05 | POST /sandbox/reset; POST /sandbox/session; same POST /v2/exams/MOCK-101/attempts twice with identical body and same Idempotency-Key at 04:25Z | First 201; retry 200, same attempt_id | Pending personal run | BLOCKED / pending |
| TC06 | POST /sandbox/reset; POST /sandbox/session; join; POST /sandbox/attempts/{id}/network-down at 05:00Z; POST /v2/attempts/{id}/rejoin at 05:05:10Z | 200; ACTIVE; count 1; window starts from DISCONNECTED mark | Pending personal run | BLOCKED / pending |
| TC08 | POST /sandbox/reset; POST /sandbox/session; join; network-down at 04:50Z; rejoin at 04:52Z | 200; ends_at unchanged | Pending personal run | BLOCKED / pending |
| TC13 | POST /sandbox/reset; POST /sandbox/session; join; network-down; rejoin using different X-Device-Id | 403 DEVICE_MISMATCH; state/count unchanged | Pending personal run | BLOCKED / pending |

Attach the generated `results/run-*.json` and CSV as evidence. The JSON includes redacted request/response records. Verify the actual request log in the sandbox against each row before submission.
