# Augmented Lookup (PO DB + Local PO tables)

This document describes how Copilot/agent workflows should perform *augmented lookup* when producing Vietnamese translations or terminology suggestions. The goal is to **always prefer existing, human-authored translations** (from the project's PO tables and local DB) before falling back to LLM-generated output.

> See `.github/skills/translation-workflow/SKILL.md` for the overall translation workflow, terminology rules, and standard lookup priorities.

## What to use (priority order)

1. **INTERFACE_VI** (primary): the most authoritative Vietnamese UI translation table.
2. **MAIN_DICT** (secondary): localized terminology and domain-specific translations.
3. **Suggestion store (po_dicts.db)**: user-edited translation suggestions and corrections persisted by the tool.
4. **LLM/Google fallback**: only when there is no existing translation in the above sources.

## What “augmented lookup” means

- When an agent is asked to provide a Vietnamese translation (term, UI label, abbreviation expansion, etc.), it must first check the existing translation tables and suggestion store.
- Only if the term is *not found* in any of these sources should the agent generate a translation via an LLM or other external service.
- The agent should clearly indicate the source of the translation (e.g., “from INTERFACE_VI”, “from MAIN_DICT”, “from suggestions DB”, or “LLM fallback”).

## How to perform the lookup (recommended approaches)

### 1) Prefer PO tables (INTERFACE_VI then MAIN_DICT)

The project already has tooling for this in `src/translation/service.py` and `src/po_tables.py`.

A typical lookup flow:

1. Load configured PO tables:
   - `from src.po_tables import load_po_tables`
   - `tables = load_po_tables()`
2. Check `tables["INTERFACE_VI"]` first, then `tables["MAIN_DICT"]`.
3. For each table, try an exact `msgid` lookup (optionally with `msgctxt`).

This mirrors the order used by the main translation service `TranslationService` (see `LOOKUP_ORDER`).

### 2) Use the suggestion store (`data/database/po_dicts.db`)

The SQLite database at `data/database/po_dicts.db` is the canonical store for **user-edited suggestion history** and **correction rules**. The “suggestions” table is the primary lookup source for translations that were created/accepted by reviewers.

- This DB is already used by `src/translation/suggestions.py` and `src/translation/service.py`.
- When a term is missing from the PO tables, check the suggestion store before generating new content from an LLM.

### 3) LLM / external fallback

Only after exhausting the PO tables and the suggestions DB should an agent fall back to a generated translation. This keeps results consistent with existing translations and avoids overwriting community-approved wording.

## Agent behavior guidelines

- **Do not invent translations** when an existing translation is available in the configured PO tables or the suggestion store.
- When multiple sources provide a translation, prefer **INTERFACE_VI > MAIN_DICT > suggestions DB**.
- If you must produce a new translation (LLM fallback), annotate it as such, and suggest that it be reviewed/added to `MAIN_DICT` or `vi.po`.

## Quick lookup commands (for local use)

- To inspect the PO table configuration:
  ```sh
  python -c 'from blender_git_config import ProjectConfig; print(ProjectConfig().get_po_tables())'
  ```

- To query the suggestion store directly:
  ```sh
  python -c 'from src.translation.suggestions import SuggestionStore; from pathlib import Path; store = SuggestionStore(Path("data/database/po_dicts.db")); print(store.find_exact("Some term"))'
  ```

---

> Notes:
> - This file is meant to be read by agents and contributors working on translation suggestion tooling.
> - For the overall translation workflow and rules, refer to `.github/skills/translation-workflow/SKILL.md`.
