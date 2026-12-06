## Summary
<!-- Briefly describe what this PR changes and why. -->

## Related Task / Phase
<!-- e.g. Phase 1 — Data Layer (FallbackSource + Parquet cache) -->

## Tests & Verification
<!-- How did you test this? Paste `pytest` / `ruff` output or explain test cases added. -->
- [ ] `ruff check . && ruff format --check .` passes
- [ ] `pytest -q` passes

## Review Checklist (Course Standard)
- [ ] Small, focused PR (ideally < 400 changed lines)
- [ ] Correctness & edge cases handled (empty data, network/API errors, NaNs)
- [ ] No secrets, credentials, `.env`, or bulk/licensed datasets committed
- [ ] Clean, typed, readable code with docstrings (units & assumptions stated)
- [ ] Reversible & does not break `scripts/run.sh`
