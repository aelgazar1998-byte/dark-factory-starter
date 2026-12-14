"""Earned autonomy ladder and the red lines.

Review starts at 100%. After 20 pieces in a row that a human reviewed and
approved, review drops one level: 100 -> 50 -> 20 -> user's target. Pieces
the judge accepted on its own never count - only a human approve does.
One overturned piece moves review back a level. It never goes below 5%.
Money, publishing, sending, deleting and contracts always need a human;
no setting can turn that off.
"""

STREAK_TO_STEP_DOWN = 20
ABSOLUTE_FLOOR = 5


def build_levels(target_pct):
    """Ladder: 100, 50, 20, then the user's target.

    The target is the floor: levels below it are skipped, so a target of 100
    keeps review at 100 forever and a target of 50 stops the ladder at 50.
    """
    target = max(ABSOLUTE_FLOOR, min(100, int(target_pct)))
    seen = []
    for lv in sorted(set([100, 50, 20, target]), reverse=True):
        if lv >= target and lv not in seen:
            seen.append(lv)
    return seen


def current_pct(state):
    levels = state.get("levels") or [100]
    idx = min(state.get("level_index", 0), len(levels) - 1)
    return max(ABSOLUTE_FLOOR, levels[idx])


def on_accepted(state):
    """A piece the human reviewed and approved: streak up, maybe step down.

    Called only from Store.queue_resolve('approve') - a judge ACCEPT that was
    never seen by a human must not call this.
    """
    state["streak"] = state.get("streak", 0) + 1
    levels = state.get("levels") or [100]
    if state["streak"] >= STREAK_TO_STEP_DOWN and state.get("level_index", 0) < len(levels) - 1:
        state["level_index"] = state.get("level_index", 0) + 1
        state["streak"] = 0
    state["review_pct"] = current_pct(state)
    return state


def on_overturned(state):
    """One overturned piece moves review back a level (more human eyes)."""
    state["level_index"] = max(0, state.get("level_index", 0) - 1)
    state["streak"] = 0
    state["review_pct"] = current_pct(state)
    return state


def review_step(review_pct):
    """Deterministic sampling: review every Nth accepted piece."""
    pct = max(ABSOLUTE_FLOOR, min(100, review_pct))
    return max(1, round(100 / pct))


def needs_review(state, accepted_counter):
    """True when this accepted piece is sampled for human review.

    At 100% every piece is reviewed; at 20% every 5th; at 5% every 20th.
    """
    return accepted_counter % review_step(current_pct(state)) == 0


def is_red_line(categories):
    """True when the piece touches one of the five red lines."""
    for cat in categories or []:
        if str(cat).strip().lower() in RED_LINE_SET:
            return True
    return False


RED_LINE_SET = {c for c in ("money", "publish", "send", "delete", "contract")}
