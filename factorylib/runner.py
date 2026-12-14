"""The production line: worker -> gate -> (feedback retries) -> judge -> accept or queue."""
import json
import os
import re
import subprocess
import sys

from . import autonomy
from .gate import run_gate
from .store import now_iso, sha256_text

WORKER_TIMEOUT = 300
JUDGE_TIMEOUT = 120

VERDICT_RE = re.compile(r"\b(REJECT|ACCEPT)\b", re.IGNORECASE)


class RedLineError(Exception):
    pass


def resolve_cmd(cmd):
    """'PYTHON' stands in for the current interpreter, so configs stay portable."""
    return [sys.executable if tok == "PYTHON" else tok for tok in cmd]


def run_command(cmd, stdin_text, timeout, cwd=None):
    """No shell=True, ever. Returns (exit_code, stdout, stderr)."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"  # keep .pyc out of shared folders
    try:
        proc = subprocess.run(resolve_cmd(cmd), input=stdin_text.encode("utf-8"),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=timeout, cwd=cwd, shell=False, env=env)
        return (proc.returncode,
                proc.stdout.decode("utf-8", "replace"),
                proc.stderr.decode("utf-8", "replace"))
    except subprocess.TimeoutExpired:
        return (124, "", "timed out after %ss" % timeout)
    except OSError as exc:
        return (127, "", "could not run command: %s" % exc)


def load_checks(path):
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_verdict(judge_out):
    match = VERDICT_RE.search(judge_out or "")
    if not match:
        return "REJECT", "unclear verdict from judge - treated as REJECT"
    return match.group(1).upper(), judge_out.strip()[:300]


def _read_small(path):
    """brief.md / acceptance.md text, or '' when the factory has none."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def build_prompt(brief, acceptance, source, previous_piece=None, errors=None):
    """What the worker receives: brief.md, then acceptance.md, then the input
    last. On a retry the previous piece and the exact gate errors come too -
    still before the input, so the input always stays the last thing."""
    parts = [p for p in (brief, acceptance) if p]
    if errors or previous_piece is not None:
        parts.append("FEEDBACK: your previous piece failed the gate. "
                     "Fix exactly these problems:\n- " + "\n- ".join(errors or []))
    if previous_piece is not None:
        parts.append("Your previous piece:\n" + previous_piece)
    parts.append(source)
    return "\n\n".join(parts)


def line_documents(store, line):
    """(brief, acceptance) from the folder the line's checks.json lives in."""
    checks_rel = line.get("checks") or ""
    if not checks_rel:
        return "", ""
    line_dir = os.path.dirname(os.path.join(store.dir, checks_rel))
    return (_read_small(os.path.join(line_dir, "brief.md")),
            _read_small(os.path.join(line_dir, "acceptance.md")))


def run_line(store, line_name, source, out=None, categories=None):
    """Produce one piece. Returns a result dict; every step is logged."""
    out = out or (lambda s: print(s))
    factory = store.load_factory()

    if factory.get("red_lines_disabled"):
        raise RedLineError("red lines cannot be disabled - run refused")

    if line_name not in factory.get("lines", {}):
        raise SystemExit("unknown line: %s (have: %s)"
                         % (line_name, ", ".join(factory.get("lines", {})) or "none"))

    line = factory["lines"][line_name]
    categories = list(categories if categories is not None else line.get("categories", []))
    red_line = autonomy.is_red_line(categories)
    max_tries = line.get("max_tries", factory.get("stop_rule", {}).get("max_tries", 3))
    checks = load_checks(os.path.join(store.dir, line["checks"])) if line.get("checks") else {}
    quality = factory.get("quality", {})
    brief, acceptance = line_documents(store, line)

    state = store.load_state()
    state["runs"] = state.get("runs", 0) + 1
    attempts = 0
    gate_ok = False
    piece = ""
    gate_errors = []

    while attempts < max_tries and not gate_ok:
        attempts += 1
        prompt = build_prompt(brief, acceptance, source,
                              previous_piece=piece or None, errors=gate_errors)
        code, worker_out, worker_err = run_command(
            line["worker_command"], prompt, WORKER_TIMEOUT, cwd=store.dir)
        piece = worker_out.strip()
        store.log("worker", line=line_name, exit_code=code,
                  sha=sha256_text(piece), note="attempt %d/%d" % (attempts, max_tries))
        if code != 0:
            gate_ok = False
            gate_errors = ["worker exited with code %d: %s" % (code, worker_err.strip()[:300])]
            continue
        gate_ok, gate_errors = run_gate(checks, piece, source, run_command)
        store.log("gate", line=line_name, exit_code=(0 if gate_ok else 1),
                  sha=sha256_text(piece),
                  note="pass" if gate_ok else "; ".join(gate_errors)[:300])
        state["gate_attempts"] = state.get("gate_attempts", 0) + 1

    result = {"line": line_name, "attempts": attempts, "piece": piece,
              "sha256": sha256_text(piece), "categories": categories}

    if not gate_ok:
        state["retries"] = state.get("retries", 0) + (attempts - 1)
        store.save_state(state)
        item = store.queue_add({
            "line": line_name, "type": "gate",
            "task": factory["work"]["first_task"],
            "piece": piece, "sha256": result["sha256"],
            "gate_errors": gate_errors, "categories": categories,
            "note": "gate failed after %d tries (stop rule)" % attempts,
        })
        out("GATE FAILED after %d tries. Queued for you: %s" % (attempts, item["id"]))
        for err in gate_errors:
            out("  - %s" % err)
        result["status"] = "queued"
        result["queue_id"] = item["id"]
        return result

    state["gate_passes"] = state.get("gate_passes", 0) + 1
    state["retries"] = state.get("retries", 0) + (attempts - 1)

    judge_payload = json.dumps({
        "work": piece,
        "source": source,
        "acceptance_rules": {
            "accepted": quality.get("accepted", []),
            "rejected": quality.get("rejected", []),
            "excellent": quality.get("excellent", []),
        },
    }, ensure_ascii=False)
    jcode, jout, jerr = run_command(line["judge_command"], judge_payload, JUDGE_TIMEOUT, cwd=store.dir)
    verdict, reason = parse_verdict(jout if jcode == 0 else (jerr or jout))
    store.log("judge", line=line_name, exit_code=jcode, sha=sha256_text(piece),
              note="%s: %s" % (verdict, reason[:200]))

    review = factory["review"]
    sampled = autonomy.needs_review(state, state["runs"])
    item = None

    if red_line:
        item = store.queue_add({
            "line": line_name, "type": "redline", "verdict": verdict,
            "task": factory["work"]["first_task"], "piece": piece,
            "sha256": result["sha256"], "categories": categories,
            "note": "red line (%s): always needs a human, judge verdict not applied"
                    % ", ".join(categories),
        })
        out("RED LINE (%s). Queued for you: %s" % (", ".join(categories), item["id"]))
    elif verdict == "ACCEPT" and not sampled:
        state["accepted"] = state.get("accepted", 0) + 1
        # The streak only moves when a HUMAN reviews and approves
        # (Store.queue_resolve 'approve'). A judge ACCEPT alone earns nothing.
        out_dir = os.path.join(store.dir, "lines", line_name, "out")
        os.makedirs(out_dir, exist_ok=True)
        fname = now_iso().replace(":", "") + ".md"
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            f.write(piece + "\n")
        out("ACCEPTED (judge, review %d%%). Saved to lines/%s/out/%s"
            % (state["review_pct"], line_name, fname))
        result["status"] = "accepted"
    else:
        item = store.queue_add({
            "line": line_name,
            "type": "review" if verdict == "ACCEPT" else "reject",
            "verdict": verdict, "task": factory["work"]["first_task"],
            "piece": piece, "sha256": result["sha256"],
            "categories": categories,
            "note": ("judge accepted; sampled for review at %d%%" % state["review_pct"])
                    if verdict == "ACCEPT" else ("judge rejected: %s" % reason),
        })
        out("%s. Queued for you: %s" % ("JUDGE ACCEPTED - review" if verdict == "ACCEPT"
                                        else "JUDGE REJECTED", item["id"]))
        out("  %s" % reason[:200])

    store.save_state(state)
    if item:
        result["status"] = "queued"
        result["queue_id"] = item["id"]
    return result
