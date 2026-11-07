import os
from typing import Optional
import pypdf
import docx


class DocumentParser:
    """Extracts raw text and metadata from academic assignment briefs and attachments."""

    @staticmethod
    def extract_text(file_path: str) -> str:
        """Extract clean text from PDF, DOCX, or plain text / source code files."""
        if not os.path.exists(file_path):
            return ""

        ext = os.path.splitext(file_path)[1].lower()

        if ext == ".pdf":
            return DocumentParser._extract_pdf(file_path)
        elif ext in [".docx", ".doc"]:
            return DocumentParser._extract_docx(file_path)
        else:
            return DocumentParser._extract_plaintext(file_path)

    @staticmethod
    def _extract_pdf(file_path: str) -> str:
        try:
            reader = pypdf.PdfReader(file_path)
            pages_text = []
            for idx, page in enumerate(reader.pages):
                text = page.extract_text()
                if text:
                    pages_text.append(text.strip())
            return "\n\n".join(pages_text)
        except Exception as e:
            return f"[Error extracting PDF: {str(e)}]"

    @staticmethod
    def _extract_docx(file_path: str) -> str:
        try:
            doc = docx.Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            # Extract tables as well
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_text:
                        paragraphs.append(row_text)
            return "\n\n".join(paragraphs)
        except Exception as e:
            return f"[Error extracting DOCX: {str(e)}]"

    @staticmethod
    def _extract_plaintext(file_path: str) -> str:
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        except Exception as e:
            return f"[Error reading text file: {str(e)}]"
