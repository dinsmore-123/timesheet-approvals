"""A two-person timesheet approval rule, demonstrated with fictional records."""

import sqlite3
from contextlib import closing


def demo_database():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript("""
        PRAGMA foreign_keys = ON;
        PRAGMA recursive_triggers = ON;

        CREATE TABLE people (
            id TEXT PRIMARY KEY NOT NULL,
            team TEXT NOT NULL,
            manager INTEGER NOT NULL CHECK (manager IN (0, 1))
        );
        CREATE TABLE entries (
            id INTEGER PRIMARY KEY,
            owner TEXT NOT NULL REFERENCES people(id),
            work_day TEXT NOT NULL,
            minutes INTEGER NOT NULL CHECK (typeof(minutes) = 'integer'
                                             AND minutes BETWEEN 1 AND 1440),
            version INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE approvals (
            entry_id INTEGER NOT NULL UNIQUE REFERENCES entries(id),
            version INTEGER NOT NULL,
            reviewer TEXT NOT NULL REFERENCES people(id),
            approved_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TRIGGER check_reviewer BEFORE INSERT ON approvals
        BEGIN
            SELECT RAISE(ABORT, 'You cannot approve your own time.')
            WHERE NEW.reviewer = (SELECT owner FROM entries WHERE id = NEW.entry_id);

            SELECT RAISE(ABORT, 'Only a manager on this team can approve.')
            WHERE NOT EXISTS (
                SELECT 1 FROM entries e
                JOIN people worker ON worker.id = e.owner
                JOIN people reviewer ON reviewer.team = worker.team
                WHERE e.id = NEW.entry_id AND reviewer.id = NEW.reviewer
                  AND reviewer.manager = 1
            );

            SELECT RAISE(ABORT, 'Hours changed. Review the latest version.')
            WHERE NEW.version <> (SELECT version FROM entries WHERE id = NEW.entry_id);
        END;

        CREATE TRIGGER check_edit BEFORE UPDATE ON entries
        BEGIN
            SELECT RAISE(ABORT, 'Approved hours are locked.')
            WHERE EXISTS (SELECT 1 FROM approvals WHERE entry_id = OLD.id);
            SELECT RAISE(ABORT, 'An edit must advance the version.')
            WHERE NEW.version <> OLD.version + 1;
        END;

        -- SQLite REPLACE can delete an existing row before inserting its replacement.
        CREATE TRIGGER keep_hours BEFORE DELETE ON entries
        WHEN EXISTS (SELECT 1 FROM approvals WHERE entry_id = OLD.id)
        BEGIN SELECT RAISE(ABORT, 'Approved hours are locked.'); END;

        CREATE TRIGGER keep_approval BEFORE DELETE ON approvals
        BEGIN SELECT RAISE(ABORT, 'Approvals are permanent.'); END;

        CREATE TRIGGER freeze_approval BEFORE UPDATE ON approvals
        BEGIN SELECT RAISE(ABORT, 'Approvals are permanent.'); END;

        INSERT INTO people VALUES
            ('Ari', 'North', 1), ('Sam', 'North', 1),
            ('Jo', 'North', 0), ('Lee', 'South', 1);
        INSERT INTO entries (id, owner, work_day, minutes)
        VALUES (1, 'Ari', '2026-05-04', 450);
    """)
    return db


def edit(db, entry_id, *, actor, version, minutes):
    """Only the owner can save an edit against the version they saw."""
    with db:
        result = db.execute("""
            UPDATE entries SET minutes = ?, version = version + 1
            WHERE id = ? AND owner = ? AND version = ?
        """, (minutes, entry_id, actor, version))
        if result.rowcount != 1:
            raise ValueError("Check the entry owner and reload the latest version.")


def approve(db, entry_id, *, actor, version):
    """The database checks the reviewer and version during the insert."""
    with db:
        db.execute("""
            INSERT INTO approvals (entry_id, reviewer, version) VALUES (?, ?, ?)
        """, (entry_id, actor, version))


def approval_trail(db):
    return db.execute("""
        SELECT e.id, e.owner, e.work_day, e.minutes,
               a.version, a.reviewer, a.approved_utc
        FROM approvals a JOIN entries e ON e.id = a.entry_id
        ORDER BY a.approved_utc, e.id
    """).fetchall()


def demonstrate(db):
    # Sam opened version 1 before Ari corrected the shift.
    edit(db, 1, actor="Ari", version=1, minutes=480)
    for actor, version in [("Ari", 2), ("Lee", 2), ("Sam", 1)]:
        try:
            approve(db, 1, actor=actor, version=version)
        except sqlite3.IntegrityError as error:
            print(f"{actor} (v{version}) blocked: {error}")

    approve(db, 1, actor="Sam", version=2)
    for row in approval_trail(db):
        print(f"{row['approved_utc']} UTC | {row['reviewer']} approved "
              f"{row['owner']}'s {row['minutes']} minutes for "
              f"{row['work_day']} (v{row['version']})")
    try:
        edit(db, 1, actor="Ari", version=2, minutes=510)
    except sqlite3.IntegrityError as error:
        print(f"Edit blocked: {error}")


if __name__ == "__main__":
    with closing(demo_database()) as connection:
        demonstrate(connection)
