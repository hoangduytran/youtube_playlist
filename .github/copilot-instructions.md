§§# AI Coding Agent Instructions for Blender Translation Project

## Project Overview
This is a Vietnamese translation management project for Blender software, handling UI strings and documentation translations using GNU gettext PO (Portable Object) files.

## Runtime Environment
- All tooling must use the existing local virtual environment located at `$PYENV/bin/python3`; do **not** create or activate any additional virtual environments.
- When documenting or running commands, prefer `"$PYENV/bin/python3" script.py` to ensure the correct interpreter and dependencies are used.
- Tasks and VS Code run configurations are already wired to this interpreter, so mirror that setup in any new automation or documentation.
- Do not use 'sleep' in tests as it requires password.

## Skills & Task-specific Guidance
- For task-specific instructions, consult the SKILL file for the relevant category in `.github/skills/<category>/SKILL.md` (replace `<category>` with the skill name that applies to the task, e.g., `chat-history`, `git-actions` etc). Read the `SKILL.md` for that category before you begin work to ensure you follow the project's conventions and required steps.

Existing skill categories (check the corresponding `SKILL.md` for details):
- `chat-history` — `.github/skills/chat-history/SKILL.md`
- `development-guidelines` — `.github/skills/development-guidelines/SKILL.md`
- `fastapi-server` — `.github/skills/fastapi-server/SKILL.md`
- `git-action` — `.github/skills/git-action/SKILL.md`
- `translation-workflow` — `.github/skills/translation-workflow/SKILL.md`
- `webapp-testing` — `.github/skills/webapp-testing/SKILL.md`

For translation and term-definition work, also read the companion instruction file `.github/skills/translation-workflow/agent_modes_and_search_order.md` after the relevant skill file and before searching the web.

IMPORTANT: For **all code-generation tasks**, the AI assistant (Copilot) MUST consult and follow the **development-guidelines** at `.github/skills/development-guidelines/SKILL.md`. This is required when generating new code or refactoring existing code. Key requirements include:

- **wxPython panel refactors**: when reducing GUI module size or reorganizing panel responsibilities, also consult `project_files/20260310_GUI-development-guide.md` and follow its split between panel layout, controllers, services, and helper builders.

- **Documentation & Docstrings**: follow PEP 257; provide Sphinx-compatible docstrings (summary, parameters/args, returns, raises, examples when helpful).
- **Type hints & signatures**: annotate all public functions and dataclasses; ensure docstrings and annotations are consistent.
- **Functional decomposition**: prefer many small, single-responsibility functions (max ~30 logical lines), use guard clauses, and separate parsing, validation, domain logic, and I/O.
- **Boolean & conditional style**: use descriptive boolean variables (e.g., `is_active`, `has_user`) and normalize boolean logic (De Morgan rules) to improve readability.
- **No module-scope executable logic**: imports and constants only at module scope; `main()` may orchestrate but not contain business logic.
- **Tests & commit hygiene**: include unit tests (or test plan) for new behaviors and follow repository CI/lint rules (Black, Pylint, pre-commit hooks).

The AI assistant MUST also follow the **Coding Rules** defined in `.github/skills/development-guidelines/SKILL.md` when modifying or refactoring any code that parses session times, extracts transcripts, groups QA pairs, or builds chat-history thread blocks. These rules require no module-scope logic, pure functions for domain logic, separation of parsing/domain/I/O, explicit errors, dataclasses and type hints, a `main()` entrypoint only, and the targeted function signatures (`parse_session_time`, `extract_transcript`, `parse_qa_pairs`, `build_threads`, `process_file`).

## Project Target and Purpose
The primary target of this project is to translate `blender_manual*.po` files for the Blender.org project into Vietnamese. These translations are specifically designed for:
- **Non-English speakers** in Vietnam
- **Limited English speakers** who need Vietnamese context to understand Blender documentation

<!-- ## Integration Points
- **Blender source**: References to `source/blender/` paths in comments
- **Translation platform**: Weblate (based on file timestamps and metadata)
- **Documentation**: RST format references indicate Sphinx documentation integration -->

<!-- When working with this codebase, prioritize maintaining translation consistency, respecting the abbreviation system, and preserving the quality control workflow states. -->
