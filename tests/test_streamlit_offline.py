"""Offline course persistence and session-independent practice regressions."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.server import offline_course as store


class OfflineCourseTests(unittest.TestCase):
    def test_course_document_and_personal_checklist_survive_reopen(self):
        with (
            TemporaryDirectory() as temp,
            patch.object(store, "STORE", Path(temp) / "courses.sqlite"),
        ):
            course = store.add_course(" Finance ")
            self.assertEqual(store.courses(), ["Finance"])
            store.save_document(course, "outline.txt", b"Course overview", False)
            store.save_document(course, "outline.txt", b"Course overview", True)
            ((name, digest, syllabus),) = store.documents(course)
            self.assertTrue(syllabus)
            self.assertEqual(store.contents(course, name, digest), b"Course overview")
            self.assertEqual(store.documents("Accounting"), [])
            store.add_task(course, "Read chapter 2", "2026-12-09")
            store.add_task(course, "Read chapter 2", "2026-12-09")
            ((task, _, _, done),) = store.tasks(course)
            self.assertFalse(done)
            store.set_done("Accounting", task, True)
            self.assertFalse(store.tasks(course)[0][-1])
            store.set_done(course, task, True)
            self.assertTrue(store.tasks(course)[0][-1])

    def test_venture_sensitivity_and_unreachable_break_even(self):
        from roger_ui.offline import venture_result

        self.assertEqual(venture_result(5, 2, 180, 80), (3, 60, 60))
        self.assertEqual(venture_result(5, 2, 180, 40)[1], -60)
        self.assertEqual(venture_result(4.99, 2, 180, 60)[2], 61)
        self.assertIsNone(venture_result(2, 3, 180, 80)[2])
        self.assertEqual(venture_result(2, 2, 0, 0)[2], 0)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            store.save_document("Finance", "empty.pdf", b"", False)
        with self.assertRaises(ValueError):
            store.add_course(" ")
