"""Verify the reduced Streamlit reading boundary and exported notes."""

import unittest

from src.python.reading_notes import MAX_READING_BYTES, export_notes, open_reading


class StreamlitReadingTests(unittest.TestCase):
    def test_pdf_and_text_identity(self):
        result = open_reading("notes.pdf", b"%PDF-1.7\n")
        self.assertEqual(result["kind"], "pdf")
        self.assertIsNone(result["text"])
        self.assertEqual(result, open_reading("notes.pdf", b"%PDF-1.7\n"))
        self.assertNotEqual(result["id"], open_reading("other.pdf", b"%PDF-1.7\n")["id"])

    def test_text_is_preserved_and_filename_is_not_a_path(self):
        result = open_reading("../notes.txt", b"<script>example</script>\n# Reading")
        self.assertEqual(result["name"], "notes.txt")
        self.assertEqual(result["text"], "<script>example</script>\n# Reading")

    def test_bad_uploads_are_rejected(self):
        for name, data in [
            ("notes.txt", b""),
            ("notes.txt", b"\xff"),
            ("notes.pdf", b"not a pdf"),
            ("notes.py", b"print('hello')"),
            ("notes.txt", b"a" * (MAX_READING_BYTES + 1)),
        ]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                open_reading(name, data)

    def test_download_keeps_reading_names_and_student_notes(self):
        result = export_notes(
            {
                "a": {"name": "Chapter one.pdf", "text": "My own explanation."},
                "b": {"name": "Chapter two.txt", "text": "Another question."},
            }
        )
        self.assertIn("Chapter one.pdf", result)
        self.assertIn("My own explanation.", result)
        self.assertIn("Another question.", result)


if __name__ == "__main__":
    unittest.main()
