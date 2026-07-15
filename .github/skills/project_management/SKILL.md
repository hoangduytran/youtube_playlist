---
name: project-management
description: Guidelines and templates for project management, release discipline, documentation, and file naming conventions used in this repository.
---

# Project Management Skill

Purpose: Provide a concise, actionable set of rules and templates for maintaining engineering quality, documentation hygiene, and reproducible project processes. Use this skill when creating or updating project-level plans, designs, and process documents.

## Key Principles

- Small, focused files: Prefer many small design/plan files (one per change, one per feature) instead of large monoliths.
- Timestamped files: Use a consistent timestamp format at file start to ensure ordering and traceability: `YYYYMMDD_HHmmSS` (use system `date` where possible).
- Component sub-directories: Group files under `project_files/<component-name>/` where `<component-name>` maps to the primary module or subsystem (e.g., `find-replace`, `gui`, `repl`, `tests`).
- Metadata header: Each plan file must have a short metadata header (first section) with date, author, and a one-line summary.

## File naming conventions

- File name format: `YYYYMMDD_HHmmSS_<short-slug>.md` where:
  - `YYYYMMDD` is the 4-digit year, 2-digit month, 2-digit day.
  - `HHmmSS` is hour (24h), minute, second padded with zeros.
  - `<short-slug>` is a short, dashed lowercase descriptor (e.g., `auto-push-config-provider-plan`, `review-ui-appearance-plan`).
- Example: `20260211_230620_review-ui-appearance-plan.md`
- Location: Place plan files under `project_files/` or `project_files/<component>/`.

## Structure for project plan/design files

- Top-level title with timestamp and short title.
- Summary (1-2 paragraphs) describing the goal and motivation.
- Design decisions (bulleted) listing policy decisions and trade-offs.
- Implementation notes (files to change, function signatures, modules to add/modify).
- Tests to add / extend (explicit test files and scenarios).
- Edge cases & mitigations.
- Verification steps (automated & manual checks).
- Follow-ups and TODOs.

## Process & Workflow

- Branching: Use feature branches named `feature/<short-slug>`.
- Commits: Small commits with clear messages; reference the plan file name in the commit message when related (e.g., `feat(repl): implement config provider (20260211_230620_review-ui-appearance-plan.md)`).
- PRs: Include a short summary, link to plan file in `project_files`, and list the tests added. Add reviewers for the relevant subsystem.
- Tests & CI: All changes must include relevant unit tests. Run `pytest` locally using the configured interpreter: `$PYENV/bin/python3 -m pytest tests/ -q`.
- Documentation: Add or update `project_files/` entries for any design or process changes. Keep docs small and targeted.

## Templates

- Plan file template (copy into `project_files/<component>/`):

```markdown
# YYYY-MM-DD HH:MM:SS — Short Title

## Summary

<One or two-line summary>

---

## Design Decisions ✅

- Decision 1
- Decision 2

---

## Files to change (high-level) 🔧

- `src/...` — change details

---

## Tests to add / extend 🧪

- `tests/unit/test_...` — cases

---

## Edge Cases & Mitigations ⚠️

- ...

---

## Verification Steps ✅

- Automated: `<commands>`
- Manual: `<steps>`

---

## Follow-ups / Future Work 📈

- TODOs
```

## Additional Templates

- **RFC template** — `.github/skills/project_management/RFC_TEMPLATE.md` (proposal & design discussions; use for larger changes requiring review).
- **Test-plan template** — `.github/skills/project_management/TEST_PLAN_TEMPLATE.md` (detailed test cases, fixtures, pass/fail criteria).
- **Release-note template** — `.github/skills/project_management/RELEASE_NOTE_TEMPLATE.md` (use for release PRs and changelogs).

Quick usage examples:

```bash
# create an RFC file from template with timestamped filename
ts=$(date +"%Y%m%d_%H%M%S")
cp .github/skills/project_management/RFC_TEMPLATE.md "project_files/${ts}_short-rfc.md"
# create a test-plan file from template
ts=$(date +"%Y%m%d_%H%M%S")
cp .github/skills/project_management/TEST_PLAN_TEMPLATE.md "project_files/${ts}_short-test-plan.md"
# create a release note draft
ts=$(date +"%Y%m%d_%H%M%S")
cp .github/skills/project_management/RELEASE_NOTE_TEMPLATE.md "project_files/${ts}_release-note.md"
```

## Notes for skill users

- When you add or modify SKILL files, include examples and keep guidance short & actionable.
- For file creation, use the `date` command to produce the filename prefix. Example (macOS / Linux):

```bash
ts=$(date +"%Y%m%d_%H%M%S")
file="project_files/${ts}_short-slug.md"
echo "Creating $file"
# open or create the file in editor
```

- Ensure each newly created plan file references the SKILL.md entries that apply (e.g., `development-guidelines` or `translation-workflow`).

---

If you want, I can add more templates (e.g., an RFC template, test-plan template, or release note template). Which templates should I add next?