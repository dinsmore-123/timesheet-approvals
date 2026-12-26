import sqlite3
import unittest

from approvals import approval_trail, approve, demo_database, edit


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.db = demo_database()
        self.addCleanup(self.db.close)

    def test_even_a_manager_cannot_self_approve(self):
        with self.assertRaisesRegex(sqlite3.IntegrityError, "own time"):
            approve(self.db, 1, actor="Ari", version=1)
        self.assertEqual(approval_trail(self.db), [])

    def test_approver_must_manage_the_same_team(self):
        for actor in ("Jo", "Lee", "Unknown"):
            with self.subTest(actor=actor):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "on this team"):
                    approve(self.db, 1, actor=actor, version=1)
        self.assertEqual(approval_trail(self.db), [])

    def test_reviewer_cannot_edit_the_workers_hours(self):
        with self.assertRaises(ValueError):
            edit(self.db, 1, actor="Sam", version=1, minutes=600)

    def test_an_edit_invalidates_both_old_saves_and_old_approvals(self):
        edit(self.db, 1, actor="Ari", version=1, minutes=480)
        with self.assertRaises(ValueError):
            edit(self.db, 1, actor="Ari", version=1, minutes=510)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "latest version"):
            approve(self.db, 1, actor="Sam", version=1)
        self.assertEqual(approval_trail(self.db), [])

        approve(self.db, 1, actor="Sam", version=2)
        row, = approval_trail(self.db)
        self.assertEqual(tuple(row)[:-1], (1, "Ari", "2026-05-04", 480, 2, "Sam"))
        self.assertRegex(row["approved_utc"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

    def test_approved_hours_cannot_be_edited_or_approved_twice(self):
        approve(self.db, 1, actor="Sam", version=1)
        with self.assertRaisesRegex(sqlite3.IntegrityError, "locked"):
            edit(self.db, 1, actor="Ari", version=1, minutes=300)
        with self.assertRaises(sqlite3.IntegrityError):
            approve(self.db, 1, actor="Sam", version=1)
        row, = approval_trail(self.db)
        self.assertEqual(row["minutes"], 450)

    def test_database_protects_the_entry_and_approval_together(self):
        approve(self.db, 1, actor="Sam", version=1)
        original = approval_trail(self.db)
        for statement in (
            "UPDATE entries SET minutes = 99, version = 2",
            "DELETE FROM entries",
            "REPLACE INTO entries VALUES (1, 'Jo', '2026-05-04', 99, 1)",
            "UPDATE approvals SET reviewer = 'Lee'",
            "DELETE FROM approvals",
            "REPLACE INTO approvals (entry_id, version, reviewer) VALUES (1, 1, 'Sam')",
        ):
            with self.subTest(statement=statement):
                with self.assertRaises(sqlite3.IntegrityError), self.db:
                    self.db.execute(statement)
                self.assertEqual(approval_trail(self.db), original)

    def test_invalid_minutes_do_not_advance_the_version(self):
        for minutes in (0, -1, 1441, 15.5):
            with self.subTest(minutes=minutes):
                with self.assertRaises(sqlite3.IntegrityError):
                    edit(self.db, 1, actor="Ari", version=1, minutes=minutes)
        approve(self.db, 1, actor="Sam", version=1)
        self.assertEqual(approval_trail(self.db)[0]["minutes"], 450)


if __name__ == "__main__":
    unittest.main()
