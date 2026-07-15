# `rechat` command — quick reference

Use this file as the canonical instructions for the `rechat` command used to normalize an existing chat transcript into the project's chat-history TEMPLATE format and register it in the chat index.

- Perform `$PROJECT_DIR/et` (or `$PROJECT_DIR/et-session`) to get duration (start, end, length), make sure start time matched the most recent chat's end-time (i.e., looking for the last chat-file's prefix and marking `$PROJECT_DIR/st -f "<date> <time>"` or `$PROJECT_DIR/st-session -f "<date> <time>"`)
- Add a metadata block at top of the file
- Add thread block and its metadata before 'User:' marker
- Replace 'User:' marker with 'User Questions'
- Replace 'Github copilot:' marker with 'Assistant Response'
- Use MD ast parser if you must to ensure all code fencings (python, shell, json etc..) are properly marked up
- Rename the file with prefix `<end_date>_<end_time>_<name>.md` as prescribed in the chat-history's SKILL

> Notes
> - The command should preserve the verbatim transcript content while making the structural/formatting changes above.
> - If automating, run validation with `$PROJECT_DIR/scripts/session_duration.py` (or `$PROJECT_DIR/et` / `$PROJECT_DIR/et-session`) before committing to ensure header times/duration are correct.
