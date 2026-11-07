import hashlib
import os
import zipfile
from typing import Any, Dict, List, Optional
import docx
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from app.config import settings


class FileGenerator:
    """Generates deliverable files (PDF, DOCX, ZIP, Source Code) and calculates SHA-256 fingerprints."""

    @staticmethod
    def get_output_dir(assignment_id: str, version: int = 1) -> str:
        """Create and return versioned output directory path."""
        target_dir = os.path.join(settings.GENERATED_DIR, str(assignment_id), f"v{version}")
        os.makedirs(target_dir, exist_ok=True)
        return target_dir

    @staticmethod
    def calculate_sha256(file_path: str) -> str:
        """Calculate SHA-256 checksum of a file."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def generate_source_code_file(
        assignment_id: str,
        filename: str,
        code_content: str,
        version: int = 1,
    ) -> Dict[str, Any]:
        """Write source code or plain text deliverable file."""
        output_dir = FileGenerator.get_output_dir(assignment_id, version)
        file_path = os.path.join(output_dir, filename)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code_content)

        checksum = FileGenerator.calculate_sha256(file_path)
        return {
            "filename": filename,
            "file_path": file_path,
            "file_type": os.path.splitext(filename)[1].lstrip("."),
            "file_size_bytes": os.path.getsize(file_path),
            "sha256_checksum": checksum,
        }

    @staticmethod
    def generate_docx_report(
        assignment_id: str,
        filename: str,
        title: str,
        course_name: str,
        sections: List[Dict[str, str]],
        references: Optional[List[str]] = None,
        version: int = 1,
    ) -> Dict[str, Any]:
        """Generate structured Microsoft Word document (.docx)."""
        output_dir = FileGenerator.get_output_dir(assignment_id, version)
        file_path = os.path.join(output_dir, filename)

        doc = docx.Document()
        # Title
        doc.add_heading(title, level=0)
        p_sub = doc.add_paragraph()
        p_sub.add_run(f"Course: {course_name}\n").bold = True
        p_sub.add_run(f"Generated via UniMate AI • Version {version}")

        doc.add_paragraph("―" * 40)

        # Sections
        for sec in sections:
            doc.add_heading(sec.get("heading", "Section"), level=1)
            doc.add_paragraph(sec.get("content", ""))

        # References
        if references:
            doc.add_heading("References & Citations", level=1)
            for r in references:
                doc.add_paragraph(r, style="List Bullet")

        doc.save(file_path)
        checksum = FileGenerator.calculate_sha256(file_path)

        return {
            "filename": filename,
            "file_path": file_path,
            "file_type": "docx",
            "file_size_bytes": os.path.getsize(file_path),
            "sha256_checksum": checksum,
        }

    @staticmethod
    def generate_pdf_report(
        assignment_id: str,
        filename: str,
        title: str,
        course_name: str,
        sections: List[Dict[str, str]],
        references: Optional[List[str]] = None,
        version: int = 1,
    ) -> Dict[str, Any]:
        """Generate formatted PDF deliverable using ReportLab Platypus."""
        output_dir = FileGenerator.get_output_dir(assignment_id, version)
        file_path = os.path.join(output_dir, filename)

        doc = SimpleDocTemplate(
            file_path,
            pagesize=letter,
            rightMargin=54,
            leftMargin=54,
            topMargin=54,
            bottomMargin=54,
        )

        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "DocTitle",
            parent=styles["Heading1"],
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#1e293b"),
            spaceAfter=6,
        )

        subtitle_style = ParagraphStyle(
            "DocSubtitle",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#64748b"),
            spaceAfter=14,
        )

        h1_style = ParagraphStyle(
            "SectionH1",
            parent=styles["Heading2"],
            fontSize=14,
            leading=18,
            textColor=colors.HexColor("#0f172a"),
            spaceBefore=14,
            spaceAfter=6,
        )

        body_style = ParagraphStyle(
            "SectionBody",
            parent=styles["Normal"],
            fontSize=10,
            leading=15,
            textColor=colors.HexColor("#334155"),
            spaceAfter=10,
        )

        story = []
        # Header banner
        story.append(Paragraph(title, title_style))
        story.append(Paragraph(f"Course: <b>{course_name}</b> | UniMate AI Academic Solution (v{version})", subtitle_style))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=14))

        for sec in sections:
            story.append(Paragraph(sec.get("heading", "Section"), h1_style))
            content = sec.get("content", "").replace("\n", "<br/>")
            story.append(Paragraph(content, body_style))
            story.append(Spacer(1, 4))

        if references:
            story.append(Paragraph("References & Academic Citations", h1_style))
            for ref in references:
                story.append(Paragraph(f"• {ref}", body_style))

        doc.build(story)
        checksum = FileGenerator.calculate_sha256(file_path)

        return {
            "filename": filename,
            "file_path": file_path,
            "file_type": "pdf",
            "file_size_bytes": os.path.getsize(file_path),
            "sha256_checksum": checksum,
        }

    @staticmethod
    def generate_zip_package(
        assignment_id: str,
        zip_filename: str,
        files_to_pack: List[str],
        version: int = 1,
    ) -> Dict[str, Any]:
        """Bundle multiple source/deliverable files into a single ZIP archive."""
        output_dir = FileGenerator.get_output_dir(assignment_id, version)
        zip_path = os.path.join(output_dir, zip_filename)

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for fpath in files_to_pack:
                if os.path.exists(fpath):
                    arcname = os.path.basename(fpath)
                    zf.write(fpath, arcname=arcname)

        checksum = FileGenerator.calculate_sha256(zip_path)
        return {
            "filename": zip_filename,
            "file_path": zip_path,
            "file_type": "zip",
            "file_size_bytes": os.path.getsize(zip_path),
            "sha256_checksum": checksum,
        }
