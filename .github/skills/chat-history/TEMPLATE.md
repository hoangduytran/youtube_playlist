# Chat History Template

**Session Date:** YYYY-MM-DD
**Session Time:** HH:MM:SS - HH:MM:SS
**Duration:** HH:MM:SS
**Status:** Complete|In Progress
**Summary:** One-line summary of the session

========================================================================================================

## Thread 1: [Thread Topic]
**Started:** HH:MM:SS
**Thread Duration:** HH:MM:SS
--------------------------------------------------

**User Question:**
[Full user question/request verbatim]

**Assistant Response:**
[Summary of actions, technical details and outcomes — include code blocks only for code or shell snippets]

========================================================================================================

## Thread 2: [Thread Topic]
**Started:** HH:MM:SS
**Thread Duration:** HH:MM:SS
--------------------------------------------------

**User Question:**
[Full user question/request verbatim]

**Assistant Response:**
[Summary of actions, technical details and outcomes]

---

Notes:
- Use the END time (`$PROJECT_DIR/et` or `$PROJECT_DIR/et-session`) as the filename prefix: `YYYYMMDD_HHMMSS_<short-descriptor>.md`.
- Preserve verbatim transcripts as plain text; fence only code or shell blocks with the appropriate language label (```bash```, ```python```, ```json```).
- Update `project_files/chats/README_chat_history_index.md` and ensure only one `⭐ **LATEST**` exists.
