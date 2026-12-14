"""status: KPIs against target, pass rate, retries, overturns, review level, human minutes."""
from . import autonomy


def fmt(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return "%g" % number


def render_status(store):
    factory = store.load_factory()
    state = store.load_state()
    review = factory["review"]
    lines = []

    lines.append("Line: %s (%s)" % (factory["name"], factory["work"]["frequency"]))

    lines.append("")
    lines.append("KPIs (today -> target):")
    current = state.get("kpi_current", {})
    for k in factory["target"]["kpis"]:
        if k["name"] in current:
            lines.append("  %s: %s -> %s (measured: %s)"
                         % (k["name"], fmt(k["today"]), fmt(k["target"]),
                            fmt(current[k["name"]])))
        else:
            lines.append("  %s: %s -> %s (not measured yet)"
                         % (k["name"], fmt(k["today"]), fmt(k["target"])))

    attempts = state.get("gate_attempts", 0)
    passes = state.get("gate_passes", 0)
    rate = (100.0 * passes / attempts) if attempts else 0.0
    runs = state.get("runs", 0)
    retries = state.get("retries", 0)
    lines.append("")
    lines.append("Runs: %d | gate pass rate: %.0f%% (%d/%d) | avg retries per run: %.1f"
                 % (runs, rate, passes, attempts, (retries / runs) if runs else 0.0))

    pct = autonomy.current_pct(state)
    levels = state.get("levels") or [100]
    idx = state.get("level_index", 0)
    to_next = autonomy.STREAK_TO_STEP_DOWN - state.get("streak", 0)
    if idx >= len(levels) - 1:
        nxt = "at your target level"
    else:
        nxt = "%d%% after %d more clean accepts" % (levels[idx + 1], to_next)
    lines.append("Review level: %d%% (streak %d; %s)" % (pct, state.get("streak", 0), nxt))
    lines.append("Accepted: %d | overturned: %d | rejected by you: %d"
                 % (state.get("accepted", 0), state.get("overturned", 0),
                    state.get("rejected_by_human", 0)))

    used = state.get("human_minutes", 0.0)
    weekly = review["minutes_per_day"] * 7
    lines.append("Human minutes used: %.0f of %.0f per week (%d min/day budget)"
                 % (used, weekly, review["minutes_per_day"]))

    pending = store.queue_list()
    lines.append("Queue: %d pending" % len(pending))

    if state.get("proposals"):
        lines.append("")
        lines.append("Rule proposals from your rejects:")
        for p in state["proposals"][-5:]:
            lines.append("  %s (%s): %s" % (p["ts"][:10], p.get("line", ""), p["reason"][:80]))
    return "\n".join(lines)
