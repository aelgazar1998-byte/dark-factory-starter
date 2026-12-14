"""The interview engine: asks one question at a time, validates, saves, resumes."""
import json
import os
import shlex
import sys

STATE_FILE = ".interview-state.json"

# Words a stranger cannot turn into a yes/no answer.
VAGUE_WORDS = [
    "professional", "good", "nice", "engaging", "high quality", "quality",
    "clean", "better", "best", "appropriate", "interesting", "polished",
    "compelling", "appealing", "attractive", "creative", "effective",
    "great", "awesome", "impressive", "user-friendly", "well written",
    "well-written", "beautiful", "modern", "decent", "solid", "optimal",
]

# Things that make a rule checkable without context.
CONCRETE_MARKERS = [
    "contains", "does not contain", "no more than", "at least", "exactly",
    "starts with", "ends with", "begins with", "under", "over", "between",
    "present", "absent", "missing", "appears in", "shorter than",
    "longer than", "every number", "first sentence", "last sentence",
    "first word", "last word", "per 100", "each", "less than", "more than",
    # concrete nouns the rule can be about
    "number", "word", "phrase", "sentence", "header", "title", "link",
    "date", "name", "spelling", "grammar", "letter", "section", "source",
    "line ", "list", "table", "column", "row",
]


def load_questions(interview_path):
    with open(interview_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    questions = []
    for section in data["sections"]:
        for q in section["questions"]:
            q = dict(q)
            q.setdefault("section", section["id"])
            for key in ("id", "section", "question", "why", "example", "validation"):
                if key not in q:
                    raise ValueError("question %s missing field: %s" % (q.get("id"), key))
            questions.append(q)
    return questions


# --------------------------------------------------------------------------
# validation
# --------------------------------------------------------------------------

def validate_rule(rule):
    """A quality rule must be answerable yes or no by a stranger."""
    low = rule.lower()
    for word in VAGUE_WORDS:
        if word in low:
            return False, ("The rule uses %r, which is vague: a stranger cannot answer "
                           "yes or no. Fix it by naming something checkable - an exact "
                           "phrase to look for, a number, or a position "
                           "(first sentence, last line)." % word)
    has_marker = any(m in low for m in CONCRETE_MARKERS)
    has_digit = any(ch.isdigit() for ch in rule)
    if not has_marker and not has_digit:
        return False, ("This rule has nothing a stranger can check. Fix it by adding "
                       "a number, an exact phrase, or a position (first sentence, "
                       "last line), e.g. 'Contains the exact phrase Summary: at the start'.")
    return True, ""


def validate_answer(validation, raw):
    """Returns (ok, cleaned_value_or_None, error_or_empty)."""
    vtype = validation.get("type")

    if vtype == "text":
        text = raw.strip()
        if len(text) < validation.get("min_length", 1):
            return False, None, "Please give at least %d characters." % validation.get("min_length", 1)
        return True, text, ""

    if vtype == "list":
        items = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if len(items) < validation.get("min_items", 1):
            return False, None, "Need at least %d items, one per line." % validation.get("min_items", 1)
        if len(items) > validation.get("max_items", 999):
            return False, None, "At most %d items." % validation.get("max_items", 999)
        item_spec = validation.get("item", {"type": "text", "min_length": 1})
        cleaned = []
        for item in items:
            ok, val, err = validate_answer(item_spec, item)
            if not ok:
                return False, None, "Item %r: %s" % (item[:60], err)
            cleaned.append(val)
        return True, cleaned, ""

    if vtype == "paths":
        ok, val, err = validate_answer({"type": "list", "min_items": validation.get("min_items", 1),
                                        "max_items": validation.get("max_items", 999),
                                        "item": {"type": "text", "min_length": 1}}, raw)
        return ok, val, err

    if vtype == "choice":
        text = raw.strip()
        options = validation.get("options", [])
        match = next((o for o in options if o.lower() == text.lower()), None)
        if match:
            return True, match, ""
        if validation.get("allow_other") and text:
            return True, text, ""
        return False, None, "Choose one of: %s." % ", ".join(options)

    if vtype == "number":
        text = raw.strip().replace(",", "")
        try:
            value = float(text)
        except ValueError:
            return False, None, "Please enter a number."
        if validation.get("integer") and value != int(value):
            return False, None, "Please enter a whole number."
        if "min" in validation and value < validation["min"]:
            return False, None, "Must be at least %s." % validation["min"]
        if "max" in validation and value > validation["max"]:
            return False, None, "Must be at most %s." % validation["max"]
        return True, (int(value) if validation.get("integer") else value), ""

    if vtype == "command":
        text = raw.strip()
        if not text:
            return False, None, "The command cannot be empty."
        try:
            parts = json.loads(text)
            if not isinstance(parts, list) or not all(isinstance(p, str) for p in parts):
                raise ValueError
        except ValueError:
            try:
                parts = shlex.split(text)
            except ValueError:
                return False, None, "Could not parse the command (unbalanced quote?)."
        if not parts or not parts[0]:
            return False, None, "The command needs at least a program name."
        return True, parts, ""

    if vtype == "kpis":
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if len(lines) < validation.get("min_items", 1):
            return False, None, "Need at least %d KPIs, one per line." % validation.get("min_items", 1)
        if len(lines) > validation.get("max_items", 3):
            return False, None, "At most %d KPIs." % validation.get("max_items", 3)
        kpis = []
        for ln in lines:
            parts = [p.strip() for p in ln.split("|")]
            if len(parts) != 3:
                return False, None, ("Each KPI needs exactly 3 parts separated by '|': "
                                     "name | today | target. Got: %r" % ln[:60])
            name = parts[0]
            if not name:
                return False, None, "The KPI name cannot be empty."
            nums = []
            for p in parts[1:]:
                try:
                    nums.append(float(p))
                except ValueError:
                    return False, None, "KPI %r: today and target must be numbers, got %r." % (name, p)
            kpis.append({"name": name, "today": nums[0], "target": nums[1]})
        return True, kpis, ""

    if vtype == "rules":
        count = validation.get("count", 3)
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if len(lines) != count:
            return False, None, "Need exactly %d rules, one per line (got %d)." % (count, len(lines))
        cleaned = []
        for rule in lines:
            ok, err = validate_rule(rule)
            if not ok:
                return False, None, "Rule %r: %s" % (rule[:60], err)
            cleaned.append(rule)
        return True, cleaned, ""

    return False, None, "Unknown validation type: %s" % vtype


def validate_answer_map(answers, questions):
    """Validate an id -> answer map (from --answers FILE) exactly like the interview.

    Strings go through the same validate_answer as typed answers; already
    structured values (lists, dicts, numbers) are kept as-is. Returns
    (cleaned, errors): cleaned maps every question id to its value, errors is
    a list of "question id: problem" strings (empty when all good).
    """
    known = {q["id"] for q in questions}
    errors = []
    for key in sorted(k for k in answers if k not in known):
        errors.append("%s: not a question in interview.json" % key)
    cleaned = {}
    for q in questions:
        if q["id"] not in answers:
            errors.append("%s: missing answer" % q["id"])
            continue
        value = answers[q["id"]]
        if isinstance(value, str):
            ok, value, err = validate_answer(q["validation"], value)
            if not ok:
                errors.append("%s: %s" % (q["id"], err))
                continue
        cleaned[q["id"]] = value
    return cleaned, errors


# --------------------------------------------------------------------------
# time fit
# --------------------------------------------------------------------------

def time_fit(minutes_per_day, minutes_per_review, pieces_per_week, review_pct):
    """Human minutes needed per week at this review share."""
    available = float(minutes_per_day) * 7
    needed = float(pieces_per_week) * (float(review_pct) / 100.0) * float(minutes_per_review)
    return available, needed


def fit_proposal(minutes_per_day, minutes_per_review, pieces_per_week, review_target_pct):
    """Numbers that fit inside the weekly budget, keeping quality levers honest."""
    available = float(minutes_per_day) * 7
    needed_target = (float(pieces_per_week) * (float(review_target_pct) / 100.0)
                     * float(minutes_per_review))
    if needed_target <= available:
        return None
    mpr = float(minutes_per_review)
    ppw = float(pieces_per_week)
    fit_pct = int(available * 100 // (ppw * mpr))
    if fit_pct >= 5:
        return {"fix": "review_pct", "review_pct": fit_pct,
                "pieces_per_week": int(ppw),
                "minutes_per_review": int(mpr)}
    fit_pieces = int(available // (0.05 * mpr))
    return {"fix": "pieces", "review_pct": 5,
            "pieces_per_week": max(1, fit_pieces),
            "minutes_per_review": int(mpr)}


# --------------------------------------------------------------------------
# the engine
# --------------------------------------------------------------------------

class Interview:
    def __init__(self, interview_path, out=None, input_fn=None):
        self.questions = load_questions(interview_path)
        self.out = out or (lambda s: print(s))
        self.input_fn = input_fn or input

    def state_path(self, target_dir):
        return os.path.join(target_dir, STATE_FILE)

    def load_state(self, target_dir):
        path = self.state_path(target_dir)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"answers": {}, "done": []}

    def save_state(self, target_dir, state):
        with open(self.state_path(target_dir), "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
            f.write("\n")

    def read_raw(self, validation):
        """Scalars take one line; list-style answers take lines until an empty line."""
        if validation.get("type") not in ("list", "paths", "kpis", "rules"):
            return self.input_fn("> ")
        collected = []
        while True:
            line = self.input_fn("> ")
            if line.strip() == "" and collected:
                break
            if line.strip() == "" and not collected:
                self.out("  (one per line, empty line to finish)")
                continue
            collected.append(line)
        return "\n".join(collected)

    def ask_one(self, q):
        self.out("")
        self.out("[%s] %s" % (q["section"], q["question"]))
        self.out("Why we ask: %s" % q["why"])
        self.out("Example: %s" % q["example"])
        while True:
            try:
                raw = self.read_raw(q["validation"])
            except (EOFError, KeyboardInterrupt):
                raise
            ok, value, err = validate_answer(q["validation"], raw)
            if ok:
                return value
            self.out("  ! %s" % err)
            self.out("  Try again (this answer was not saved).")

    def run(self, target_dir, fresh=False):
        os.makedirs(target_dir, exist_ok=True)
        state = {"answers": {}, "done": []} if fresh else self.load_state(target_dir)
        answered = state.setdefault("answers", {})
        done = state.setdefault("done", [])
        if done:
            self.out("Resuming: %d of %d answered. Continuing from: %s"
                     % (len(done), len(self.questions),
                        self.questions[len(done)]["id"] if len(done) < len(self.questions) else "done"))

        try:
            for q in self.questions[len(done):]:
                value = self.ask_one(q)
                answered[q["id"]] = value
                done.append(q["id"])
                self.save_state(target_dir, state)  # saved after EVERY answer
                self.out("  saved.")
        except EOFError:
            self.out("")
            self.out("Stopped after %d of %d answers. Progress is saved - "
                     "run init again to resume." % (len(done), len(self.questions)))
            return None

        self.out("")
        self.out(self.summary(answered))
        self.check_time_fit(answered)
        if self.confirm("Save this factory? [Y/n]"):
            os.remove(self.state_path(target_dir))
            return answered
        self.out("Not saved. The interview state is kept - run init again to resume or adjust.")
        return None

    def summary(self, answers):
        lines = ["--- SUMMARY ---"]
        for q in self.questions:
            value = answers.get(q["id"])
            shown = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
            if len(shown) > 90:
                shown = shown[:87] + "..."
            lines.append("%s: %s" % (q["id"], shown))
        return "\n".join(lines)

    def check_time_fit(self, answers):
        mpd = answers.get("minutes_per_day", 0)
        mpr = answers.get("minutes_per_review", 0)
        ppw = answers.get("pieces_per_week", 0)
        target_pct = answers.get("review_target_pct", 100)
        if not (mpd and mpr and ppw):
            return
        available, needed_start = time_fit(mpd, mpr, ppw, 100)
        _, needed_target = time_fit(mpd, mpr, ppw, target_pct)
        if needed_start > available:
            self.out("")
            self.out("TIME WARNING: at 100%% review your weeks need %.0f minutes "
                     "but you have %.0f (pieces x review%% x minutes)." % (needed_start, available))
        proposal = fit_proposal(mpd, mpr, ppw, target_pct)
        if proposal:
            self.out("TIME WARNING: even at your %d%% target this needs %.0f min/week "
                     "but you have %.0f." % (target_pct, needed_target, available))
            self.out("Numbers that fit: %d pieces/week at %d%% review, %d min per review."
                     % (proposal["pieces_per_week"], proposal["review_pct"],
                        proposal["minutes_per_review"]))
            self.out("Or keep your numbers and accept that some reviews will slip.")
            if self.confirm("Apply these numbers instead? [y/N]"):
                answers["pieces_per_week"] = proposal["pieces_per_week"]
                answers["review_target_pct"] = min(answers.get("review_target_pct", 100),
                                                   proposal["review_pct"])
                self.out("Applied.")

    def confirm(self, prompt):
        default = "[Y/n]" in prompt  # the capital letter is what Enter means
        if not sys.stdin.isatty():
            return default  # non-interactive: proceed without blocking
        try:
            raw = self.input_fn(prompt).strip().lower()
        except (EOFError, KeyboardInterrupt):
            return False
        if raw == "":
            return default
        return raw in ("y", "yes")
