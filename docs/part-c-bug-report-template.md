# Part C — Bug reports and release decision

**Do not submit a report unless the mismatch was observed in your own sandbox run.** The prepared harness has not been run with a candidate key, so no real sandbox defect is claimed here.

## Bug report template

- **Title:** [Concise observed mismatch]
- **Environment and preconditions:** [client version, candidate, attempt state, device, setup]
- **Steps to reproduce:**
  1. [Exact request method/path, headers except secrets, body, X-Sim-Time]
  2. [Next exact request]
- **Expected result:** [Exact status/body fields + spec clause]
- **Actual result:** [Observed status/body fields]
- **Severity:** [Critical / High / Medium / Low] — [impact and rationale]
- **Evidence:** [Run JSON filename, case ID, request/response excerpt; secrets redacted]

## If no bug is observed
Use one report in the same structure for the highest-risk passing test. Explain the tested rule and the exact result that would have constituted a failure, as required by the assignment.

## Release decision (50 words maximum)
Pending actual sandbox execution. Make the release decision only after reviewing all executed cases and confirmed defects. Do not infer that the sandbox is production-ready merely because selected tests pass.
