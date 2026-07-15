---
name: git-action
description: Guidelines and best practices for GitHub Actions workflows and CI for this repository.
---

# GitHub Actions Skill (git-action)

## Purpose
Provide a clear, consistent approach for writing, organizing, and maintaining GitHub Actions workflows that run tests, linters, builds, and deployments for this project.

## Placement
- Skill file path: `.github/skills/git-action/SKILL.md` (this file)
- Workflow files live under `.github/workflows/`.

## Key Principles 🔧
- Keep CI simple and reliable: reproducible environments, pinned versions, and caching for speed.
- Secrets & credentials: never store secrets in repo; use GitHub Secrets and environment protection rules.
- Fail fast on test or lint errors; report useful logs and artifact links in PR checks.
- Respect project-specific tooling: use the repository's configured Python interpreter (`$PYENV/bin/python3`), tasks, and scripts when possible.

## Recommended Workflows

**Version Control**  
   - Use git for source control.
   - Commit frequently with meaningful messages.
   - Use branches for features and bugfixes.

**Commit After Changes**
   - This repository is primarily a local development workspace. **Do NOT push or open PRs to GitHub by default** — treat GitHub as a remote backup only. Only perform `git push` or open a PR when explicitly requested by the project owner.
   - For each large part of the plan, create a branch locally and prepare commits as usual.
   - Commit after each change so we can roll back if needed.
   - If a push or PR is requested, follow the normal process of creating a branch, opening a PR, and requesting reviews; ask if you're not sure before pushing or creating the PR.

**Git Commit Message Guidelines**
   - **Use comprehensive commit messages** with detailed technical information
   - **Create commit message file first**: Write commit message to `commit.txt` for complex commits. Make sure to overwrite the original content if file exists.
   - **Use file redirection for commit**: Execute `git commit -F commit.txt` to use message from file
   - **Include all technical details**: Major achievements, technical changes, test results, file modifications
   - **Document test results**: Include success rates and specific pattern examples
   - **Reference production status**: Note when components become production-ready
   - **Session impact summary**: Include development session duration and milestones achieved

**Commit Message Structure Template**:
```
feat: [Component] [Integration/Feature] with [Success Metrics]

Major achievements:
- [Achievement 1 with specific metrics]
- [Achievement 2 with technical details]
- [Achievement 3 with implementation specifics]

Technical changes:
- Modified [file1]
  * [Specific change 1]
  * [Specific change 2]
- Fixed [file2]
  * [Fix description with technical details]

Test results ([Success Rate]):
- [Test 1] → [Result 1] ✓
- [Test 2] → [Result 2] ✓

[Additional sections as needed]:
- Translation fixes implemented
- Documentation and testing
- Production status
- Session impact

Session impact:
- [Duration]-minute development session with [outcome]
- [Major milestone achieved]
- [Foundation/preparation for future work]
```

1. CI (push & pull_request)
   - Triggers: `push` to feature branches and `pull_request` for PRs to `main`.
   - Jobs:
     - Setup Python (use a matrix of supported versions if needed; prefer project's configured pyenv version)
     - Install dependencies (cache pip installs using `actions/cache` on `~/.cache/pip` or pip wheel cache)
     - Run `pytest tests/` (use `-q` or `-v` as appropriate)
     - Run linters & formatters: `pylint`, `black --check`, optionally `isort`
     - Frontend: run `npm ci` and `npm run build` for Vite-based apps when relevant (e.g., `src/ui/find_replace_console/frontend`)
     - Upload test artifacts, coverage, and test reports (JUnit/coverage xml) for PR UI

2. Pre-merge checks (required for protected branches)
   - Enforce passing CI checks on `main` and release branches before merge
   - Optionally require codeowners review, or at least one approving review for non-trivial changes

3. Nightly / Scheduled jobs
   - Periodic tasks (e.g., daily reports, database indexing, or large-import previews) run on `schedule` triggers

4. Release / Deploy workflows (manual or on tag)
   - Triggered by `workflow_dispatch` or `push` on tags
   - Build artifacts, run integration smoke tests, and publish release artifacts as required

## Workflow File Templates (example snippets)
- Python CI: use `actions/setup-python@v4` and cache pip. Run tests and linters; upload artifacts on failure.
- Frontend CI: use Node setup, install deps, build with Vite; optionally run Playwright tests for E2E.

## Best Practices
- Use a clear job naming and annotate job steps with helpful `name:` values.
- Cache strategically (pip cache, npm/cache) to speed runs and reduce flakiness.
- Run `pytest -q` and upload `junitxml` and `coverage.xml` artifacts for PR insight.
- Keep secrets in GitHub Secrets and access them via `secrets.NAME` only in protected contexts.
- Use environment variables consistently (e.g., `PYTHONPATH`, `$PYENV`) to mirror local tasks and VS Code tasks.
- Treat flaky tests: quarantine flaky E2E/tests and require fixes before re-enabling them in CI.

## Automation & Observability
- Collect logs and attach them to the workflow run (artifacts) for debugging failing checks.
- Use `actions/upload-artifact` for artifact retention and `actions/cache` for dependency caches.
- Consider adding code coverage uploads (Coveralls, Codecov) and status badges in `README.md`.

## When to add a new workflow
- Add a workflow when the repository needs a repeatable automation (tests, builds, releases). Keep each workflow focused and small.
- Name the workflow file to reflect purpose: `ci.yaml`, `build-frontend.yaml`, `release.yaml`, `nightly-reports.yaml`.

## Commit & PR Guidance (CI-related)
- Commit message conventions: follow `chore|feat|fix(scope): short description` (as used in this repo). For large changes, write a more detailed message in `commit.txt` and run `git commit -F commit.txt`.
- When adding or changing CI workflows, include test runs and a short comment in the PR describing the expected checks and how to validate locally.

## Security & Guardrails
- Do not echo secrets in logs or write them into artifacts.
- Use protected branches and require status checks/PR reviews for `main`.
- Use `environments` and `reviewers` for deployment workflows when necessary.

## References
- See `project_files/copilot-instructions.md` for overarching repo policies (commit format, testing, and running environment).
- See existing VS Code tasks and scripts for canonical commands to run in CI (e.g., `Python: Run Tests`, `Reports: Generate Statistics`).

---

If you'd like, I can add an example `ci.yaml` workflow to `.github/workflows/ci.yaml` following these rules and open a PR for it.

## Developer Workflow & Commit Rules 🔁
- Follow the repository's development workflow: implement on a feature branch, add tests and docs, and open a PR for review before merging to `main`. If the project root is not a git repository, run git commands from the appropriate git subdirectory.
- Commit messages: follow the project's conventional format (e.g., `feat(scope): short description`, `chore(skills): ...`). For complex commits use `commit.txt` and `git commit -F commit.txt`.
- When adding or changing CI workflows or test scripts, include a short validation note in the PR body explaining how to validate locally (recommended commands and env variables).
- For documentation and chat-history updates use the project's chat-history rules: commit docs first, push, then record the next session start marker (`$PROJECT_DIR/st` or `$PROJECT_DIR/st-session`) — see `project_files/copilot-instructions.md` and the `chat-history` skill for details.

## Python Environment & VS Code Tasks 🐍
- Use the project's configured Python interpreter in CI: prefer the configured `pyenv` interpreter (example: `$PYENV/bin/python3`) to mirror local runs and VS Code tasks.
- Mirror VS Code task commands in CI jobs (for example the workspace has tasks for running tests, building the frontend, and starting servers); use `PYTHONPATH` settings consistent with the workspace to ensure imports resolve in CI.
- Example commands used by developers / CI:
  - Run tests: `$PYENV/bin/python3 -m pytest tests/ -q`
  - Start backend (dev): `$PYENV/bin/python3 -m uvicorn simple_fastapi_server:app --reload --host 127.0.0.1 --port 8000`
  - Build frontend: `cd src/ui/find_replace_console/frontend && npm ci && npm run build`

## Testing, Artifacts & Coverage ✅
- Run `pytest` with `junitxml` and `coverage` output in CI, and upload results as artifacts for PR review.
- Fail fast for linters and tests to provide immediate feedback to contributors.
- Collect test artifacts (logs, screenshots, traces for Playwright) on failure and attach them to the workflow run for debugging.
- Add focused integration tests for new endpoints or admin flows (see `tests/integration/` examples).

## CI Job Checklist (for each CI job)
- Setup environment (Python/Node) and restore caches (`actions/cache`) for pip/npm.
- Install dependencies and run linters/formatters (`black --check`, `pylint`).
- Run unit tests and generate `junitxml`/`coverage.xml`.
- Run frontend build and minimal UI smoke tests (Playwright or headless checks) when relevant.
- Upload artifacts and post annotations where possible.

## Example CI snippet (Python job)
```yaml
jobs:
  test-python:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - name: Install dependencies
        run: $PYENV/bin/python3 -m pip install -r requirements.txt
      - name: Run tests
        run: $PYENV/bin/python3 -m pytest tests/ --junitxml=reports/junit.xml
      - name: Upload test report
        uses: actions/upload-artifact@v4
        with:
          name: junit-report
          path: reports/junit.xml
```

## Security & Secrets 🔒
- Do not store secrets in repo files; use GitHub Secrets and `secrets.*` in workflows.
- Use protected branches and require passing status checks to merge.
- For deployment workflows, require `environment` protections and reviewers where appropriate.

## Observability & Maintenance 📊
- Use `actions/upload-artifact` and `actions/cache` for helpful debugging and speed.
- Add a badge in `README.md` for CI status and reference docs that explain how to reproduce CI runs locally.

## References
- See `project_files/copilot-instructions.md` for project-wide policies and environment specifics (Python interpreter, tasks, debug logging, and chat-history conventions).
- See `.github/skills/*` for focused skills and examples (translation-workflow, webapp-testing, chat-history, fastapi-server).

---

If you'd like, I can now add a concrete `.github/workflows/ci.yaml` example to this branch and open a PR with tests demonstrating it works.