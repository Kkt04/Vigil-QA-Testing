# Aiseptor — QA Engineer Intern Take-Home Assignment

An evidence-first Python test harness and submission pack for the **Vigil Exam Client (Spec v1.4)** take-home assignment.

> **Security & Integrity Notice**
> - This repository does **not** include a personal sandbox key or pre-filled sandbox results.
> - Obtain your own `X-Candidate-Key` at `https://vigil-sandbox.vigil-qa-sandbox.workers.dev/signup` using the exact email address that received the assignment.
> - **Never** commit `.env` or share your candidate key, `session_token`, or `rejoin_token` in documents, screenshots, AI prompts, or video.

---

## Project Structure

```text
aiseptor-qa-submission/
├── .env.example                    # Template for your personal sandbox key
├── requirements.txt                # Python dependencies (requests, python-dotenv)
├── src/
│   ├── client.py                   # Vigil API client (sim-time tracking, headers, redaction)
│   └── runner.py                   # Scenario runner + Markdown/JSON/CSV report generator
├── tests/
│   └── test_harness.py             # Offline unit tests (mocked HTTP, no key required)
├── docs/
│   ├── part-a-review.md            # Part A: Review of TC-01..TC-20 + 3 missing cases (TC-21..TC-23)
│   ├── part-b-results-template.md  # Part B: Sandbox execution table template
│   ├── part-c-bug-report-template.md # Part C: Bug report + 50-word release decision template
│   ├── part-d-ai-usage.md          # Part D: Real AI-assisted testing example + human check
│   ├── part-e-video-plan.md        # Part E: ≤3-minute live demo checklist
│   └── submission-checklist.md     # Final pre-submission checks
└── results/                        # Auto-generated JSON, CSV, and Markdown drafts per run
```

---

## Quick Start

### 1. Prerequisites
- Python **3.10+**
- Internet access to `https://vigil-sandbox.vigil-qa-sandbox.workers.dev`
- Your personal sandbox key

### 2. Install & Configure
```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
```
Open `.env` and replace `PASTE_YOUR_PERSONAL_KEY_HERE` with your personal `VIGIL_CANDIDATE_KEY`.

### 3. Run Scenarios
List all available scenarios:
```bash
python3 -m src.runner --list
```

Run the **6 core scenarios** (`TC03`, `TC04`, `TC05`, `TC06`, `TC08`, `TC13`):
```bash
python3 -m src.runner --suite core
```

Run **all 22 automatable scenarios** (`TC01–TC16`, `TC18–TC23`):
```bash
python3 -m src.runner --suite all
```

Run a **single scenario** (e.g., `TC06`):
```bash
python3 -m src.runner --case TC06
```

Run **offline unit tests** (no sandbox key needed):
```bash
python3 -m unittest discover -s tests -v
```

> **Note:** Each scenario calls `POST /sandbox/reset` before running because `X-Sim-Time` cannot move backwards.

---

## Generated Output & Evidence

Every run writes four timestamped files into `results/` with secrets (`X-Candidate-Key`, `Authorization`, `session_token`, `rejoin_token`) automatically redacted:

| File | Purpose |
|---|---|
| `results/run-<timestamp>.json` | Full redacted request/response log for every step |
| `results/run-<timestamp>.csv` | Summary table of status codes, expected vs. actual, and `PASS`/`FAIL`/`BLOCKED`/`UNCLEAR` |
| `results/part-b-table-<timestamp>.md` | Ready-to-paste **Part B** Markdown table matching the PDF format |
| `results/part-c-draft-<timestamp>.md` | Pre-populated **Part C** bug report drafts for any `FAIL` cases |

---

## Implemented Test Scenarios

| Suite | Cases | What is tested |
|---|---|---|
| **Core (`--suite core`)** | `TC03`, `TC04`, `TC05`, `TC06`, `TC08`, `TC13` | Exclusive join upper boundary (`10:15` → `403`), `FIXED_END` policy, idempotent join retry (`200`), rejoin window measured from `DISCONNECTED` mark, exam clock not paused during disconnect, device mismatch leaves state/count unchanged |
| **Extended (`--suite all`)** | `TC01`, `TC02`, `TC07`, `TC09–TC12`, `TC14–TC16`, `TC18–TC23` | Standard 4.2.0 rejoin, macOS duplicate check, 4.1.3 timing (`45s`/`120s`), rotated token reuse (`401`), 10s replay-safe window (`200`), proctor force-reconnect limit exemption, quick resume before disconnect, 40s outage heartbeat (`409 RESUME_REQUIRED`), expired session token on rejoin, `ends_at` precedence over open window, proctor unlock, exact 30.000s boundary (`UNCLEAR`), delayed device-change approval, stale/duplicate heartbeat `seq`, exact 300s window boundary, exact `ends_at` boundary |
| **Manual / Weak** | `TC17` | Marked `WEAK` in Part A (vague "slow network" / "gracefully"); reports `BLOCKED` if invoked directly |

---

## How the Sandbox Protocol Works

- **Simulated Clock (`X-Sim-Time`):** All timestamps in the PDF are **IST (`UTC+05:30`)** and converted to **UTC ISO 8601 (`...Z`)** in requests (e.g., `10:00:00 IST` → `2027-01-20T04:30:00Z`).
- **Required Headers:** Every request sends `X-Candidate-Key` and `X-Sim-Time`. `/v2/` endpoints send `Authorization: Bearer ...` and `X-Client-Version`. Join/rejoin send `X-Device-Id`; join sends a UUID v4 `Idempotency-Key`.
- **Simulated Client:** After join or rejoin, the sandbox auto-sends heartbeats on schedule until `POST /sandbox/attempts/{id}/network-down` is called.

---

## Submission Deliverables Map

| Assignment Part | File in Repo | What to do before submitting |
|---|---|---|
| **Part A** (Review table + 3 missing cases) | [`docs/part-a-review.md`](docs/part-a-review.md) | Review complete; include directly in your Google Doc / PDF |
| **Part B** (≥ 6 sandbox results) | [`docs/part-b-results-template.md`](docs/part-b-results-template.md) | Run `--suite core` or `--suite all` and paste from `results/part-b-table-*.md` |
| **Part C** (Bug reports + ≤50-word release decision) | [`docs/part-c-bug-report-template.md`](docs/part-c-bug-report-template.md) | Fill from `results/part-c-draft-*.md` (or highest-risk passing test if 0 bugs) |
| **Part D** (Real AI usage example) | [`docs/part-d-ai-usage.md`](docs/part-d-ai-usage.md) | Ensure prompt & answer match your actual AI session verbatim |
| **Part E** (≤ 3-minute screen-share video) | [`docs/part-e-video-plan.md`](docs/part-e-video-plan.md) | Record live demo (keys/tokens hidden), upload unlisted, paste link in form |
| **Final Check** | [`docs/submission-checklist.md`](docs/submission-checklist.md) | Verify no secret leakage, attach resume PDF, submit Google Form |
