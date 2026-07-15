# Agent Modes and Search Order

This companion document defines the repo-specific workflow for agent modes and lookup priority.

## Required loading order

For translation, term-definition, or Blender UI lookup tasks, the agent must read the applicable skill files under `.github/skills/` first.
The translation workflow skill is the primary entry point, and its companion notes provide the lookup details.

Suggested load set for translation-oriented work:
- `.github/skills/development-guidelines/SKILL.md`
- `.github/skills/translation-workflow/SKILL.md`
- `.github/skills/translation-workflow/term_search_definition_instruction.md`
- Any linked translation guidance files referenced by the translation-workflow skill

## Mode behavior

### ASK
- Do not run tools.
- Ask clarifying questions or explain the situation.
- Do not search local files or the web.
- When a clarification is needed in the Copilot SDK sense, prefer the equivalent user-input flow rather than speculative searching.

### PLAN
- Do not execute tools.
- Describe the steps and the exact tools that would be used.
- Mention the local search order and any fallback rules.
- Treat this as the planning surface: it should correspond to the SDK's `plan` state and plan-file APIs, not to tool execution.

### AGENT
- Tools are allowed.
- Follow the search priority in this document.
- Keep the loop explicit: inspect, search, read, summarize, then decide the next tool.
- When you need to steer an in-flight turn, use the SDK's immediate delivery semantics; when you are scheduling follow-up work, prefer enqueue semantics.

## SDK grounding

The Copilot SDK exposes the implementation patterns this repo should mirror:

- Session mode is explicit and enumerable (`interactive`, `plan`, `autopilot`).
- Mid-turn course corrections use steering (`mode: "immediate"`).
- Follow-up work uses queueing (`mode: "enqueue"`).
- Clarification requests are handled through the user-input path (`ask_user` / `onUserInputRequest`).
- Custom agent behavior is expressed through instruction files and skill directories, which is why this repository keeps the mode workflow in `.github/skills/`.

## Search priority

1. Read the applicable skill files first.
2. For translation work, use `./search_term.sh "<short term>"` from the repo root before any internet search.
3. Inspect the files reported by the local search and read surrounding context, tooltips, comments, or manual text.
4. Use Blender source under `/Volumes/1TB_BK/hoangduytran/Dev/tran/blender-git` as the primary local source tree.
5. Use Blender manual pages when they improve understanding.
6. Search the internet only after local files and manual sources have been checked.

## Lookup heuristics

- Trim long phrases down to the first few words before searching.
- Prefer file paths and line numbers over standalone snippets.
- Summarize where the term appears in the Blender UI and what user action it supports.
- If local results are weak, retry with a shorter term before moving to web search.

## Notes

- This document is instruction-only; it does not replace the skill files.
- When conflicts arise, prefer the more specific skill guidance over this summary.
