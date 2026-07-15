---
name: chat-history
description: Guidance and rules for recording, formatting, and committing project chat history files used by contributors and agents.
---

# Chat History Skill

## Purpose
Provide authoritative guidance for creating, formatting, and committing chat-history files in this repository so that sessions are preserved consistently and discoverably.

## Actions
At the start of the session, create a Markdown file using this naming format:
<current_date_time>_<session_name>.md
in the `project_files/chats/` directory.

- Use format: YYYYMMDD_HHMMSS (using `date +%Y%m%d_%H%M%S`)
- Replace spaces in session_name with underscores
- Save all chat messages into this file

For each message, append:

## User
<message>

## Assistant
<response>
