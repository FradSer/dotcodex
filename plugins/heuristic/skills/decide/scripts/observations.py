"""Store structured development outcomes separately from measured trials."""

import argparse
import hashlib
import json
import sqlite3
import time
from pathlib import Path

from memory import DEFAULT_DB, connection, encode

OUTCOMES = ("verified", "failed", "uncertain")
FEEDBACK = ("confirmed", "regressed")


def project_key(root: Path) -> str:
    return hashlib.sha256(str(root.resolve()).encode()).hexdigest()


def observation_key(observation: dict) -> str:
    """Fingerprint an outcome independently of presentation order and feedback."""
    canonical = {key: value for key, value in observation.items() if key != "feedback"}
    for field in ("changes", "checks", "failures"):
        items = canonical.get(field, [])
        if not isinstance(items, list):
            raise ValueError(f"{field} must be a list")
        canonical[field] = sorted({encode(item) for item in items})
    return hashlib.sha256(encode(canonical).encode()).hexdigest()


def has_observations(db: sqlite3.Connection) -> bool:
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='observations'").fetchone() is not None


def record_observation(path: Path, project: str, observation: dict) -> bool:
    if observation.get("outcome") not in OUTCOMES:
        raise ValueError("An observation needs a verified, failed or uncertain outcome")
    if "feedback" in observation:
        raise ValueError("Set feedback on an existing observation")
    fingerprint, payload = observation_key(observation), encode(observation)
    with connection(path, True) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY, project TEXT NOT NULL, stamp INTEGER NOT NULL,
                fingerprint TEXT NOT NULL, payload TEXT NOT NULL, feedback TEXT,
                UNIQUE (project, fingerprint)
            )
            """
        )
        db.execute("CREATE INDEX IF NOT EXISTS observations_recent ON observations(project, stamp DESC, id DESC)")
        result = db.execute(
            """
            INSERT INTO observations(project, stamp, fingerprint, payload) VALUES (?, ?, ?, ?)
            ON CONFLICT(project, fingerprint) DO NOTHING
            """,
            (project, time.time_ns(), fingerprint, payload),
        )
        return result.rowcount == 1


def recent_observations(path: Path, project: str, limit: int = 10) -> list[dict]:
    if type(limit) is not int or limit < 0:
        raise ValueError("Limit must be a nonnegative integer")
    with connection(path, False) as db:
        if not has_observations(db):
            return []
        rows = db.execute(
            """
            SELECT payload, feedback FROM observations WHERE project=?
            ORDER BY stamp DESC, id DESC LIMIT ?
            """,
            (project, limit),
        )
        observations = []
        for row in rows:
            observation = json.loads(row["payload"])
            if row["feedback"] is not None:
                observation["feedback"] = row["feedback"]
            observations.append(observation)
        return observations


def set_feedback(path: Path, project: str, fingerprint: str, feedback: str) -> bool:
    if feedback not in FEEDBACK:
        raise ValueError("Feedback must be confirmed or regressed")
    if not path.expanduser().is_file():
        return False
    with connection(path, True) as db:
        if not has_observations(db):
            return False
        return (
            db.execute(
                "UPDATE observations SET feedback=? WHERE project=? AND fingerprint=? AND feedback IS NOT ?",
                (feedback, project, fingerprint, feedback),
            ).rowcount
            == 1
        )


def forget_observations(path: Path, project: str) -> int:
    if not path.expanduser().is_file():
        return 0
    with connection(path, True) as db:
        if not has_observations(db):
            return 0
        db.execute("PRAGMA secure_delete=ON")
        return db.execute("DELETE FROM observations WHERE project=?", (project,)).rowcount


def main() -> None:
    parser = argparse.ArgumentParser(description="Heuristic project observation memory")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="Project root directory")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="List the project's recent observations and its confirmation key")
    commands.add_parser("forget", help="Delete this project's observations").add_argument("--confirm", required=True)
    args = parser.parse_args()
    try:
        project = project_key(args.project.expanduser())
        if args.command == "list":
            result = {"project": project, "recent": recent_observations(args.db, project)}
        else:
            if args.confirm != project:
                raise ValueError("Repeat the project key from list with --confirm")
            result = {"project": project, "removed_observations": forget_observations(args.db, project)}
        print(encode(result))
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
