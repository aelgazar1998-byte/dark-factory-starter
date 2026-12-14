# LEAN_SETUP - 10 points to cut an agent's startup context

Everything an agent loads before reading your first word is charged on every
call of the session, and it is usually the biggest single cost item. Measure
the floor first: start a session, send only `reply ok`, and read the input
token count of that one call (or run `bill_report.py` before and after each
change). Change one point at a time so you know what each was worth.

1. **Turn off tool integrations (MCP servers) you are not using today.**
   Check: run the `reply ok` test - the input count drops by the size of the
   tool schemas. Undo: re-enable the servers you removed, one line each.

2. **Turn off skills / plugins / slash-command packs not needed for this job.**
   Check: their names no longer appear in the session's available-commands
   list, and the startup count drops. Undo: re-enable the packs the same way
   you disabled them.

3. **Turn off automatic memory / auto-loaded notes.**
   Check: the session shows no memory or notes block at start; startup count
   drops. Undo: turn memory back on; it will rebuild from the same store.

4. **Shorten the project rules file (CLAUDE.md, AGENTS.md, system prompt).**
   Keep only rules that change behaviour for this job.
   Check: `wc -c` the file - aim for a page, not a book; startup count drops.
   Undo: restore the full file from your backup copy.

5. **Turn off hooks / startup scripts / preloaded prompts.**
   Check: run with hooks disabled - startup count drops by what they injected.
   Undo: re-enable hooks in the settings file you edited.

6. **Start in an empty working directory.**
   A folder holding only the files this task needs, so nothing auto-scans a
   big tree. Check: `ls` shows only task files. Undo: run in the original
   folder again.

7. **Start a fresh session; do not resume an old one.**
   Resumed history is re-read and re-priced. Check: the transcript is empty
   before your first word; the `reply ok` input count is small. Undo: reopen
   the old session when you actually need its context.

8. **Do not paste transcripts, logs or whole documents into the prompt.**
   Paste only the lines you checked yourself. Check: the prompt's `wc -c` is
   small; one call's input count matches it roughly (chars/4). Undo: put the
   material back in an attached file the tool reads from disk.

9. **One task per session; end it when the check passes.**
   Leftover context from task A is dead weight in task B. Check: the session
   transcript covers one task only. Undo: none needed - open a new session
   for the next task.

10. **Re-measure the floor after all ten.**
    Check: the `reply ok` input count is close to the bare minimum for the
    tool (compare with a fresh profile or the vendor's documented minimum).
    Undo: nothing to undo - this is the measurement that proves the others.
