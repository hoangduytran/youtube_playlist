---
name: development-guidelines
description: Comprehensive development guidelines extracted from `.github/copilot-instructions.md`.
---

# Development Guidelines 🔧

> Purpose: Provide a compact, faithful, and actionable summary of the repository's coding rules, tooling expectations, and documentation workflows (extracted verbatim where possible from `.github/copilot-instructions.md`).

---

## Quick Summary ✅
- See the detailed sections below for authoritative rules (Debugging & Logging; Imports; PO Handling; Testing & CI; Paths & Portability).
- Highlights: use `debug_log()` (not `print()`); place imports at the top and avoid wildcard imports; use `sphinx_intl.catalog` for PO operations; avoid hard-coded user paths.
- Follow PEP 8, add tests for new behavior, and follow the chat-history workflow using `$PROJECT_DIR/st` (or `$PROJECT_DIR/st-session`) and `$PROJECT_DIR/et` (or `$PROJECT_DIR/et-session`) for documentation.

---

## Scope
- Applies primarily to Python code in this repository (backend, tests, tooling) and to repository-level documentation workflows such as chat-history and commit conventions.

---

## Allowed / Required Practices (Detailed)

### Tooling & Environment
- You MAY use MCP tools (including `mcp_*`) for investigation, searching, reading files, and making edits.
- **Do NOT use MCP tools for git or testing commands;** run those in the terminal (e.g., `git add`, `git commit`, `pytest`).
- Prefer the project's configured Python interpreter when running scripts and tests: `$PYENV/bin/python3`.  Do not create or switch to additional virtualenvs.
- **Centralized configuration:** Keep project constants and test data paths in a single place. Use the YAML file at the repository root, `blender_git_config.yaml`, and the programmatic loader `blender_git_config.py` (exposes `load_config()`, `get_test_po_path()`, `get_output_dir()`) rather than hard-coding paths in code or tests. This makes test fixtures and project constants easy to change without editing source code.
### Design document naming convention

- All ad-hoc planning or design notes that live under `project_files` should use a timestamped filename prefix to make chronological ordering and identification trivial. The format is `YYYYMMDD_HHMMSS_description.md` (for example, `20260227_Job-History-DB-GUI-Plan.md`).
- Obtain the current timestamp from the shell with a command such as:
  ```sh
  date +%Y%m%d_%H%M%S
  ```
  which prints the `date_time` string used in the file name. This same format is also referenced elsewhere in the codebase (e.g. in job history rows).
- Having the timestamp in the file name also simplifies automated archiving and tracking in chat-history sessions.
### Debugging & Logging
- Import and use `debug_log()` for debugging: `from src.blender_git_lg import debug_log`.
- Avoid `print()` in code and tests; use `debug_log()` and check `application.log` for persistent history.
- Configure logging in `data/logging_config.ini` and use it consistently.

### Imports & Module Organization
- Place imports at the top of the file and group them (standard library, third-party, local).
- Prefer absolute imports; avoid inline imports unless required (circular/dynamic import exceptions).
- Avoid wildcard imports (`from module import *`) and duplicate imports scattered through a file.

### Code Style & Readability
- Follow PEP 8 and the project's configured formatter/linter rules (Black, Pylint settings).
- Use type hints for function signatures and class attributes where reasonable.
- Document public methods and classes with descriptive docstrings.
- For complex boolean logic, extract sub-expressions into well-named intermediate variables.

### OOP & Polymorphism
- Prefer polymorphism when behavior varies by tab, row type, or service context instead of hard-coded `if/elif` chains.
- Model shared behavior with a common base class, protocol, or abstract interface, then specialize only the varying parts in subclasses.
- Keep controllers, services, and row records narrowly focused so each class owns one role in the architecture.
- Use composition and delegation for shared state and shared services; use inheritance only when the subtype truly is a specialization of the base contract.
- Route shared UI commands through a stable controller interface so toolbar and menu code does not depend on concrete tab classes.
- When a class must support multiple forms, make the variation explicit through method overriding, capability flags, or context objects rather than type checks.
- Keep polymorphic contracts small and testable; the base interface should expose only the behaviors that every implementation can support.

### Functional Decomposition & Monolithic Tasking Policy 🧩
**Purpose**

Reduce debugging complexity, improve traceability, and enforce clean structure by breaking large procedural logic into small, testable, functional units.

**Required Practices ✅**

**Break Up Long Functions**

Do not write monolithic functions that perform multiple logical steps (e.g. parsing → validation → mutation → I/O → UI update).

Any function exceeding ~30–40 lines or containing multiple conceptual phases must be decomposed.

**Use Functional Task Units**

You MUST refactor complex routines using one or more of the following patterns:

Internal (nested) helper functions

```py
def load_po_file(path: str):
    def validate_path(p):
        ...
    def read_file(p):
        ...
    def build_model(data):
        ...

    validate_path(path)
    data = read_file(path)
    return build_model(data)
```

External pure helper functions

```py
def validate_path(path: str) -> None: ...
def parse_po(content: str) -> Catalog: ...
def build_table_model(cat: Catalog) -> POFileTableModel: ...
```

Task-oriented functional pipelines

Each function should do one thing and return a value

Side effects (UI updates, file writes) must be isolated at the boundary

**Split large modules into sub-files/sub-directories when needed**

If a module grows beyond a single cohesive responsibility or contains many related helper functions, prefer splitting it into multiple files grouped in a sub-directory (package). Each sub-file should contain a cohesive unit of functionality, include tests, and expose a clear public API (via `__init__.py` if necessary). Keep imports explicit and avoid circular dependencies; use local imports to break cycles when justified.

**Functional Style Guidelines**

- Prefer pure functions (input → output) wherever possible
- Avoid hidden mutation of shared/global state inside large routines
- Pass required state explicitly instead of reaching into globals
- Return intermediate values instead of chaining side effects
- Each decompositional function should perform a single, well-defined task (single responsibility principle).
- Design decompositional helpers for reusability and to follow DRY (Don't Repeat Yourself).

**Debugging & Traceability Rules**

Each functional unit should be:

- Independently testable
- Loggable via `debug_log()`
- Named after what it does, not where it is used

Example (GOOD):

```py
def resolve_current_tab(tab_record: TabRecord) -> TabRecord:
    debug_log("Resolving current tab")
    ...
    return tab_record
```

Example (BAD):

```py
def on_open_file():
    # does 10 unrelated things
    ...
```

**Enforcement ❌ (Forbidden Patterns)**

The following are prohibited:

- Single functions that:
  - Load data
  - Mutate UI
  - Update globals
  - Register signals
  - Perform file I/O
  all in one body
- Deeply nested conditional logic without functional extraction
- “God methods” inside UI classes (__init__, on_open_*, refresh_all)
- Debugging large functions via scattered debug_log() calls instead of structural decomposition
- UI-Specific Rule (Qt / PySide)

UI slots (on_*, signal handlers) must delegate immediately to functional helpers

UI methods should orchestrate, not implement logic

```py
def on_open_file(self):
    path = ask_open_path()
    tab = create_tab_record(path)
    attach_tab_to_ui(self, tab)
```

**Review Checklist 🧠**

Before committing, verify:

- No function mixes more than one responsibility
- Long logic is decomposed into named helpers
- Core logic is testable without UI
- Debugging a failure points to a single function, not a chain

**Rationale**

Smaller functions → smaller mental load → faster debugging → safer refactors

### Error Handling & Object Access
- Avoid broad try/except patterns that hide errors; prefer letting errors surface unless there's a justified, specific handler.
- Prefer direct attribute access (`object.attr`) over `hasattr()`/`getattr()` when initialization guarantees presence.

### Testing & CI
- Add unit and integration tests for core logic and any new behavior; place integration tests under `tests/integration/`.
- Avoid heavy reliance on mock objects for core behavior—use existing fixtures and objects where appropriate.
- Run tests in the terminal to make progress visible; CI should run the same test suites and linters.
- Use the project's logger for test logs (not `print()`).

### PO File Handling
- Use `sphinx_intl.catalog` for PO operations; **do not** use `polib.POEntry`.
- Follow the repository's PO workflow for merging, QA, and final integration.
- AI agents or tools making translation suggestions MUST consult the project glossary at `.github/skills/translation-workflow/translation_guideline/glossary.md` and prefer canonical `vi.po` entries. Enforce glossary terminology consistency (for example, prefer `bám dính` for "snap").

### Frontend & DOM Policy
- Keep HTML, JS, and CSS separated; avoid constructing UI via concatenated strings.
- **Do not use raw `innerHTML` for static templates.** Use `<template>` clones or DOM factories; when `innerHTML` is used, sanitize inputs and document the sanitizer.

### Paths & Portability
- Do not hard-code `$HOME` or user-specific absolute paths; prefer environment variables or relative paths (and `os.path.expandvars()`).

---

## Forbidden Practices ❌
The following are prohibited; see the detailed sections above for context:
- Using `print()` for debug output (use `debug_log()` instead).
- Hard-coding user- or machine-specific paths (use env vars or `os.path.expandvars()`).
- Using `polib.POEntry` for PO handling (use `sphinx_intl.catalog`).
- Wildcard imports (`from module import *`) or undocumented inline imports.
- Excessive try/catch blocks that hide real errors.
- Using raw `innerHTML` without sanitization and justification.
- Using MCP tools for git or test commands (investigation-only use only).
- Importing or modifying files in `project_files/old_codes/`.

## Enforcement & Automation
- Use pre-commit hooks and CI jobs to run `black`, `pylint`, and tests.
- Consider linter checks for repository-specific rules (e.g., reject `print(` occurrences, flag raw `innerHTML`).
- When exceptions are required, document them in the commit message and request a review.

## Exceptions & Review Process
- Document any exception justification in the commit/PR and request a code review.
- For changes affecting translation flow or database schemas, include a test and a short design note under `project_files/`.


### Coding Rules (MANDATORY)

You MUST follow these rules when refactoring or implementing session/chat transcript parsing and transformation logic. These rules are mandatory for any change touching session extraction, transcript parsing, QA grouping, thread-building, or chat-history output.

1. No executable logic at module scope (except imports and constants).
2. Use pure functions where possible (input → output, no side effects).
3. Separate concerns explicitly: parsing, domain logic, I/O.
4. Provide a clear entry point: `main()` for CLI or script entry only.
5. Use type hints for all public functions and dataclasses for domain objects.
6. No function longer than 40 lines (split into small helpers if needed).
7. Errors must be explicit (raise exceptions or return Result types, do not silently swallow errors).
8. Add docstrings explaining intent (what the function accomplishes), not implementation details.

Break the solution into functions with exactly these responsibilities:

- `parse_session_time(text: str) -> tuple[int, int]` — parse the session start and duration
- `extract_transcript(text: str) -> str` — extract the transcript region from the session text
- `parse_qa_pairs(transcript: str) -> list[QAPair]` — parse User/Assistant QA pairs into a dataclass list
- `build_threads(pairs, start_seconds, duration) -> str` — build formatted thread blocks for chat-history
- `rewrite_file(original_text: str, new_block: str) -> str` — produce the updated file contents without performing I/O

All domain logic must be independently testable without file I/O.

MANDATORY IMPLEMENTATION CONSTRAINTS:

- No logic at module scope
- Pure functions for parsing and transformation
- Separate I/O from logic (I/O confined to small process_file function)
- Use dataclasses for domain objects
- Add type hints and docstrings
- Provide a single `main()` entrypoint only

Target function signatures to implement and test:

- `parse_session_time(text: str) -> tuple[int, int]`
- `extract_transcript(text: str) -> str`
- `parse_qa_pairs(transcript: str) -> list[QAPair]`
- `build_threads(pairs, start_seconds, duration) -> str`
- `process_file(path: Path) -> None`

If any of the mandatory rules above are violated, the change must be regenerated and corrected.


## DOM Template / `innerHTML` Policy
- **No raw `innerHTML` for static templates:** Do not construct or insert static HTML using string concatenation and `element.innerHTML = ...`. Instead, keep static templates in dedicated HTML template files or in `<template>` elements and instantiate them by cloning (`template.content.cloneNode(true)`) or by importing template factories. This improves readability, avoids accidental XSS, and keeps markup separate from logic.

---

# Programming Techniques (Merged)

> Merged from skills/programming-techniques/SKILL.md. This is the single source of truth for these rules.

## Skill: Descriptive Boolean Variables for Conditional Logic

## Overview
This skill instructs the AI agent to improve code readability, maintainability, and reasoning clarity by extracting meaningful or complex conditional expressions into well-named boolean variables before using them in control flow statements.

The goal is to make conditions read like natural language and express intent clearly.

---

## Core Principle
**Conditions should read like sentences.**

If a conditional expression requires mental parsing, combines multiple checks, or represents a meaningful concept, it should be assigned to a descriptive boolean variable.

---

## When to Apply This Skill
The agent SHOULD apply this skill when a condition:
- Contains multiple logical checks (`&&`, `||`, negations)
- Is reused in multiple places
- Represents a meaningful state or business rule
- Is difficult to understand at a glance
- Appears inside `if`, `else if`, `while`, or ternary expressions

---

## Transformation Rule
Replace inline conditional expressions with descriptive boolean variables.

### Before
```js
if (text && text === "Hello") {
  doSomething();
}
```

### After
```js
const isHello = text && text === "Hello";

if (isHello) {
  doSomething();
}
```

## Naming Conventions
Boolean variable names MUST:

- Clearly describe a state or condition
- Use affirmative wording
- Follow boolean prefixes when appropriate

**Recommended Prefixes**
- `is` — state or equality
- `has` — possession or existence
- `can` — capability or permission
- `should` — recommendation or intent
- `was` — past state

**Good Examples**
```js
isHello
hasValidToken
isUserAuthenticated
canSubmitForm
shouldRetryRequest
```

**Avoid**
```js
flag
condition
checkValue
notInvalid
temp
```

## Complex Condition Example
**Before**
```js
if (
  user &&
  user.isActive &&
  user.role === "admin" &&
  !user.isSuspended
) {
  grantAccess();
}
```

**After**
```js
const isActiveAdmin =
  user &&
  user.isActive &&
  user.role === "admin" &&
  !user.isSuspended;

if (isActiveAdmin) {
  grantAccess();
}
```

## Multiple Boolean Variables for Clarity
When conditions represent distinct concepts, the agent SHOULD split them into multiple boolean variables.

```js
const hasUser = Boolean(user);
const isAdmin = user?.role === "admin";
const isActive = user?.isActive === true;

if (hasUser && isAdmin && isActive) {
  grantAccess();
}
```

## Benefits
Applying this skill results in:

- Improved readability and self-documenting code
- Reduced cognitive load
- Easier debugging and logging
- Safer refactoring
- Clearer intent and domain meaning

## Maintenance Advantage
When requirements change, logic can be updated in one place.

```js
// Original
const isHello = text && text === "Hello";

// Updated requirement
const isHello = text && text.trim() === "Hello";
```

No control flow statements need modification.

## Agent Behavior Guidelines
When generating or refactoring code, the AI agent SHOULD:

- Identify non-trivial or meaningful conditional expressions
- Extract them into descriptive boolean variables
- Name variables semantically, not mechanically
- Use the boolean variables in control flow
- Prefer clarity over brevity

**Heuristic**
If a condition cannot be understood instantly, it needs a name.

**Anti-Patterns to Avoid**
- Deeply nested inline conditions
- Repeating the same condition in multiple places
- Boolean variables with vague or generic names
- Double negatives in variable names

---

## Normalize boolean logic into a canonical form 🔁
Normalize boolean logic to a predictable, minimal form before extracting or naming it. This reduces reasoning errors and makes expressions easier to compare and simplify.

- **Single negation applied to grouped expressions** — prefer a single, clear negation around grouped terms rather than scattering `!` across subexpressions
- **No duplicated negations** — avoid `!!x` (use `Boolean(x)` or `x` directly when appropriate)
- **Minimal operator count** — simplify expressions to the fewest logical operators that preserve intent

**Example**

BAD:
```js
if (!(!isReady) || (a && !(!b))) {
  // complex and redundant
}
```

GOOD:
```js
if (isReady || (a && b)) {
  // simplified and canonical
}
```

---

## Rewrite rules (De Morgan) ⚖️
Apply these canonical rewrite rules when normalizing negations:

```text
not A and not B  →  not (A or B)
not A or not B   →  not (A and B)
```

**Examples**

BAD:
```js
if (!a && !b) {
  // redundant negations
}
```

GOOD:
```js
if (!(a || b)) {
  // De Morgan's transform
}
```

BAD:
```js
if (!a || !b) {
  // redundant negations
}
```

GOOD:
```js
if (!(a && b)) {
  // De Morgan's transform
}
```

---

**Python example**

❌ Non-normalized
```py
if not A and not B:
    return True
return False
```

✅ Normalized + functional
```py
return not (A or B)
```

---

## Production-quality Python rules 🐍
You are generating production-quality Python code. This is **NOT** a script; it is structured, testable software.

---

## 📜 Engineering Constitution for AI-Generated Code (One-Page, Enforceable)

### 1. Purpose
AI must generate production-quality, testable software, not scripts. Code must be readable, modular, reusable, and architecturally sound.

### 2. Architectural Principles
- **Separate core/domain logic from boundary logic.**
  - Core logic must be pure, deterministic, and testable (no I/O, frameworks, environment, or time).
  - Boundary/orchestration code may depend on core logic, never the reverse.
- **Inject external dependencies** (time, randomness, configuration, I/O) via parameters.
- **`main()`** may only orchestrate calls; it must contain no business logic.

### 3. Modularity & Decomposition
- **One file = one concept.** If a file can be described with "and", split it.
- Split files that:
  - Exceed ~300 logical lines, OR
  - Mix responsibilities (I/O, parsing, validation, domain logic)
- **One function = one responsibility.**
- Split functions that mix parsing, validation, computation, or I/O.
- Prefer many small, composable functions over large ones.
- **Max ~30 logical lines per function** (excluding orchestration helpers).

### 4. Reuse & Libraries
- Extract logic that is repeated, domain-significant, or independent of orchestration.
- Reusable code MUST be parameterized, side-effect-free, and I/O-free.
- Do not duplicate logic; extract instead.
- Do not over-generalize without at least two realistic reuse cases.

### 5. Constants, Enums & Symbolic Meaning
- Magic values are forbidden.
- Use constants for limits, thresholds, configuration, and repeated literals.
- Use enums for closed sets of states/options; never compare against raw literals.
- Prefer enums over booleans when more than two states are possible or meaning is ambiguous.

### 6. Data Modeling & Flow
- Use `dataclasses` to represent cohesive data flowing through the system.
- Introduce a data object when:
  - 3 related parameters travel together, OR
  - Multiple functions operate on the same data
- Prefer passing a single object over fragmented variables.
- Dataclasses should be **immutable by default** (`frozen=True`).

### 7. Value Objects vs Entities
- **Value Objects**: no identity, immutable, equality by value. Use for IDs, ranges, money.
- **Entities**: have identity, may change over time, equality by identity, protect invariants.
- Value Objects may be frozen dataclasses; Entities should not be frozen dataclasses.

### 8. DTO vs Domain Model
- **Domain Models**: represent business rules, enforce invariants, independent of transport.
- **DTOs**: boundary-only (API, DB, files), contain no business logic. Never reuse DTOs as domain models.
- Always map DTO ↔ Domain explicitly.

### 9. Immutability Levels
- **Level 1 (Default)**: no parameter mutation, pure functions.
- **Level 2 (Domain – Required)**: immutable value objects, frozen dataclasses.
- **Level 3 (Strict)**: no mutation after construction; use new instances for changes.

### 10. Logic & Readability
- Return boolean expressions directly; never return `True`/`False` explicitly when expression exists.
- Normalize logic using formal laws (De Morgan).
- Name complex boolean expressions with `is_`, `has_`, `valid_`.
- Prefer guard clauses over deep nesting.

### Documentation & Docstrings
- Follow **PEP 257** conventions: use triple-quoted docstrings, start with a one-line summary, then a blank line before more detail when needed.
- **All public modules, classes, functions, methods, dataclasses, and exceptions MUST have clear docstrings** that explain intent, usage, and important invariants (not only implementation details).
- Docstrings SHOULD include, where applicable:
  - **Parameters / Args** — name (type): short description
  - **Returns / Yields** — type: short description
  - **Raises** — exceptions that the API may raise and when
  - **Examples** — minimal usage snippets when helpful
  - **Notes** — side effects, thread-safety, and performance characteristics when relevant
- Use **type hints** on signatures and make sure docstrings are consistent with annotations (do not duplicate verbose type information when annotations are present).
- Prefer **Sphinx-compatible** styles (reST) and ensure the project's Sphinx config supports the chosen style (`numpydoc` or `napoleon` are acceptable for NumPy/Google styles).
- Document complex boolean conditions and business rules in plain English so human reviewers can understand intent quickly.
- For generated code, include a human-friendly docstring describing the generated surface, assumptions, and intended usage; avoid auto-generated gibberish.
- Keep docstrings concise, use active voice, and write for readers (maintainers and users) rather than machines. Use doctest-style examples sparingly and only when they are valuable as documentation and tests.

### 11. When NOT to Use Dataclasses
Do not use dataclasses for:
- Entities with lifecycle behavior
- Service/coordinator objects
- Generic "bags of data"
- Classes with complex behaviour or many optional fields

### 12. Error Handling
- Fail fast at boundaries.
- Errors must be explicit and meaningful; do not silently return `None` or `False` for error states.
- Validate inputs at boundaries; assume invariants internally.

### 13. Forbidden Patterns
- Scripts with logic at module scope
- Magic values
- Boolean `if/else` returns
- Mixed responsibilities
- DTO–Domain coupling
- Using entities as value objects

### 14. Final Self-Check (Mandatory)
Before accepting code:
- Can each file be described without "and"?
- Are responsibilities single and clear?
- Are constants, enums, and dataclasses used appropriately?
- Are value objects, entities, and DTOs correctly separated?
- Is core logic pure, deterministic, and testable?

If any rule is violated, regenerate the code before responding.
### MANDATORY GLOBAL RULES
- **1. No executable logic at module scope** (imports and constants only).
- **2. No procedural scripts.** Use functions and/or classes.
- **3. All domain logic must be testable without I/O.**
- **4. Use type hints and docstrings for all public functions.**
- **5. `main()` may only orchestrate calls; no business logic.

### ARCHITECTURE & BOUNDARIES (CLEAN ARCHITECTURE)
- **6. Separate core/domain logic from boundary logic.**
  - Core logic must NOT depend on I/O, frameworks, environment, or time.
  - Boundary/orchestration code may depend on core logic, not the reverse.

- **7. Inject external dependencies (time, randomness, environment, I/O) via parameters.

### MODULE & FILE STRUCTURE RULES
- **8. Each file must represent a single conceptual module.**
- **9. A file MUST be split into multiple modules if it:**
  - Exceeds ~300 logical lines, OR
  - Contains more than one domain concept, OR
  - Mixes I/O, parsing, validation, and domain logic, OR
  - Would change for more than one reason.

- **10. Linguistic test (MANDATORY):**
  - If a file can be described using "and", it must be split.
    ❌ "Parses input and validates data"
    ✅ "Parsing logic for markdown transcripts"

- **11. Each module must have:**
  - A single responsibility
  - A minimal public surface
  - No circular dependencies

### FUNCTION DECOMPOSITION & STRUCTURE
- **12. One function = one conceptual responsibility.**
- **13. Multi-step logic MUST be decomposed into separate functions.**
- **14. A function MUST be split if any of the following are true:**
  - It performs parsing **AND** transformation
  - It performs validation **AND** computation
  - It performs computation **AND** I/O
  - It contains more than one loop
  - It contains more than one conditional decision group

- **15. Extracted functions MUST:**
  - Be parameterized (no reliance on outer-scope variables)
  - Not mutate external/shared state
  - Have intent-revealing names (no helper/util/process/do_work)

- **16. Function size limit:**
  - Max 30 logical lines per function
  - Orchestration functions may only coordinate calls

### CODE REUSE & LIBRARY DESIGN RULES
- **17. Promote reuse by extracting common logic into reusable library routines.**

- **18. Code MUST be extracted into reusable functions/modules if it:**
  - Appears more than once, OR
  - Could reasonably be used by multiple callers, OR
  - Encodes a domain rule or invariant, OR
  - Is independent of I/O and orchestration.

- **Use template imports or factories for UI markup:** Prefer one of these patterns:
  - Store reusable HTML fragments inside `<template>` elements in your HTML and clone them when needed.
  - Export factory functions that build DOM nodes using `document.createElement` and `appendChild`.
  - For large components, keep an HTML template file and load it via static import or server-side include.

- **`innerHTML` only for sanitized dynamic content:** When you must insert HTML that includes user-provided or external data, sanitize the input first with a proven sanitizer, and document the sanitization step in code. Prefer safer alternatives such as setting text via `textContent` or building DOM nodes programmatically.

- **Policy enforcement notes:** Reviewers should flag usages of `innerHTML` in PRs. Exceptions must include a short justification and a pointer to the sanitization routine used.

**Forbidden Practices**
  - **Hard-code $HOME partition path**: Do not use hard-coded paths like `/Users/username/` or `/home/username/`, always use environment variables or relative paths, like this "$EXTERN/Dev/translate/" and use os.path.expandvars() to resolve them. This is so when the code is run on different machines, it will work without modification.
   - **MCP Server Tools**: Do not use MCP (Model Context Protocol) server tools for git operations or other tasks. Always use terminal commands instead (e.g., `git add`, `git commit`, `git status`, `git push`, etc.). Terminal commands provide better visibility, control, and consistency.
  - **Debug Output**: Using `print()` statements (use `debug_log()` from blender_git_lg instead)
   - **PO File Handling**: Using `polib.POEntry` - **ALWAYS use `sphinx_intl.catalog` instead**
   - **Import Violations**:
     - Wildcard imports (`from module import *`) as they pollute namespace and make dependencies unclear
     - Inline imports within methods or functions (except circular dependencies or dynamic imports)
     - Importing the same module multiple times throughout the file - consolidate imports at the top
     - All imports should be at the top of the file, grouped properly
   - **Object Access Patterns**:
     - use direct object '.' accessor, never use `hasattr()` and `getattr()` when direct access is possible
     - Must double-check where objects were declared and ensure proper initialization
     - Use direct `object.attr` access to indicate code soundness - exceptions are better than silent failures
     - Direct access helps identify issues rather than suffering quietly, which leads to dangerous, bloated code
   - **Error Handling**:
     - Try/catch blocks when accurate code can prevent exceptions (slows down code execution)
     - Prefer accurate, clean, and fast lean approach over defensive programming
   - **Legacy Code Access**:
     - Imports or modifications to `project_files/old_codes/` directory (reference only)
     - This directory serves only as a reference point for adapting old code to current system
   - **Logging Standards**:
     - Using `print()` in code/tests - use proper logging system instead
    - For this project: use `from src.blender_git_lg import debug_log`
     - Ensure logging imports are at top of file and NOT REPEATED throughout code

**Project Directory Cleanup & Script Organization**
   - **Root Directory Management**:
     - Keep project root clean and organized with only essential files
     - Move utility scripts from root to appropriate subdirectories after completion
     - Preserve only files directly referenced by main application or core configuration
   - **Script Categorization Guidelines**:
     - **Database Scripts**: `init_database*.py`, `import_*.py`, `migrate_*.py`, `backup_*.py`
     - **Analysis Scripts**: `analyze_*.py`, `fix_*.py`, `optimize_*.py`, `validate_*.py`
     - **Build & Deployment**: `build_*.py`, `generate_*.py`, `deploy_*.py`, `package_*.py`
     - **Maintenance Scripts**: `cleanup_*.py`, `update_*.py`, `convert_*.py`, `test_*.py`
   - **Files That Should Stay in Root**:
     - Application entry points: `main.py`, `app.py`, `run_server.py`
     - Configuration files: `config.py`, `.env`, `pytest.ini`, `requirements*.txt`
     - Documentation: `README.md`, `CHANGELOG.md`, `LICENSE`
     - Package management: `setup.py`, `pyproject.toml`, `Pipfile`
     - Test data directories directly referenced by application code
     - Current project analysis markdown files documenting active development state
   - **Files to Move After Completion**:
     - One-time utility scripts that served a specific purpose
     - Database migration and setup scripts (except main entry points)
     - Code analysis and fixing scripts after they've served their purpose
     - Performance optimization and benchmarking scripts
     - Data import/export utilities and development helper scripts

## DEVELOPMENT WORKFLOW SEQUENCE

### Standard Development Cycle
Follow this sequence for all development work:

1. **Implementation Phase**
   - Make code changes to implement feature/fix
   - Test changes thoroughly
   - Run code quality checks (pylint, pyflakes, py_compile)
   - Commit implementation changes with detailed commit message

2. **Documentation Phase** (REQUIRED after implementation)
   - Update chat history after significant changes using the repository's chat-history format
   - Create or update documentation in `project_files/chats/`
   - Use format: `YYYYMMDD_HHMMSS_<subject>.md`
   - Update `project_files/chats/README_chat_history_index.md`
   - Commit documentation changes as part of the same development cycle

3. **Verification Phase**
   - Verify both implementation and documentation are committed
   - Check git log shows both commits
   - Ensure chat history index is up-to-date

### Cleanup After Each Session
- After each development session, review root directory and move completed scripts/test/debug/md files to appropriate subdirectories (e.g., `scripts/`, `tests/<component>/`) and update documentation to reflect new locations.
- Remove temporary files and obsolete artifacts and commit the cleanup changes with a descriptive message.

### Critical Workflow Rules
- Commit documentation as part of the development cycle to preserve an audit trail of both implementation and reasoning.
---

## References
- `.github/copilot-instructions.md` (source)
- `.github/skills/translation-workflow/SKILL.md`
- `.github/skills/git-action/SKILL.md`
