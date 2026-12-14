"""Persistent state: factory.json (config), state.json (runtime), log.jsonl, queue."""
import hashlib
import json
import os
from datetime import datetime, timezone


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def slugify(name):
    out = []
    for ch in name.strip().lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in " -_":
            out.append("-")
    slug = "".join(out)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-") or "line"


# The five red lines. Hard-coded, always human, no setting can turn them off.
RED_LINE_CATEGORIES = ("money", "publish", "send", "delete", "contract")


class Store:
    """Owns the factory directory: config, runtime state, queue, log."""

    def __init__(self, directory):
        self.dir = os.path.abspath(directory)
        self.factory_path = os.path.join(self.dir, "factory.json")
        self.state_path = os.path.join(self.dir, "state.json")
        self.log_path = os.path.join(self.dir, "log.jsonl")
        self.queue_dir = os.path.join(self.dir, "queue")

    # -- config ------------------------------------------------------------
    def load_factory(self):
        with open(self.factory_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_factory(self, config):
        with open(self.factory_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
            f.write("\n")

    # -- runtime state -----------------------------------------------------
    def default_state(self):
        return {
            "created": now_iso(),
            "review_pct": 100,
            "level_index": 0,
            "streak": 0,
            "accepted": 0,
            "overturned": 0,
            "rejected_by_human": 0,
            "gate_attempts": 0,
            "gate_passes": 0,
            "retries": 0,
            "runs": 0,
            "human_minutes": 0.0,
            "kpi_current": {},
            "proposals": [],
            "next_id": 1,
        }

    def load_state(self):
        if not os.path.exists(self.state_path):
            return self.default_state()
        with open(self.state_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_state(self, state):
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, self.state_path)

    # -- log ---------------------------------------------------------------
    def log(self, step, line="", exit_code=None, sha="", note="", **extra):
        entry = {"ts": now_iso(), "step": step, "line": line,
                 "exit_code": exit_code, "sha256": sha, "note": note}
        entry.update(extra)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    # -- queue (one JSON file per pending piece) ---------------------------
    def queue_add(self, item):
        os.makedirs(self.queue_dir, exist_ok=True)
        state = self.load_state()
        item_id = "q%04d" % state["next_id"]
        state["next_id"] += 1
        item["id"] = item_id
        item["queued_at"] = now_iso()
        item.setdefault("status", "pending")
        path = os.path.join(self.queue_dir, item_id + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(item, f, indent=2, ensure_ascii=False)
            f.write("\n")
        self.save_state(state)
        self.log("queue_add", line=item.get("line", ""), note=item_id)
        return item

    def queue_list(self):
        if not os.path.isdir(self.queue_dir):
            return []
        items = []
        for name in sorted(os.listdir(self.queue_dir)):
            if not name.endswith(".json"):
                continue
            with open(os.path.join(self.queue_dir, name), "r", encoding="utf-8") as f:
                items.append(json.load(f))
        return items

    def queue_get(self, item_id):
        for item in self.queue_list():
            if item["id"] == item_id:
                return item
        return None

    def queue_resolve(self, item_id, resolution, reason=""):
        """Remove a pending item and apply its consequence (accept/overturn/reject)."""
        from . import autonomy
        path = os.path.join(self.queue_dir, item_id + ".json")
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            item = json.load(f)
        os.remove(path)
        state = self.load_state()
        minutes = self.load_factory().get("review", {}).get("minutes_per_review", 0)
        state["human_minutes"] += minutes
        if resolution == "approve":
            state["accepted"] += 1
            state = autonomy.on_accepted(state)
        elif resolution == "overturn":
            state["overturned"] += 1
            state = autonomy.on_overturned(state)
        elif resolution == "reject":
            state["rejected_by_human"] += 1
        if reason:
            state["proposals"].append({
                "ts": now_iso(), "line": item.get("line", ""),
                "item": item_id, "reason": reason,
            })
        self.save_state(state)
        self.log("queue_" + resolution, line=item.get("line", ""),
                 note=(item_id + (": " + reason if reason else "")))
        return item
