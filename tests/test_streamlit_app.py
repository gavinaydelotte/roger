"""Exercise the actual Streamlit entry without accounts or provider calls."""

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


class StreamlitAppTests(unittest.TestCase):
    def test_empty_workspace_starts_without_accounts(self):
        app = AppTest.from_file(APP).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio[0].value, "Courses")
        app.radio[0].set_value("Reader").run()
        self.assertIn("Choose a reading", app.info[0].value)
        self.assertEqual(app.session_state["reading_notes"], {})

    def test_separate_sessions_do_not_share_notes(self):
        first = AppTest.from_file(APP).run()
        first.session_state["reading_notes"] = {
            "a": {"name": "Private reading.txt", "text": "Private notes"}
        }
        first.run()
        second = AppTest.from_file(APP).run()
        self.assertEqual(second.session_state["reading_notes"], {})


if __name__ == "__main__":
    unittest.main()
