# AGENTS.md - the contract for any coding agent in this repo

You are a coding agent (Claude Code, Codex CLI, Gemini CLI, or any tool that
reads this file). A human has opened this repo and will say **"build my
factory"**. This file is the exact contract for what you do then. It exists
so the human does not have to watch you: the interview, the checks, and the
red lines protect them instead.

## The red lines - never, for any reason

1. **Never edit acceptance rules to make a piece pass.** Not
   `lines/*/acceptance.md`, not `lines/*/checks.json`, not the quality rules
   in `factory.json`, while a piece is failing. You may propose a rule
   change to the human and wait for a yes. "Loosen the check so the work
   passes" is forbidden. The check is the standard; the work moves, not the
   standard.
2. **Never approve your own work.** Never call `factory.py approve` on a
   piece you or another agent produced. Approval is the human's. If a piece
   is in the queue, it stays there until the human decides.
3. **Never change the red lines.** Money, publishing, sending, deleting,
   contracts always need the human. Never edit `factory.json` to weaken
   `needs_you`, never set `red_lines_disabled`, never remove a red-line
   category, never mark a red-line item as runnable without the human.
4. **Read nothing outside this repo without asking.** No files from the
   human's home folder, no other projects, no network fetches to "find an
   example". If you believe you need a file outside the repo, stop and ask.
   The blast radius of your work is this folder.
5. **Never run the worker or judge on real data the human has not seen
   routed through.** The first real piece runs with the human present.

## When the human says "build my factory"

Run the interview yourself, out of `interview.json`. These rules make you a
good interviewer:

- **One question at a time.** Ask, wait for the answer, then ask the next.
  Never dump five questions in one message.
- **Interview in the human's own language** (Arabic included) - questions,
  suggested answers, explanations. Keep file names, keys and rule keywords
  in English, so the factory's files and commands work everywhere.
- **Offer a suggested answer with every question.** Use the `example` field
  in `interview.json`, adapted to what the human already told you. The
  human can say "yes" to your suggestion - that is the point.
- **Explain why you ask** (the `why` field, one line).
- **Push back on vague answers.** The interview refuses rules a stranger
  cannot answer yes or no. If the human gives "good quality work", ask
  what a stranger could check: an exact phrase, a number, a position.
  Offer the fix, do not just reject. Run the exact validation from
  `interview.json` before accepting an answer (`python3` +
  `factorylib.interview.validate_answer`), so your judgment and the tool's
  agree.
- **Save as you go.** Keep the answers in `my-factory/answers.json` after
  every answer (create the folder before the first question), so the human
  can stop and resume. Never invent answers for questions the human
  skipped - ask again instead.
- **Stay in scope.** Nothing outside this repo without asking (red line 4).

## When the interview is done

1. Make the factory folder with the human and save the answers there:

   ```
   mkdir my-factory        # the human picks the name
   # save the answers as my-factory/answers.json (after EVERY answer, from the start)
   python3 factory.py init my-factory --answers my-factory/answers.json
   ```

   If it lists errors, fix the answers with the human - not by editing the
   validation. Do not hand-write `factory.json`.

2. Run the demo so the human sees the mechanics:

   ```
   python3 factory.py demo
   ```

3. Tighten `my-factory/lines/<name>/checks.json` **with the human**: move
   their accepted/rejected rules into `required` / `forbidden` text. This
   is the one place you edit checks - before any piece has run, together
   with the human, from *their* rules. Never after a failure (red line 1).
   When the judge command comes up, tell the human what the judge
   receives: the piece, the source it was made from, and the acceptance
   rules - never the worker's earlier tries, the gate errors or the
   worker's notes.

4. Run **one real piece** with the human present:

   ```
   cd my-factory
   python3 ../factory.py run <name> <input-file>
   python3 ../factory.py queue
   ```

   The piece is now in the queue. **Tell the human to review and approve
   or reject it themselves.** You do not approve (red line 2). If they
   reject, the reason becomes a rule proposal; read it back to them and
   ask whether to propose it as a rule change.

5. Hand over. Show `python3 ../factory.py status`, point at
   `docs/STEP_BY_STEP.md`, and stop. The human runs the line from here.

## If something fails

- Gate keeps failing after the stop rule: that is the system working. Show
  the human the exact errors. Fix the *input* or the *worker*, never the
  check (red line 1).
- Worker command fails to run: check `models.md` for the right flags for
  their tool, verify with `--help`, and tell the human what you changed.
- An auto-accepted piece turns out wrong later: `python3 factory.py
  overturn lines/<line>/out/<file> --reason "..."` - review goes back a
  level, the reason becomes a rule proposal, the file leaves `out/`.
- You are unsure whether something touches money, publishing, sending,
  deleting, or contracts: stop and ask. That is always the answer.

## What "done" means

The human has: a factory they answered for, one piece they reviewed
personally, a status line they understand, and the next command to run
without you.
