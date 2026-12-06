import io
import unittest
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from src.server.streamlit_page import page_text


class PortablePageTests(unittest.TestCase):
    def setUp(self):
        writer = PdfWriter()
        page = writer.add_blank_page(200, 200)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 10 100 Td (Course notes) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
        buffer = io.BytesIO()
        writer.write(buffer)
        self.pdf = buffer.getvalue()

    @patch("src.server.streamlit_page.shutil.which", return_value=None)
    def test_extract_without_system_pdf_tools(self, _):
        self.assertEqual(page_text(self.pdf, 1), ("Course notes", "Embedded text"))
        with self.assertRaisesRegex(ValueError, "Choose a page"):
            page_text(self.pdf, 2)
