# Aiseptor — QA Engineer Intern Take-home

A small, evidence-first Python harness and submission pack for the fictional Vigil API described in the assignment PDF (spec v1.4).

> **Important:** This repository does not contain a sandbox key and does not claim that any sandbox test has been executed. Obtain your own key using the exact email address that received the assignment. Actual Part B results and Part C bug reports must come from your own requests.

## Requirements

- Python 3.10+
- Internet access to `https://vigil-sandbox.vigil-qa-sandbox.workers.dev`
- Your personal sandbox key

## Setup (macOS / Windows)

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env  # Windows: copy .env.example .env
```

Open `.env` and set `VIGIL_CANDIDATE_KEY` to your personal key. Do not commit `.env`, share it, or include the key in screenshots/video/AI prompts.

## Run

List available scenarios:

```bash
python -m src.runner --list
```

Run the six selected scenarios (each scenario resets the sandbox before execution):

```bash
python3 -m src.runner --suite core
```

Or run all 22 automatable scenarios (TC-01–TC-16, TC-18–TC-23):

```bash
python3 -m src.runner --suite all
```

Run one scenario:

```bash
python3 -m src.runner --case TC03
```

Run offline unit tests for the harness:

```bash
python3 -m unittest discover -s tests -v
```

Results are written to `results/` as JSON, CSV, and ready-to-paste Markdown drafts (`part-b-table-*.md` and `part-c-draft-*.md`). Logs redact authorization and token fields. Do not publish raw, unredacted response data.

**Caution:** `--suite core` resets the sandbox between scenarios. This is expected by the sandbox guide because simulated time cannot move backwards. Do not run against any system other than the assignment sandbox.

## Included test suite

The runner includes reproducible scenarios for:

- TC03 corrected: join at the exclusive upper boundary (10:15 IST) is rejected.
- TC04 corrected: FIXED_END remains 11:00 IST for a 10:12 join.
- TC05 corrected: identical idempotent retry returns 200 with the same attempt ID.
- TC06 corrected: disconnect/rejoin window is measured from the DISCONNECTED mark, not the last heartbeat.
- TC08 corrected: disconnect does not pause the exam clock or move `ends_at`.
- TC13 corrected: device mismatch leaves state and rejoin count unchanged.

The suite is intentionally conservative. A scenario is marked `BLOCKED` if setup/API behaviour prevents a reliable test. A response is not labelled PASS unless the assertion succeeds.

## Submission pack

- `docs/part-a-review.md`: review of all 20 AI-written cases and three proposed missing cases.
- `docs/part-b-results-template.md`: execution table to complete from actual output.
- `docs/part-c-bug-report-template.md`: evidence-based bug report template.
- `docs/part-d-ai-usage.md`: honest AI-use example and verification record.
- `docs/part-e-video-plan.md`: under-three-minute walkthrough plan.
- `docs/submission-checklist.md`: final checks.

## Sandbox protocol implemented

Every request includes `X-Candidate-Key` and `X-Sim-Time`. Authenticated API calls also include `Authorization: Bearer ...` and `X-Client-Version`. Join/rejoin calls include `X-Device-Id`; join includes a UUID v4 `Idempotency-Key`.

The sandbox simulates time. IST values in the PDF are converted to UTC (`IST = UTC+05:30`). The sandbox clock cannot move backwards; reset starts a fresh scenario.
# Vigil-QA-Testing
