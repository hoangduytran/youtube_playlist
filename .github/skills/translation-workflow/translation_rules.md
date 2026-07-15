# Translation Rules

This document describes the rules for translating GNU gettext PO files used in this
project. Follow these rules to ensure consistent, safe, and high-quality translations.

---

## General rules
- Translate only msgid → msgstr
- Do NOT modify msgid
- Preserve line breaks and whitespace
- Do not merge or split entries
- Keep the same punctuation unless target language requires changes
- Use natural, professional language

## Tone

- Formal technical documentation
- Avoid slang
- Prefer concise sentences

## reStructuredText (RST) / markup rules

**Treat all RST syntax as immutable.** Follow these rules strictly when
translating RST content:

- Do not modify markup, indentation, roles, or directive names.
- Translate only human-readable text (the visible content); do not alter RST
  tokens or markup syntax.
- Do NOT translate:
  - Code blocks
  - Inline literals (``like this``)
  - Roles and directive names (for example, `:role:` and ``.. directive::``)
- Preserve substitution markers (e.g., `|substitution|`) and other inline
  syntax verbatim.
- Keep indentation intact and preserve the structure of lists, headings, and
  tables to avoid breaking the documentation build.

## Placeholders & variables

- Preserve placeholder tokens exactly: do not change their names or syntax. Examples:
  - `%(name)s`
  - `{variable}`
  - `%s`, `%d`

- Reordering placeholders in the translated string is allowed when required by
  the target language grammar (for example, Vietnamese places adjectives after
  nouns). When reordering:
  - Keep the placeholder tokens exactly as in the source (do not rename or
    alter the placeholder syntax).
  - For printf-style placeholders (`%s`, `%d`), you may use positional indexes
    (e.g., `%2$s`, `%1$d`) to indicate the correct order in translation — be
    careful and verify correctness in review.
  - Prefer named placeholders (`{name}` or `%(name)s`) when available; they make
    reordering safer and clearer.
  - Add a short translator comment to the PO entry explaining the reordering
    and the grammatical reason, prefixed with `TRANSLATOR NOTE:` so reviewers
    and developers can understand the change.

- If reordering would break formatting or leave ambiguity, open an issue or ask
  a reviewer for guidance.

## PO-specific rules
- Only translate entries that are **untranslated** (empty `msgstr`) or marked `fuzzy`.
  Do **not** modify entries that already contain approved translations (non-empty
  `msgstr` without the `fuzzy` flag) or *obsolete* entries (lines beginning
  with `#~ `).
- Preserve comments (`#`, `#.`) — if you add notes, use `TRANSLATOR NOTE:`
  comments to explain rationale.
- Do not remove `fuzzy` markers unless instructed; when resolving a fuzzy entry,
  remove the `fuzzy` flag only after verification in review.
- When an entry is filled by automation or a script (for example, a match from
  `vi.po` applied by `apply_vi_translations_to_chunks.py`), **add a translator
  comment indicating automation and include the exact token `AAI translated`**
  in the entry's translator comment (`tcomment`) for traceability. Prefer the
  form: `TRANSLATOR NOTE: applied from vi.po; AAI translated` so reviewers can
  easily identify automated changes. Do **not** remove `fuzzy` solely because
  the translation was automated; leave verification and flag removal to a
  human reviewer.
- Keep `msgctxt` unchanged.
- Preserve plural forms structure.
- Preserve flags, escaped quotations, and special markup exactly as in the source: keep escape sequences (for example `\"` inside `msgid`) and DO NOT alter inline roles or markup (e.g., ``:doc:`...` ``, ``:ref:`...` ``, ``:kbd:`...` ``, backticks, bold/italic `*` markers, angle-bracket links `<...>`, etc.). Preserve PO flags (`fuzzy`, `#,`, `#.`) and comment markers verbatim; if you believe a change is necessary for grammatical or technical reasons, add a `TRANSLATOR NOTE:` explaining the rationale and request reviewer confirmation.

## Glossary & local lookup (no database)

For recurring UI phrases and project-specific wording, consult the glossary at
`.github/skills/translation-workflow/translation_guideline/glossary.md` and
apply its preferred translations to keep terminology consistent.

When translating chunk files, prefer existing glossary entries and PO sources
from the project before creating a new translation. The lookup priority is:

1. INTERFACE_VI (UI/interface-focused translations)
2. MAIN_DICT (project-wide glossary)

This project does not use a database. Prefer local glossary entries and PO files
(`vi.po`, `ref_dict.po`, `accepted.po`, etc.) for consistent translations.

Guidance:
- If an exact `msgid` match is found in the local PO sources, reuse the
  corresponding `msgstr` verbatim (adjusting surrounding punctuation or casing
  only if necessary for grammatical correctness).
- Reordering placeholders to satisfy target-language grammar is allowed (see
  Placeholders & variables), but if you reuse a dictionary term and reorder
  placeholders, add a `TRANSLATOR NOTE:` comment to the PO entry explaining the
  change and the source dictionary (e.g., "TRANSLATOR NOTE: used term from
  INTERFACE_VI; placeholders reordered for Vietnamese grammar").
- If no local match is found, proceed with translation normally but mark the
  entry for reviewer attention (a short comment describing uncertainty is
  helpful).

### Reference lookup in source & docs

Before creating a new translation for an ambiguous or domain-specific term,
search the project's historical sources for intended meaning and usage:

- Search the Blender source snapshots under `project_files/old_codes/blender_src`
  to find occurrences and usage context. Example commands:

  - Ripgrep search: `rg -n "<term>" project_files/old_codes/blender_src`
- When searching `project_files/old_codes`, exclude translation and binary files to reduce noise. Example (ripgrep):
  - `rg -n --glob '!*.po' --glob '!*.pot' --glob '!*.mo' --binary-files=without-match "<term>" project_files/old_codes/blender_src`
  - If you prefer a simpler exclude: `rg -n --glob '!*.po' --glob '!*.pot' "<term>" project_files/old_codes/blender_src`
  - If `rg` is unavailable, filter search results to ignore files matching `*.po`, `*.pot`, `*.mo`, `*.pyc`, etc.
  - Use `git -C project_files/old_codes/blender_src blame <file>` to see when a
    line was introduced and by whom.

- Search the legacy documentation under `project_files/old_codes/blender_doc` to
  find RST usages and explanatory text that clarify meanings:

  - `rg -n "<term>" project_files/old_codes/blender_doc`
  - Open the matching RST files and read surrounding paragraphs for intent.

- When you find a canonical or authoritative usage, prefer that translation and
  cite the source in the PO entry as a `TRANSLATOR NOTE:` (for example,
  `TRANSLATOR NOTE: source: blender_src/space_view3d.py:1234`).

- If searches are inconclusive, proceed with translation, flag the entry for
  reviewer attention, and include the search commands and results in a brief
  comment so reviewers can reproduce your investigation.

### Add-on names, menu text, and section headers (abbr rule)

When a prominent English add-on name or UI label appears in running text and the
entire `msgid` is **not** present in the REPEAT table, use RST abbreviations to
hide the English while keeping hover access:

- First check REPEAT with `scripts/is_in.py`. If the full `msgid` exists in
  REPEAT, keep the existing REPEAT wording and do not apply the :abbr: rule.
- If the `msgid` is not in REPEAT and the phrase is a **menu item, command
  button, or section header**, render it as:
  - `:abbr:`Vietnamese (English)``
  - Example: `:abbr:`Chép Biến Hóa Toàn Cục (Copy Global Transform)``
- Verify the phrase’s role by searching the legacy manual sources under
  `project_files/old_codes/blender-manual/manual` (RST) before applying :abbr:.
  If unsure, add a `TRANSLATOR NOTE:` explaining the evidence.

Tools & scripts you can use:
- Search local PO files (`vi.po`, `ref_dict.po`, `accepted.po`) for exact matches
- `scripts/check_dict_entry.py` — quick CLI lookup for a string
- `scripts/is_in.py` — check whether a term exists in a dict table (record presence)
- `scripts/get_tran.py` — get current translation with priority lookup (INTERFACE_VI → MAIN_DICT → Google)
- FastAPI lookup endpoints (via `translate_httpclient`) — for programmatic
  prioritized lookups `INTERFACE_VI` → `MAIN_DICT`

### REPEAT entries: prefer square brackets for English originals

For strings that are present in the `REPEAT` table (global, repeated UI phrases), use square brackets to include the English original in the final Vietnamese translation. This helps readers reference the original English while avoiding confusion with parentheses used elsewhere.

- Preferred form: `Vietnamese [English]` (note square brackets and a single space before `[`)
  - Example: `msgstr "Chép Biến Hóa Toàn Cục [Copy Global Transform]"`

- Rationale: We previously used parentheses `(...)` for the English original. Parentheses are ambiguous because they are also used for other inline clarifications; square brackets make the original English easier to identify in the final rendered HTML.

- Rules:
  - Apply this only when the full `msgid` exists in the `REPEAT` table (use `scripts/is_in.py` to verify).
  - Do NOT wrap square brackets around RST roles or inline markup. In particular, avoid enclosing `:kbd:`, `:menuselection:`, inline literals (``like this``), or any role/directive content inside the brackets. The bracketed English should be plain text only.
  - If the English original is part of a larger sentence or contains RST markup, add a `TRANSLATOR NOTE:` describing the proposed square-bracket change and request reviewer confirmation before applying.
  - When in doubt, flag the entry for review rather than changing RST markup automatically.

- Tools: Use `scripts/is_in.py` to check REPEAT membership. A helper script `scripts/find_repeat_parentheses.py` can scan PO files and create a report of candidate entries that currently use parentheses and should be converted to square brackets.


## Chunk translation workflow

When translating chunk files, write the translated chunks to
`data/po_files/translated_chunks/` and keep the same filename as the source
chunk. For example, translating `data/po_files/chunks/20250609_blender-manual-
manual-vi_chunk_000012.po` should produce
`data/po_files/translated_chunks/20250609_blender-manual-manual-vi_chunk_000012.po`.

Guidance:
- Ensure `translated_chunks/` exists before writing; create the directory if
  needed and preserve file permissions consistent with the repository.
- Preserve the PO file header/metadata when writing translated chunks so tools
  that rely on header fields continue to work.
- If a glossary match (INTERFACE_VI → MAIN_DICT) was applied to multiple
  entries, add a short translator comment in the translated PO to document the
  source and rationale (e.g., "TRANSLATOR NOTE: used INTERFACE_VI entry for
  'Open file'; reordered placeholders for Vietnamese grammar").
- For batch workflows, consider producing a checksum or manifest alongside
  `translated_chunks/` that lists the source chunk, corresponding translated
  file, and any special notes (optional but helpful for review).


## Output format

- Ensure the produced translation keeps valid PO syntax.
- When submitting, include only the translated PO content (the translated files
  themselves), not auxiliary text.

---

## Examples

- Correct:

  msgid "Open file"
  msgstr "Mở tập tin"

- Preserve placeholders:

  msgid "Processed %(count)d files"
  msgstr "Đã xử lý %(count)d tập tin"

---

If you need clarification on any rule or encounter an unusual case, open an issue
or ask a reviewer on the project maintainers' channel.

