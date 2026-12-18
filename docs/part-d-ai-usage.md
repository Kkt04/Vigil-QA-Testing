# Part D — AI-assisted testing example

The following is a real example of using an AI assistant to review a test case for this assignment. Preserve the prompt and answer exactly as displayed in the actual conversation if submitting a transcript; do not claim that an AI response was copied verbatim unless it was.

## Prompt used
“Review TC-04 against Section 2 of the Vigil v1.4 specification. The exam has scheduled start 10:00 IST, duration 60 minutes, and late_join_policy FIXED_END. The candidate joins at 10:12 IST. Is the expected ends_at of 11:12 IST correct? Explain using only the specification and give the corrected UTC timestamp.”

## Relevant answer to verify
“ No. Under FIXED_END, ends_at = S + duration. The scheduled start is 10:00 IST and duration is 60 minutes, so ends_at remains 11:00 IST (`2027-01-20T05:30:00Z`). The later join changes clock_started_at to 10:12 IST (`2027-01-20T04:42:00Z`), not the fixed end time.”

## Human verification
- **Specification check:** Section 2.2.2 defines FIXED_END as `ends_at = S + duration`; Section 2.2.3 gives the exam schedule and duration. The PDF states all API times are UTC.
- **Decision:** Accepted after independently checking the formula and converting IST to UTC.
- **Why this matters:** The candidate's late join does not extend the shared exam end time. The AI answer is supported by the specification, not by assumptions about other exam systems.

For a final submission, capture the exact prompt and exact answer from the AI tool actually used, then retain the verification and decision above only if it accurately describes your check.
