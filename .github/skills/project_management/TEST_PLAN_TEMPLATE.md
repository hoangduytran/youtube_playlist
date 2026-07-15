# Test Plan — YYYY-MM-DD HH:MM:SS — Short Title

## Summary

One-line summary of testing scope.

## Scope

- In-scope features, modules, and components
- Out-of-scope items

## Requirements / Acceptance Criteria

Enumerate the behaviors that must be satisfied for the change to be considered done.

## Test Strategy

- Unit tests (files / modules)
- Integration tests
- End-to-end / Manual tests
- Performance / load tests (if applicable)

## Test Cases

List test cases in a clear structured form (id, description, steps, expected result):

- TC-001: Short description
  - Steps: ...
  - Expected: ...

- TC-002: ...

## Fixtures & Test Data

- Paths to fixtures, sample files, db snapshots, mock servers, etc.

## Automation

- Which tests are automated vs manual
- CI jobs to add/modify

## Pass/Fail Criteria

- Define success thresholds and acceptable failure modes.

## Rollback Criteria

- Conditions under which the change should be rolled back or hotfixed.

---

Notes:
- Link to the implementation plan and RFC in the test plan file.
- Use `$PYENV/bin/python3 -m pytest tests/` for unit tests; include clear instructions for running specific suites.
