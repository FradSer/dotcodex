"""Local, transactional log. Predictions are frozen before each observation."""

import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import policy
from contract import READ_ONLY, SPACE, check_request, obj, validate

DEFAULT_DB = Path.home() / ".heuristic" / "memory.sqlite3"
PENDING_HOLDOUT = 2
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    space TEXT NOT NULL, run TEXT NOT NULL, topic TEXT NOT NULL, cohort TEXT NOT NULL,
    created REAL NOT NULL, updated REAL NOT NULL, excluded INTEGER NOT NULL DEFAULT 0,
    plan TEXT NOT NULL, initial TEXT NOT NULL, state TEXT NOT NULL,
    PRIMARY KEY (space, run)
);
CREATE INDEX IF NOT EXISTS recent ON runs(space, updated DESC);
CREATE TABLE IF NOT EXISTS trials (
    space TEXT NOT NULL, run TEXT NOT NULL, step INTEGER NOT NULL, stamp REAL NOT NULL,
    cohort TEXT NOT NULL, strategy TEXT NOT NULL, status TEXT NOT NULL, tags TEXT NOT NULL,
    observation TEXT NOT NULL,
    PRIMARY KEY (space, run, step),
    FOREIGN KEY (space, run) REFERENCES runs(space, run) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS evidence ON trials(space, cohort, strategy, stamp DESC);
PRAGMA user_version = 1;
"""


def active_experiment(session: str) -> Path:
    """The hook and runner share a per-thread marker even when a command changes directory."""
    return DEFAULT_DB.parent / "active" / (hashlib.sha256(session.encode()).hexdigest() + ".json")


def encode(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def iso(stamp):
    return datetime.fromtimestamp(stamp, UTC).isoformat(timespec="seconds")


@contextmanager
def connection(path, write):
    path = Path(path).expanduser()
    if write:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not path.exists():
            try:
                path.touch(mode=0o600, exist_ok=False)
            except FileExistsError:
                pass
        uri = path.resolve().as_uri() + "?mode=rw"
    else:
        uri = path.resolve().as_uri() + "?mode=ro" if path.exists() else ":memory:"
    db = sqlite3.connect(uri, uri=True, timeout=8)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            if not write and uri != ":memory:":
                raise ValueError("Memory is not initialized. Check the database path.")
            db.executescript(SCHEMA)
        elif version != 1:
            raise ValueError(f"Unsupported memory version {version}")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    finally:
        db.close()


def scope(plan):
    return encode([plan["topic"], *policy.cohort(plan)])


def comparable(db, plan, key):
    rows = db.execute(
        """
        SELECT t.run, t.step, t.stamp, t.status, t.tags FROM trials t
        JOIN runs r USING (space,run)
        WHERE t.space=? AND t.cohort=? AND t.strategy=? AND r.excluded=0
        AND t.status IN ('keep','discard','crash')
        ORDER BY t.stamp DESC, t.rowid DESC LIMIT ?
    """,
        (plan["space"], scope(plan), key, policy.HISTORY_WINDOW),
    )
    for row in rows:
        yield {**row, "tags": json.loads(row["tags"])}


def score(db, plan, now, tried=()):
    return policy.rank(plan, lambda key: comparable(db, plan, key), now, tried)


def lookup(db, identity):
    return db.execute("SELECT * FROM runs WHERE space=? AND run=?", identity).fetchone()


def events(db, identity):
    rows = db.execute("SELECT observation FROM trials WHERE space=? AND run=? ORDER BY step", identity)
    return [json.loads(row[0]) for row in rows]


def details(db, row):
    return {
        "plan": json.loads(row["plan"]),
        "created": iso(row["created"]),
        "initial": json.loads(row["initial"]),
        "state": json.loads(row["state"]),
        "trials": events(db, (row["space"], row["run"])),
    }


def recall(db, request):
    rows = db.execute(
        """
        SELECT * FROM runs WHERE space=? AND excluded=0 AND (? IS NULL OR topic=?)
        ORDER BY updated DESC, rowid DESC LIMIT ?
    """,
        (request["space"], request.get("topic"), request.get("topic"), request.get("count", 5)),
    )
    recent = []
    for row in rows:
        plan, state = json.loads(row["plan"]), json.loads(row["state"])
        past = events(db, (row["space"], row["run"]))
        lessons = [
            {"strategy": event["strategy"], "status": event["status"], "note": event.get("lesson", event["evidence"])}
            for event in past[-3:]
        ]
        recent.append(
            {
                "run": row["run"],
                "topic": row["topic"],
                "updated": iso(row["updated"]),
                "goal": plan["goal"],
                "protocol": plan["protocol"],
                "metric": plan["metric"],
                "direction": plan["direction"],
                "tags": plan.get("tags", []),
                "best": state["best"],
                "status": state["status"],
                "lessons": lessons,
            }
        )
    return {"space": request["space"], "recent": recent}


def review(db, request):
    """Prequential Brier scores only on attempts for which history was available."""
    rows = db.execute(
        """
        SELECT t.observation FROM trials t JOIN runs r USING (space,run)
        WHERE t.space=? AND (? IS NULL OR r.topic=?) AND r.excluded=0
        ORDER BY t.stamp DESC, t.rowid DESC LIMIT 500
    """,
        (request["space"], request.get("topic"), request.get("topic")),
    )
    counts = {"keep": 0, "discard": 0, "crash": 0, "inconclusive": 0}
    before = after = samples = 0
    for row in rows:
        event = json.loads(row[0])
        status, prediction = event["status"], event["prediction"]
        counts[status] += 1
        if status == "inconclusive" or not prediction["memory"]["trials"]:
            continue
        samples += 1
        actual = int(status == "keep")
        before += (prediction["success_before"] / 100 - actual) ** 2
        after += (prediction["success_after"] / 100 - actual) ** 2
    return {
        "space": request["space"],
        "topic": request.get("topic"),
        "counts": counts,
        "evaluated_with_history": samples,
        "brier_prior": round(before / samples, 6) if samples else None,
        "brier_calibrated": round(after / samples, 6) if samples else None,
    }


def save(db, state, now, *, exclusion=0):
    db.execute(
        "UPDATE runs SET state=?, updated=?, excluded=? WHERE space=? AND run=?",
        (encode(state), now, 1 if state["status"] == "invalidated" else exclusion, state["space"], state["run"]),
    )


def refresh(db, plan, state, now):
    state["next_step"] = len(state["tried"]) + 1
    if policy.reached(plan, state["best"]):
        status = "target_reached"
    elif state["next_step"] > plan["max_trials"]:
        status = "budget_spent"
    else:
        ranking = score(db, plan, now, state["tried"])
        if ranking["recommended"]:
            state.update(ranking, status="active")
            return
        status = "exhausted"
        state["blocked"] = ranking["blocked"]
    state.update(status=status, recommended=None, ranking=[])


def start(db, plan, row, now):
    if row:
        if json.loads(row["plan"]) != plan:
            raise ValueError("Run ID already used with a different plan. Resume it or choose a fresh ID.")
        return {"state": json.loads(row["state"]), "replayed": True}
    state = {"space": plan["space"], "run": plan["run"], "best": plan["baseline"], "best_strategy": None, "tried": []}
    refresh(db, plan, state, now)
    db.execute(
        """INSERT INTO runs(space,run,topic,cohort,created,updated,plan,initial,state)
                  VALUES(?,?,?,?,?,?,?,?,?)""",
        (plan["space"], plan["run"], plan["topic"], scope(plan), now, now, encode(plan), encode(state), encode(state)),
    )
    return {"state": state, "replayed": False}


def record(db, request, row, state, now, *, defer_keep=False, repeats=None):
    identity = (state["space"], state["run"], request["step"])
    old = db.execute("SELECT observation FROM trials WHERE space=? AND run=? AND step=?", identity).fetchone()
    if old:
        event = json.loads(old[0])
        if request != event["input"]:
            raise ValueError("Conflicting result at this step. Resume the run before continuing.")
        return {"state": state, "trial": event, "replayed": True}
    if state["status"] != "active" or request["step"] != state["next_step"]:
        raise ValueError("Run closed or step out of order. Resume the run.")
    strategy = request["strategy"]
    prediction = next((r for r in state["ranking"] if r["id"] == strategy), None)
    if prediction is None:
        raise ValueError("Unknown, blocked or already attempted strategy")
    if strategy != state["recommended"] and not request.get("override"):
        raise ValueError("Give an override reason to try a different strategy")
    plan = json.loads(row["plan"])
    status, reasons, gain = policy.evaluate(plan, state["best"], request, repeats=repeats)
    event = {
        "input": request,
        "strategy": strategy,
        "step": request["step"],
        "at": iso(now),
        "status": status,
        "evidence": request["evidence"],
        "before": state["best"],
        "gain": gain,
        "reasons": reasons,
        "recommendation": state["recommended"],
        "prediction": prediction,
    }
    if repeats is not None:
        event["effective_min_gain"] = float(repeats.minimum)
        if repeats.support is not None:
            event["support"] = repeats.support
    if "lesson" in request:
        event["lesson"] = request["lesson"]
    db.execute(
        """INSERT INTO trials(space,run,step,stamp,cohort,strategy,status,tags,observation)
                  VALUES(?,?,?,?,?,?,?,?,?)""",
        (*identity, now, row["cohort"], strategy, status, encode(plan.get("tags", [])), encode(event)),
    )
    if status == "keep":
        state.update(best=request["value"], best_strategy=strategy)
    state["tried"].append(strategy)
    refresh(db, plan, state, now)
    save(db, state, now, exclusion=PENDING_HOLDOUT if defer_keep and status == "keep" else 0)
    return {"trial": event, "state": state, "replayed": False}


def finish(db, request, state, now):
    if request["step"] != state["next_step"]:
        raise ValueError("Stale step. Resume the run.")
    invalidate = request.get("invalidate", False)
    if state["status"] == "invalidated" or (state["status"] != "active" and not invalidate):
        raise ValueError("Run already closed")
    state.update(
        status="invalidated" if invalidate else "stopped",
        finish_reason=request["reason"],
        finished=iso(now),
        recommended=None,
        ranking=[],
    )
    save(db, state, now)
    return {"state": state}


def execute(
    name, request, path=DEFAULT_DB, clock=time.time, *, defer_keep=False, expected_baseline_evidence=None, repeats=None
):
    check_request(name, request)
    with connection(path, name not in READ_ONLY) as db:
        now = clock()
        if name == "recall":
            return recall(db, request)
        if name == "review":
            return review(db, request)
        if name == "rank":
            return score(db, request, now)
        row = lookup(db, (request["space"], request["run"]))
        if name == "start":
            opened = start(db, request, row, now)
            if defer_keep and opened["state"]["status"] == "active":
                # Reserve the row before launching the judge, including on legacy retries.
                save(db, opened["state"], now, exclusion=PENDING_HOLDOUT)
            return opened
        if row is None:
            raise ValueError("Unknown run in this space")
        if (
            expected_baseline_evidence is not None
            and json.loads(row["plan"]).get("baseline_evidence") != expected_baseline_evidence
        ):
            raise ValueError("Run ID already used by a different experiment.")
        if name == "resume":
            return details(db, row)
        state = json.loads(row["state"])
        if name == "record":
            if row["excluded"] == PENDING_HOLDOUT and (not defer_keep or expected_baseline_evidence is None):
                raise ValueError("Resume this trial through Evolve to record its measurements.")
            return record(db, request, row, state, now, defer_keep=defer_keep, repeats=repeats)
        return finish(db, request, state, now)


def training_evidence(parent, candidate, lab_id=None):
    evidence = f"parent={parent} candidate={candidate}"
    return evidence if lab_id is None else f"{evidence} lab={lab_id}"


def training_protocol(path: Path, identity: dict) -> str | None:
    """Look up a pending trial's frozen protocol. Start still checks its entire plan."""
    with connection(path, False) as db:
        row = lookup(db, (identity["space"], identity["run"]))
        return json.loads(row["plan"])["protocol"] if row else None


def training_invalidated(path: Path, trial: dict) -> bool:
    """Honor explicit withdrawals for this lab, independently of the original holdout result."""
    with connection(path, False) as db:
        row = lookup(db, (trial["space"], trial["run"]))
        expected = training_evidence(trial["parent"], trial["sha256"], trial.get("lab_id"))
        return row is not None and row["excluded"] == 1 and json.loads(row["plan"]).get("baseline_evidence") == expected


def set_training_visibility(path, trials, *, accepted_sha256=None):
    """Expose a training keep only for the source that passed holdout."""
    training_keeps = [
        {
            "exclusion": 0 if trial["sha256"] == accepted_sha256 else PENDING_HOLDOUT,
            "pending": PENDING_HOLDOUT,
            "space": trial["space"],
            "run": trial["run"],
            "evidence": training_evidence(trial["parent"], trial["sha256"], trial.get("lab_id")),
        }
        for trial in trials
        if trial["status"] == "keep"
    ]
    if training_keeps and Path(path).is_file():
        with connection(path, True) as db:
            db.executemany(
                """
                UPDATE runs SET excluded=:exclusion
                WHERE space=:space AND run=:run AND excluded IN (0, :pending) AND excluded<>:exclusion
                AND json_extract(plan, '$.baseline_evidence')=:evidence
                """,
                training_keeps,
            )


def export_space(space, path=DEFAULT_DB):
    validate(obj(SPACE, "space"), {"space": space})
    with connection(path, False) as db:
        rows = db.execute("SELECT * FROM runs WHERE space=? ORDER BY created, rowid", (space,))
        return {"version": 1, "space": space, "runs": [details(db, r) for r in rows]}


def forget(space, confirm, path=DEFAULT_DB):
    validate(obj(SPACE, "space"), {"space": space})
    if space != confirm:
        raise ValueError("Repeat the exact space name with --confirm")
    with connection(path, True) as db:
        db.execute("PRAGMA secure_delete=ON")
        count = db.execute("DELETE FROM runs WHERE space=?", (space,)).rowcount
        return {"space": space, "removed_runs": count}
