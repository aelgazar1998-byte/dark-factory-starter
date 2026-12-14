# The ladder: 7 stages of working with AI

Our synthesis of Dan Shapiro's five levels (January 2026) and Steve Yegge's
eight levels, extended from coding to business work. The point of the ladder:
each stage breaks for a specific reason, and the fix - not more enthusiasm -
is what gets you to the next one. Each step up needs a better check, and
burns more context.

| Stage | You do | AI does | What breaks, so you move up | Fix this before moving up |
|---|---|---|---|---|
| 1 Chat | ask, copy, paste | answers | knows nothing about your work | give it your files, rules and examples, so you stop re-explaining from zero |
| 2 Chat + your context | give files, rules, examples | answers in your context | you still move every result by hand | hand the whole task to one agent with tools, instead of copying its output |
| 3 One agent | give a task, watch | uses tools, edits files, repeats until done | one task at a time, and you watch it | write the task sheet (tools/templates/TASK.md) so a queue of agents can run without you in the loop |
| 4 Many agents | open tasks, review everything | several jobs in parallel | your review is the bottleneck | replace your eyeballs with a mechanical check (a gate) that decides "done" |
| 5 A line (factory) | write the spec and the check, approve the end | worker > gate > judge > stop rule | you still start and approve every job | hidden tests, cost control and long-lived system care - the prerequisites of dark factories (tools/templates/LEAN_SETUP.md keeps the context cheap) |
| 6 Dark factory | write specs and scenarios, handle exceptions | spec in, checked result out, nobody reviews each piece | trust, cost, and long-lived systems are the open problems | nothing public documents stage 7 yet - treat it as direction, not advice |
| 7 A company of factories | direction, money, exceptions | one owner agent over CTO, CMO, CFO agents over many factories | not documented publicly yet | - |

## Facts behind the stages

- Shapiro: 90% of "AI-native" developers sit at his level 2; "almost everyone
  tops out" at his level 3 (our stage 4). The level 5 teams he knows number
  fewer than five people.
- StrongDM: 3 people, from July 2025; code not written and not reviewed by
  humans; scenarios kept outside the codebase. Their CTO's benchmark - at
  least $1,000 of tokens per engineer per day - is criticised as very
  expensive; it is also what stage 6 currently costs.
- Stage 7 picture: one owner, dozens of dark factories, 15 to 30 minutes a
  day. This is the direction, **not a documented case**. Closest found: a
  solo founder reporting about 45 minutes of review a day with one main
  agent (self-reported).

## A myth to kill at every stage

"Run more AI and it improves itself." Usually a myth: a longer unchecked run
compounds its own errors. A loop left alone gets worse, not better. It is
true only when something **outside** the model measures each change and can
reject it. Worked example (illustration, not a measurement): a step that is
95% right, run 20 times, is right end to end about 36% of the time. The
research agrees: without external feedback, self-correction can make answers
worse (Huang et al., ICLR 2024). The systems that do improve themselves have
a gate outside the loop - one reported system went from 20.0% to 50.0% on
SWE-bench with every change tested from outside (about two weeks per run,
sandboxed, with human oversight). That is why stage 6 is gated by
verification, not by more agents.

## Sources

- Dan Shapiro, "the five levels of AI-native software development" (January 2026).
- Steve Yegge, the eight levels of AI-assisted work ("revenge of the junior developer").
- StrongDM public write-ups of their 3-person, no-human-review engineering setup (2025-2026).
- Huang et al., "Large Language Models Cannot Self-Correct Reasoning Yet", ICLR 2024: https://arxiv.org/abs/2310.01798 (the abstract's wording is "at times gets worse" - quote it that way).
- "The Darwin Godel Machine" (SWE-bench 20.0% -> 50.0%): https://arxiv.org/abs/2505.22954
- This repo's own measured experiment: tools/experiment/RESULTS.md (three arms, 54 runs, list-price costs).
