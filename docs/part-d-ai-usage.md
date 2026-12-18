# Part D — One Real Example of AI Use

> **Important (Assignment Requirement):** Part D must show **one real AI-assisted interaction** from your own work on this assignment—copied **verbatim** (prompt + relevant answer), with **no keys or tokens** included. Do **not** submit a generic template as if it were a real conversation.

---

## Status of This File

- **Missing actual evidence to complete before submitting:** Replace the `[PASTE VERBATIM ...]` placeholders below with an actual prompt you sent to an AI tool during this assignment and the exact relevant portion of its reply.
- **Suggested example you can use from your real workflow:** For example, if you asked an AI to review `TC-20` or `TC-15` or `TC-04`, or to draft `src/runner.py`, paste that exact prompt and its exact reply, then document how you verified it against **Vigil Spec v1.4** and/or the **live sandbox**.

---

## Submission Template (Fill With Your Actual AI Interaction)

### 1. Prompt I gave the AI (copied verbatim)
> `[PASTE VERBATIM PROMPT HERE — redact any key/token if present]`

### 2. Relevant part of the AI's answer (copied verbatim)
> `[PASTE VERBATIM EXCERPT OF THE AI RESPONSE HERE]`

### 3. How I checked it (Spec section, sandbox request, or both)
- **Specification check:** `[e.g., Checked Vigil Spec v1.4 Section 2.4 ("Approve device change. Lets the next rejoin come from a different X-Device-Id. Applies once.") and Section 2.5.3 d.]`
- **Sandbox check (if applicable):** `[e.g., Ran TC20 against the sandbox; observed 403 DEVICE_MISMATCH on laptop-B after laptop-A rejoined first.]`

### 4. Decision: Accepted / Changed / Rejected, and why
- **Decision:** `[Accepted / Changed / Rejected]`
- **Why:** `[Explain what the AI got right or wrong—for example, if the AI initially assumed TC-20 was OK or a bug, explain why you changed the classification to UNCLEAR because Spec 2.4 does not define whether an original-device rejoin consumes the one-time approval.]`

---

## Reference Example (Starter Draft Only — Do Not Submit Verbatim Unless You Actually Ran This Prompt)

- **Draft Prompt:** *"Review TC-04 against Section 2 of the Vigil v1.4 specification. The exam has scheduled start 10:00 IST, duration 60 minutes, and late_join_policy FIXED_END. The candidate joins at 10:12 IST. Is the expected ends_at of 11:12 IST correct? Explain using only the specification and give the corrected UTC timestamp."*
- **Draft Answer:** *"No. Under FIXED_END, ends_at = S + duration. The scheduled start is 10:00 IST and duration is 60 minutes, so ends_at remains 11:00 IST (`2027-01-20T05:30:00Z`). The later join changes clock_started_at to 10:12 IST (`2027-01-20T04:42:00Z`), not the fixed end time."*
- **Verification:** Confirmed against Spec 2.2.2–2.2.3 and verified in the sandbox via `TC04` (which returned `2027-01-20T05:42:00Z`, exposing a real sandbox defect).
