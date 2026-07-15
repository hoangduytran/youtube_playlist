---
name: translation-workflow
description: "Project-specific translation workflow rules and tooling for the Blender Vietnamese translation project: PO/RST handling, debug logging, testing, and helper scripts."
---

# Translation Workflow Skill

## Overview
This skill documents project-specific conventions, automation tips, and quick utilities for working on Blender Vietnamese translations in this repository. It is intended to be loaded by copilot/agent tooling when tasks touch translation PO files, RST markups, or the project's data processing scripts.

> Translator note: For the translator-facing, concise rule set and examples see `.github/skills/translation-workflow/translation_rules.md`.
>
> Agent note: For augmented lookup behavior (INTERFACE_VI → MAIN_DICT → `po_dicts.db` → LLM fallback), see `.github/skills/translation-workflow/augmented_lookup.md`.

## When to use
- Editing or processing PO files (files under `data/` and `data/po_files/`).
- Implementing or reviewing RST markup translation logic (RST markups and `:abbr:` patterns).
- Writing scripts that touch translation resources (no database in this project).
- Adding automation or tests that work with this project's PO processing pipeline.

## Agent modes and lookup order
- For translation or term-definition tasks, read the applicable skill files in `.github/skills/` before starting any search work.
- Use the companion file `.github/skills/translation-workflow/agent_modes_and_search_order.md` for the full ASK / PLAN / AGENT mode rules.
- Follow the local-first lookup order: skill files, then `./search_term.sh "<short term>"`, then Blender source/manual context, and only then the internet.
- When using `search_term.sh`, trim the query to the first few words of the target phrase so local source lookup stays focused and reliable.
- The mode model mirrors the Copilot SDK surface: clarification requests map to user input handling, planning maps to the SDK plan APIs, and active work should respect the SDK's steering/queueing split (`mode: "immediate"` for steering, `mode: "enqueue"` for follow-up work).

## Key rules (must-follow)
- Debug logging: **Never use `print()` for runtime debugging**. Instead import and use the project's logging helper:

```py
from src.blender_git_lg import debug_log

# Example
debug_log(f"Processing file: {filename}")
```

- PO file handling: Use `sphinx_intl.catalog` to load and dump PO files. Do **not** use `polib.POEntry`.
  - Example modules: `sphinx_intl.catalog`, `babel.messages.Catalog`
  - Use `sphinx_intl.catalog.load_po()` and `sphinx_intl.catalog.dump_po()` for all PO operations.
  - Centralized test/config values: **Do not hard-code PO paths or output dirs in tests or scripts.** Use the YAML config at the repo root, `blender_git_config.yaml`, and the loader `blender_git_config.py` (e.g. `from blender_git_config import get_test_po_path, get_output_dir`) to obtain canonical test data paths and project constants.

- RST/markup lookup rules (priority when resolving translations, in order):
  1. Local glossary and PO sources (e.g., `vi.po`, `ref_dict.po`, `accepted.po`)
  2. Existing translated context in nearby PO entries or RST sources
  3. AI-generated fallback only when local lookups fail

- Compound-abbreviation fallback (abbr handler special-case):
  - For `:abbr:` patterns with expansions (e.g., `:abbr:`DCT (Discrete Cosine Transform)``), handlers will:
    1. Attempt to translate the expansion via DB precedence (INTERFACE_VI → MAIN_DICT).
    2. If the expansion is missing in DB, attempt to translate the abbreviation itself (e.g., `DCT`).
    3. If the abbreviation resolves to a *compound translation* that contains the English expansion followed by a colon and Vietnamese text (e.g., `"Discrete Cosine Transform: Biến Hóa ..."`), use the whole compound string as the expansion text in the final rendered `:abbr:` output.

- Database connection behavior and test-time overrides:
  - This project does not use a database; avoid DB-dependent helpers and prefer local PO/glossary lookups.

- Special-case: ROLLED RST markup handling
  - Detection: Rolled roles are detected using `ROLLED_CANDIDATE_RE` (see `pattern_def.py`). This matches roles (except `:abbr:`) whose inner text contains an angle-bracket target (`...<target>...`), or generally forms that include a display and a link/target element.
  - Parsing steps (canonical helpers in `pattern_def.py`):
    1. Use `ROLLED_ANGLE_TARGET_INNER_RE` to split the inner into `display` and `<target>` (the part inside angle brackets). The `<target>` is an identifier/path and is NOT translated.
    2. Split the `display` text with `ROLLED_BRACKET_SPLIT_INNER_RE` into `outbrk_txt` (outer/non-bracketed text) and optional `brk_text` (parenthesized/bracketed text).
  - Rule (en_goes_first precedence):
    - If **either** `outbrk_txt` or `brk_text` is an English entry present in the local `en_goes_first` PO, then **treat the non-bracketed text as the preserved English key and do NOT translate it**.
    - Translate the bracketed text (`brk_text`) and render the result using the project's English-first display style. Specifically: output as `<outbrk_txt>: <brk_text_translation>` (i.e., keep `outbrk_txt` verbatim and show the translated bracketed text after a colon).
    - If there is no `brk_text` (no parentheses) and `outbrk_txt` is in `en_goes_first`, leave `outbrk_txt` untranslated (no added translation text).
  - Examples:
    - Source: `:ref:`HMD <hardware-head-mounted-displays>` with `HMD` in `en_goes_first` → output `HMD (Head-Mounted Displays: Hiển Thị Gắn Trên Đầu)` or, when following the project display rule, `HMD: Hiển Thị Gắn Trên Đầu` (keep `HMD` as-is and provide translated expansion).
    - Source: `:doc:`Head-Mounted Displays </hardware-head-mounted-displays>` and `Head-Mounted Displays` in `en_goes_first` → keep `Head-Mounted Displays` untranslated and append the translated expansion for the bracketed part when present.
  - Notes:
    - The angle-bracket `target` or link path (e.g., `<...>` or `<path>`) is not translated and is preserved in the markup output.
    - This special-case has higher precedence than generic translation fallbacks: if an `en_goes_first` match exists, follow this rule rather than translating the non-bracketed text.
    - Apply case-preservation rules when inserting translations so English case is preserved in the output.
    - `:abbr:` roles are intentionally excluded from the rolled-candidate extractor and have their own handling rules.

  ## Role-based link translation guidance (summary)

  - When a role contains an explicit target/anchor (e.g., ``:ref:`Label <target>` `` or ``:doc:`Title </path>` ``) the *target/anchor* must be preserved exactly. The visible label may be translated when it is natural language, but the target path or anchor must remain unchanged.
  - For bare references (e.g., ``:doc:`simplify``` or ``:ref:`dyntopo_introduction```), treat the inner text as a link target/identifier — do NOT change it. If a translated label is required, prefer an explicit display form that preserves the target (e.g., ``:doc:`Đơn Giản Hóa </path/to/simplify>` ``).
  - Code and UI object roles (``:class:``, ``:func:``, ``:meth:``, ``:attr:``) refer to program/UI identifiers and should not be translated. ``:kbd:`` entries may be localized using `data/keyboard_dict.KEYBOARD_TRANS_DIC` (preserve notation such as `Ctrl+Alt+N` and add `msgctxt` when platform-specific, e.g., `role:kbd:platform=macos`).
  - Add translator comments and `msgctxt` where possible (e.g., ``role:ref:target=dyntopo_introduction``) so translators and linters can enforce the rules.

  See `.github/skills/translation-workflow/roled_rst_handling.md` for detailed rules, examples, and implementation suggestions.

- Abbreviation & case rules: preserve English case conventions and follow the repository's abbreviation formatting rules (Vietnamese-first format unless listed in `en_goes_first.po`).

- Keyboard shortcut translations: Use `data/keyboard_dict.py` (`KEYBOARD_TRANS_DIC`) for mapping key names.

## Procedures & examples

### AI term definition lookup instruction
See the dedicated guidance in `term_search_definition_instruction.md` for exact step-by-step AI instructions.
- Make term searches concise: use the first few words of the target phrase.
- Invoke `./search_term.sh "<short term>"` from project root.
- Parse and summarize path/context/action details for translation sanity checks.

- To run the project's tests locally (preferred interpreter configured via `PYENV`):

```bash
$PYENV/bin/python3 -m pytest tests/ -v
```

- To run project scripts, use the configured interpreter (examples):

```bash
$PYENV/bin/python3 scripts/translation/tran_po.py vi.po --dry-run
```

- Translation data & naming conventions
  - `vi.po`: Main Vietnamese translation file (primary canonical translation)
  - `ref_dict.po`: Translation reference dictionary for technical terms
  - `current_abbrev_list.po`: Abbreviation mappings and canonical forms
  - `accepted.po` and `never_translated.po`: Quality control states for approved/unapproved entries
  - Timestamped exports: `YYYYMMDD_blender-*-vi*.po` files are version-specific exports from the translation platform

- Examples of typical checks:
  - Ensure translations in `vi.po` are preferred when available.
  - Respect `never_translated.po` entries (do not translate listed tokens).
  - Keep code literals (``register``) and math markup (`:math:`) unchanged.

## English Reference Strategy
The translation approach uses English references (repeating, quoted text, and abbreviations) to help readers:
- Retain original English words/phrases for easier cross-referencing
- Find corresponding sections/pages/phrases in English equivalent articles
- Understand the full context by being able to reference English documentation
- Bridge the language gap between Vietnamese understanding and English technical resources

This dual-language approach ensures Vietnamese readers can both understand content in their native language while maintaining connection to the broader English Blender community and documentation.

## Scripts & resources included
- `./check_prints.py` — small utility that scans the repository for `print()` calls and reports locations where `debug_log()` should be used instead.

- `./scripts/find_term_context.py` — helper to search the legacy Blender source (`project_files/old_codes/blender_src`) and documentation (`project_files/old_codes/blender_doc`) for occurrences of a term and its git history. Useful for verifying the canonical meaning of UI or domain-specific terms before translating.

  Example usage:
  - Human-readable output: `./scripts/find_term_context.py "Open file"`
  - JSON output: `./scripts/find_term_context.py "Open file" --json`
  - Search specific paths: `./scripts/find_term_context.py "Pose Mode" --paths project_files/old_codes/blender_src project_files/old_codes/blender_doc`

### Search in current Blender sources: `sblender` 🔍

Use the helper (search_term.sh) to list every occurrence of the term in the active source tree to myhists.txt.  The goal is not merely to find a file name but to **interpret** the results:

1. Open each reported path and read the surrounding code, comments or UI
   registration; this usually reveals the operator/function’s purpose and any
   tooltip or description that accompanies it.
2. Note where the string appears in menus, headers or tooltips – this tells
   you where the term is actually shown in the Blender interface.
3. Summarise the behaviour and intent in plain Vietnamese (or English) so
   other translators can understand why a particular wording is needed.
4. Propose a Vietnamese translation that reflects that intent; keep any
   English keywords or technical terms if they match the project’s glossary.

For example, “Jump Time by Delta” was located in `screen_ops.cc` and defined
as an operator that shifts the current frame by a user-specified offset –
thus a good translation is **"Nhảy thời gian theo khoảng delta"** with a
tooltip like _"Nhảy tới trước/lùi lại một số khung hình hoặc giây cho trước"_.

In practice the command you run looks like:

```sh
# ask Spotlight for files where the **full phrase** occurs in the text
search_term.sh "<term>"
```
search_term.sh is a convenient wrapper around `mdfind` that filters to relevant source files and shows matching lines with context.  You can also use the `search_term` shell function defined in the script for the same behavior.

if matches are found, the output looks like:

```==== path/to/file1 ====
23: ... code line with the term ...
```
This shows the file path and line number for each match, allowing you to quickly open the file and read the context.

#### handy shell wrapper

For quick lookups you can either use the small wrapper script `search_term.sh`
stored at the project root **or** define a shell function yourself:

```sh
# invoke the script directly:
#   ./search_term.sh "Drop Scene"           # writes filtered results to myhists.txt

# or equivalently, the function version (identical logic):
search_term() {
    term="$1"
    mdfind "$term" |          # spotlight lookup
        grep -Ei '\.(c|cc|cpp|py|rst)$' > myhists.txt
    # optionally inspect the hits too
    grep -n "$term" myhists.txt || true
}
```

Both variants search for *any string* you supply, filter to relevant source
extensions, write the matching filenames into `myhists.txt`, and then
run `grep -n` over that file to show line numbers for immediate review.  The
script is simply the function written out to a standalone file and made
executable, providing a convenient one‑step command `./search_term.sh`.

> **Translation lookup:** once you’ve located a term and inspected its
> context, you can quickly query the current Vietnamese tables with the
> project helper `ftr.py` in the repository root.  For example:
>
> ```sh
> ./ftr.py "Open File"            # lookup across INTERFACE_VI / MAIN_DICT
> ./ftr.py "Merge" ctx=toolbar    # include msgctxt when necessary
> ```
>
> The tool also supports editing entries (see its `--add`, `--delete`,
> and `--save` flags) but most translators only use it for lookups.

To make the most of this tool, follow the mini‑workflow documented at the top of
`src/search_tool/rust_search_blender/README.md` (the Rust binary is now the primary tool):

1. **Locate** the string with the script (or `sblender`).
2. **Open** the reported file(s) and read the surrounding code/comments or the
   manual paragraph—this often reveals the operator’s purpose or the meaning of
   an option.
3. **Summarise** the behaviour in plain Vietnamese (or English) in a few words
   so other translators understand why a particular render was chosen.
4. **Translate** the term, carrying over any tooltip/explanatory text exactly
   when appropriate.  The read‑up in the script includes examples such as the
   “Corrective Flip Normals” case we handled earlier in this session.

Following these steps with the Rust helper keeps translations accurate and gives editors
confidence that the English source was understood correctly.

This is primarily meant for AI assistants helping users to understand terms; the Rust binary does **not** modify any files and can be safely run in a CI or development environment.

### AI-assisted PO translation: `tran_po` 🔧
Use the `tran_po` tool to perform a research-driven, AI-assisted translation of a single PO file.

**Operational behavior:** Given a PO file, `tran_po` will:
- Open the PO file and, for each `msgid`, consult the Blender online manual at https://docs.blender.org/manual/en/latest/ for authoritative definition and context, and inspect the local Blender source tree at `project_files/old_codes/blender_src` to understand the function or UI element behavior.
- Compare findings against existing Vietnamese translations in `data/po_files/vi.po` and `data/po_files/new_cor_0023.po`, then suggest the most appropriate Vietnamese `msgstr`.
- Insert or overwrite the `msgstr` with the chosen translation (or add it if empty) and write the output PO file to `output_files/rst_markups/{originalname}_ai_translated.po`. The original PO file is not overwritten unless `--overwrite` is explicitly specified.

**Notes:**
- Use `--dry-run` to preview results without writing files and `--backup` to keep a `.bak` of the original.
- `tran_po` must produce structured logs and an audit CSV listing entries that were auto-translated vs. those requiring human review.
- Keep PO headers, charset, and translator metadata intact. Do not finalize `fuzzy` entries without human review.

**Example:**
`$PYENV/bin/python3 scripts/translation/tran_po.py vi.po --dry-run`

**Implementation checklist (guidance for implementers):**
- Preserve PO headers and metadata; use `sphinx_intl.catalog.load_po()` and `dump_po()` for IO.
- Lookup context in the Blender manual and local source tree (cache results when possible).
- Prefer `vi.po` and `new_cor_0023.po` translations when appropriate and document source matches in the audit CSV.
- Add flags: `--dry-run`, `--backup`, `--overwrite`, `--review-tag`.
- Add machine-translation metadata (e.g., `X-Auto-Translated: true`) or an audit CSV entry for each auto-translated msgid.
- Implement unit tests and a small sample fixture; ensure deterministic output for `--dry-run`.

### Bulk PO Find-Replace: `repl` 🔧
Use the `repl` tool to perform case-aware bulk find-replace operations across PO translation files.

**Operational behavior:** Given search patterns and replacement text, `repl` will:
- Search all PO files in `data/po_files/` and `blender-ui/ui/` directories.
- Match `msgid` and/or `msgstr` fields against provided substring patterns.
- Apply replacements with optional case preservation (matching the case pattern of found text).
- Protect RST/MD markup regions (link targets, code literals, paths) from modification.
- Process files in parallel using `multiprocessing.Pool` with `cpu_count - 2` workers.

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `--msgid` | `str` | Substring pattern to match in `Message.id` |
| `--msgstr` | `str` | Substring pattern to match in `Message.string` |
| `--replace` | `str` | Replacement text |
| `--nocase` | flag | Enable case-insensitive matching (`re.IGNORECASE`) |
| `--case-mode` | `ID\|STR\|REP` | Case matching mode (default: `STR`) |
| `--backup` | flag | Save original files before modification |
| `--dry-run` | flag | Preview changes without writing files (default: enabled) |
| `--no-dry-run` | flag | Apply changes to files |

**Case Matching Modes:**

| Mode | Behavior |
|------|----------|
| `ID` | Match replacement case to the case of match fragment in `msgid` |
| `STR` | Match replacement case to the case of match fragment in `msgstr` |
| `REP` | Use replacement text literally as-is (no case adjustment) |

**Case Detection:** The tool detects these case patterns:
- `LOWER` - all lowercase: `biên soạn`
- `UPPER` - ALL UPPERCASE: `BIÊN SOẠN`
- `TITLE` - Title Case Each Word: `Biên Soạn`
- `SENTENCE` - Sentence case: `Biên soạn`
- `MIXED` - Mixed case: preserve as-is

**RST/MD Markup Protection:** The following regions are protected from replacement:
- Link targets: `<hardware-head-mounted-displays>` in `:ref:` and `:doc:` roles
- Code literals: `` ``code_here`` ``
- Keyboard shortcuts: `:kbd:`Alt-RMB``
- Doc paths: `</editors/preferences/addons>`

**Example usage:**

```bash
# Dry-run preview (default)
$PYENV/bin/python3 scripts/run_repl.py \
    --msgid "Scale FPS" \
    --msgstr "Tỷ Lệ" \
    --replace "Đổi Tỷ Lệ Tần Số Khung Hình"

# Case-insensitive search
$PYENV/bin/python3 scripts/run_repl.py \
    --msgid "edit mode" \
    --msgstr "biên soạn" \
    --replace "chỉnh sửa" \
    --nocase

# Apply changes with backup
$PYENV/bin/python3 scripts/run_repl.py \
    --msgid "Dissolve" \
    --msgstr "Hòa Tan" \
    --replace "Tiêu Hủy" \
    --no-dry-run \
    --backup

# Use literal replacement (no case adjustment)
$PYENV/bin/python3 scripts/run_repl.py \
    --msgid "viewport" \
    --msgstr "cổng nhìn" \
    --replace "Khung Nhìn 3D" \
    --case-mode REP
```

**Implementation location:** `src/repl/` module and `scripts/run_repl.py` CLI entry point.

**Audit trail:** Each replacement operation logs timestamp, file path, line number, msgid, msgstr before/after, case mode, and match count to `output_files/repl_audit/`.

### AI assistant guidance for translations (must-follow)
- Always consult `.github/skills/translation-workflow/translation_guideline/glossary.md` and `data/po_files/vi.po` before suggesting or applying translations; prefer glossary entries and `vi.po` canonical translations.
- Enforce glossary terminology consistency (for example: **always** use `bám dính` for "snap" translations — do not use `bắt điểm`).
- When using automated translation (`tran_po` or AI agents):
  - Add audit metadata for each automated change (CSV row) and add PO comment `#, ai-generated` and a header `X-Auto-Translated: true` when writing machine-generated entries.
  - Do not finalize or clear `fuzzy` entries without explicit human review.
  - Tag AI-suggested changes with `--review-tag=ai` and include the sources used (manual page links, source file paths) in the audit CSV.
- Do not commit auto-translated changes directly to `main` — create a branch, include tests and review notes, and open a PR for human review.

## How to update this skill
- Edit `SKILL.md` via PR; include a one-line summary and at least one example demonstrating the rule or process being added/changed.
- If adding automation scripts to the skill directory, document invocation and required environment variables.

## References
- Project logging helper: `data/blender_git_lg.py`
- RST/PO rules and helper scripts: `find_replace_handlers/`, `data/` and `scripts/`
- Tests: `tests/`
- Agent Skills spec: https://agentskills.io/ and https://code.visualstudio.com/docs/copilot/customization/agent-skills
