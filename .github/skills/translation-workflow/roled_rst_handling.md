# Rolled RST Role Translation Guidance

This file contains detailed guidance for handling reST *role* markup (for example
`:doc:`, `:ref:`, `:menuselection:`, `:kbd:`, `:guilabel:`, etc.) when generating
and translating PO entries for Blender documentation.

## Core rules

- Preserve anchors/targets: whenever a role contains an explicit anchor or target
  (for example, `:ref:`Label <target>` or `:doc:`Title </path>`), the *target*
  (the part in `<...>` or the anchor name) must not be modified by translation.
  Translators must only change the visible display text portion when appropriate.

- Bare references: when a role contains a bare identifier (e.g. `:doc:`simplify`` or
  `:ref:`dyntopo_introduction``), treat the inner text as a link target. Do **not**
  change the identifier/path. If a translator needs a translatable label, add an
  explicit display form that preserves the target (see examples below).

- Visible text translation: the visible text of roles is translatable when it is
  natural language (e.g., a section title or human-readable label). However, the
  target/anchor itself must always be preserved verbatim.

- Slash labels with explicit links: when a `:doc:` role has a visible label
  containing slashes *and* an explicit `<link>` (e.g.,
  `:doc:`Import/Export </files/import_export/index>`` or
  `:doc:`converted to/from meshes </scene_layout/object/editing/convert>``),
  the visible label is **translatable**. The slash in the label does **not**
  indicate a path in this case because a separate `<link>` is present.

- Bracket conversion for slash phrases: when translating a label that contains
  parentheses with slash-delimited text (e.g.,
  `Transformations (translation/scale/rotation) <link>`), convert the *inner*
  parentheses to square brackets in both the translated and original display
  text to avoid collision with the outer `(Original)` wrapper.

- Code object roles: roles referencing code objects (`class`, `func`, `meth`, `attr`, `mod`) typically refer to programmatic names and **must not** be translated.

- `:kbd:` roles: keyboard shortcut tokens may be localized using the project's keyboard mapping (`data/keyboard_dict.KEYBOARD_TRANS_DIC`). Preserve notation (e.g., `Ctrl+Alt+N`) and add platform-specific context (for example, `role:kbd:platform=macos`) when the key name differs across operating systems.

## Examples

- `Density  Brush Type: :doc:`simplify``
  - `:doc:`simplify`` is a *bare* reference to the `simplify` page. Do **not** edit
    the `simplify` identifier. If you need a translated label, use an explicit
    display plus the unchanged target, e.g. `:doc:`Đơn Giản Hóa </path/to/simplify>`.

- `:ref:`Dyntopo <dyntopo_introduction>``
  - `dyntopo_introduction` is an anchor; preserve it exactly. The display text
    `Dyntopo` can be translated, e.g. ``:ref:`Dyntopo (Dạng động) <dyntopo_introduction>``,
    or translators may choose a localized short label while keeping the anchor.

- `:doc:`Transformations (translation/scale/rotation) </scene_layout/object/editing/transform/introduction>``
  - Translate the full display label, convert inner parentheses to square brackets, and
    preserve the link: ``:doc:`Biến Hóa [dịch chuyển/đổi tỷ lệ/xoay chiều] (Transformations [translation/scale/rotation]) </scene_layout/object/editing/transform/introduction>``.

## Translator instructions (use in PO comments)

- For explicit-display roles (with `<...>` or `<target>`):
  - "DO NOT MODIFY THE TARGET: '<target>' — you may translate the visible label only."

- For bare references (no explicit display text):
  - "LINK TARGET: '<target>' — this is an identifier/path; do not change it. Translate the linked page title or provide an explicit display if needed."

- For code/UI roles (e.g., `:class:`, `:func:`, `:kbd:`):
  - "This is a code/UI identifier — do NOT translate."

## msgctxt conventions (recommended)

- Use msgctxt values to help tooling and translators recognize roles and targets, for
  example:
  - `role:doc:target=simplify`
  - `role:ref:target=dyntopo_introduction`
  - `role:menuselection`

- These contexts allow test scripts and linters to flag accidental changes to
  anchors or suspicious edits to role targets.

## Implementation suggestions for maintainers

1. Add automatic translator comments and msgctxt when extracting PO entries from
   RST: detect `:doc:` and `:ref:` roles and insert the appropriate comment and
   `msgctxt` so translators know the rule.

2. Validation script: implement a checker that detects if a translated PO entry
   appears to have altered an expected anchor/target (e.g., `dyntopo_introduction`
   was changed) and flag it as a potential error.

3. Optional conversion: when generating translated RST output, convert bare
   references to explicit display form (`:ref:`Label <target>``) in generated PO
   comments to give translators a safe, translatable label while preserving
   anchors.

4. Add a `roled-rst` test suite that ensures extraction, msgctxt, and validation
   behavior works consistently and flags regressions.

5. Keep regex patterns for slash-label detection centralized in `pattern_def.py`
  and ensure handlers use those canonical regexes for path-vs-label decisions.

5. Localize `:kbd:` using `data/keyboard_dict.KEYBOARD_TRANS_DIC` when extracting PO entries for keyboard tokens; include platform context and unit tests that verify mappings for common keys (e.g., Ctrl, Cmd, Alt) and ensure the notation is preserved.

## Related files and automation
- See the `SKILL.md` (translation-workflow) for a high-level summary and quick
  links. This file contains the canonical, machine-readable details and
  examples to be referenced by tooling and PR templates.
