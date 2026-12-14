#!/usr/bin/env python3
"""Deterministic example judge (no AI, no network).

Reads the judge payload on stdin: {"work": ..., "source": ..., "acceptance_rules": ...}
and must print ACCEPT or REJECT plus one line of reason. A real judge is
your LLM command from models.md (factorylib/runner.py greps the verdict).
This one accepts any non-empty piece, so the example always reaches the
review queue - where the human decides, at 100% review.
"""
import json
import sys

data = json.load(sys.stdin)
work = (data.get("work") or "").strip()
if not work:
    print("REJECT - the piece is empty.")
else:
    rules = data.get("acceptance_rules", {})
    print("ACCEPT - piece is %d chars; the gate already checked the mechanical "
          "rules; %d accepted rules remain for the human reviewer."
          % (len(work), len(rules.get("accepted", []))))
