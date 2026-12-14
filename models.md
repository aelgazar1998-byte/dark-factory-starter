# models.md - worker and judge commands per CLI

The worker and the judge are just commands. The worker gets the task on
stdin and prints the piece to stdout. The judge gets a JSON document on
stdin (`{"work": ..., "source": ..., "acceptance_rules": ...}`) and must
print ACCEPT or REJECT plus one line of reason. The judge never sees the
worker's earlier tries, the gate errors or the worker's notes.

- **Verified flags** are from `--help` on the versions installed on the
  machine this repo was written on (Claude Code 2.1.275, Ollama 0.32.9).
- **"check your version"** = we could not verify here; run `<tool> --help`
  and adapt before you rely on it.
- **No flag below skips permissions.** For safety flags like Claude Code's
  `--dangerously-skip-permissions`: do not use them with a line that runs
  unattended. The line needs no tools at all - only stdin/stdout - so no
  bypass flag is ever needed here.
- Pick **different models for worker and judge** when you can, so they do
  not share blind spots.

The line sends the worker its whole task on stdin: `brief.md` first, then
`acceptance.md` (the acceptance rules for this line), then the input - the
input is always the last thing. The worker therefore sees the standard it
is produced against; nothing about the task needs to travel in the
command. On a retry the worker's previous piece and the exact gate errors
for that piece come too, still before the input. What the worker never
sees: the judge's JSON payload, other pieces, other inputs, and other
pieces' gate errors.

## Claude Code (verified: 2.1.275)

A coding CLI loads tools and integrations by default; for the line, switch
that off. Both flags below are verified in `claude --help` (2.1.275):
`--tools ""` disables every built-in tool, and `--strict-mcp-config` loads
no MCP servers (no `--mcp-config` is given). That is both safer - the
command cannot read or run anything - and cheaper: `tools/experiment/RESULTS.md`
measured the cost difference between a full and a lean setup as mostly the
~127k-token startup context write that the extra integrations inflate.

Worker - prompt comes from stdin when no prompt argument is given:

```
claude -p --tools "" --strict-mcp-config --model claude-sonnet-5-5 --append-system-prompt "You are the worker. Read the task from the user message, follow lines/<name>/brief.md exactly, print only the finished piece."
```

Judge - the JSON payload arrives on stdin, so the instruction lives in the
system prompt:

```
claude -p --tools "" --strict-mcp-config --model claude-opus-5-5 --append-system-prompt "You are a strict judge. The user message is JSON with 'work', 'source' and 'acceptance_rules'. Apply every rule literally. Check every claim against 'source'. If you cannot verify a rule, answer REJECT and name the rule. Reply with ACCEPT or REJECT plus one line of reason. Unclear = REJECT."
```

Notes (verified in `claude --help`):
- `-p` / `--print` - non-interactive: print the answer and exit.
- `--model` takes an id or an alias (e.g. `sonnet`, `haiku`, `opus`).
- `--append-system-prompt` appends to the default system prompt; use
  `--system-prompt` to replace it. Both accept the text directly.
- `--tools ""` - an empty tool list, so nothing built-in can be used;
  `--strict-mcp-config` - only the MCP servers from `--mcp-config` load,
  and none is given here. Without these two flags your worker and judge
  could read files and run commands by default.

## Ollama (local model, verified: 0.32.9)

Worker - with no PROMPT argument, `ollama run` reads the prompt from stdin:

```
ollama run llama3.2:3b
```

(The line already composes the whole task on stdin - brief, acceptance
rules, input - so the plain `run` command works as the worker. Bake a
SYSTEM in only when the instruction never changes, like the judge's
below.) Check your version for the flag that turns tools off.

Judge - bake the judge role into a custom model with a Modelfile, so the
stdin JSON arrives as the only prompt:

```
Modelfile:
  FROM llama3.2:3b
  SYSTEM """You are a strict judge. The prompt is JSON with 'work', 'source' and 'acceptance_rules'. Apply every rule literally. Check every claim against 'source'. If you cannot verify a rule, answer REJECT and name the rule. Reply with ACCEPT or REJECT plus one line of reason. Unclear = REJECT."""

ollama create my-judge -f Modelfile
```

Then in the interview, the judge command is just:

```
ollama run my-judge
```

Notes (verified in `ollama run --help` / `ollama create --help`):
- `ollama run MODEL [PROMPT]` - without PROMPT, piped stdin becomes the
  prompt (that is what the line relies on).
- `--think false` hides reasoning chains on thinking models if they pollute
  the piece; `--hidethinking` also exists. `--format json` is available but
  NOT needed here - the runner greps for ACCEPT/REJECT in plain text.

## Codex CLI (check your version)

Verified flags were not available on this machine - run `codex --help` and
check the exact names before using. Commonly documented shape (unverified
here):

```
worker: codex exec --model gpt-5.1-codex -           # '-' reads the prompt from stdin
judge:  codex exec --model gpt-5.1-codex --sandbox read-only -   # instruction via a wrapper that prefixes the JSON with the judge rules
```

- Codex has no system-prompt flag equivalent to Claude's in current docs;
  if yours cannot prepend instructions, wrap it: a 5-line script that
  prints the judge instruction and then `cat`s stdin into `codex exec -`.
- Check `codex exec --help` for the stdin (`-`) and sandbox flags. Use the
  most restrictive sandbox - the judge only reads and prints. And check
  your version for the flag that turns tools off.

## Gemini CLI (check your version)

Verified flags were not available on this machine - run `gemini --help`.
Commonly documented shape (unverified here):

```
worker: gemini -m gemini-2.5-flash -p   # non-interactive; the line pipes the task to stdin
judge:  gemini -m gemini-2.5-pro -p     # same, with the payload on stdin
```

- Check the model flag (`-m` / `--model`) and the prompt flag (`-p` /
  `--prompt`) in your version, and whether piped stdin is read as the
  prompt - the task arrives on stdin, never as a command argument. If your
  version cannot prepend instructions, use the same 5-line wrapper trick
  as Codex. And check your version for the flag that turns tools off.

## After you pick commands

Put them in the interview exactly as single commands (quote arguments:
`claude -p --model "claude-sonnet-5-5"`). The line runs them with the task
on stdin, no shell, a 300 s worker / 120 s judge timeout, and greps the
output for ACCEPT or REJECT. Test each command by hand first:

```
echo "write a 3-line report about coffee" | claude -p --model haiku
echo '{"work":"2+2=5","source":"2+2=4","acceptance_rules":{"accepted":["Arithmetic is correct"]}}' | claude -p --model haiku
```

The second one must come back REJECT: the claim contradicts 'source', and a
judge that accepts it would accept anything.
