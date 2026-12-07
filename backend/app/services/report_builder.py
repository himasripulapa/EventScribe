"""DOCX report builder using python-docx from stored Report sections and frozen stats_snapshot."""

from datetime import datetime, timezone
import io
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from xml.sax.saxutils import escape as xml_escape

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.datetime_utils import ensure_utc
from app.models.report import Report
from app.models.session import Session as WorkshopSession
from app.models.speaker import Speaker
from app.models.workshop import Workshop
from app.services.chart_service import generate_report_charts

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
PDF_FONT_REGULAR = "DejaVuSans"
PDF_FONT_BOLD = "DejaVuSans-Bold"
PDF_FONT_ITALIC = "DejaVuSans-Oblique"

PRIMARY_HEX = "1E3A8A"
PRIMARY_RGB = RGBColor(0x1E, 0x3A, 0x8A)
MUTED_RGB = RGBColor(0x47, 0x55, 0x69)
BODY_RGB = RGBColor(0x1E, 0x29, 0x3B)

RL_PRIMARY = colors.HexColor("#1E3A8A")
RL_MUTED = colors.HexColor("#475569")
RL_BODY = colors.HexColor("#1E293B")
RL_STRIPE = colors.HexColor("#F8FAFC")
RL_GRID = colors.HexColor("#CBD5E1")


def _safe_text(value: Any, default: str = "") -> str:
    """Convert optional values safely without ever rendering 'None'."""
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def _format_dt(dt: Optional[datetime]) -> str:
    if dt is None:
        return ""
    return ensure_utc(dt).strftime("%d %b %Y, %H:%M UTC")


def _format_date_range(start_dt: Optional[datetime], end_dt: Optional[datetime]) -> str:
    if not start_dt and not end_dt:
        return ""
    if start_dt and end_dt:
        s = ensure_utc(start_dt)
        e = ensure_utc(end_dt)
        if s.date() == e.date():
            return s.strftime("%d %B %Y")
        return f"{s.strftime('%d %B %Y')} – {e.strftime('%d %B %Y')}"
    return _format_dt(start_dt or end_dt)


def _set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _add_styled_table(
    doc: Document,
    headers: List[str],
    rows: List[List[str]],
) -> None:
    """Add a formatted table with shaded header row."""
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    hdr_cells = table.rows[0].cells
    for idx, header_text in enumerate(headers):
        cell = hdr_cells[idx]
        _set_cell_shading(cell, PRIMARY_HEX)
        p = cell.paragraphs[0]
        run = p.add_run(header_text)
        run.bold = True
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, row_vals in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg = "F8FAFC" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = row_cells[c_idx]
            _set_cell_shading(cell, bg)
            p = cell.paragraphs[0]
            run = p.add_run(_safe_text(val))
            run.font.size = Pt(9.5)
            run.font.color.rgb = BODY_RGB

    doc.add_paragraph()


def _add_section_heading(doc: Document, title: str) -> None:
    heading = doc.add_heading(title, level=1)
    for run in heading.runs:
        run.font.color.rgb = PRIMARY_RGB
        run.font.size = Pt(14)


def _add_narrative_paragraphs(doc: Document, text: Optional[str]) -> None:
    cleaned = _safe_text(text)
    if not cleaned:
        p = doc.add_paragraph("No data available.")
        p.runs[0].italic = True
        p.runs[0].font.color.rgb = MUTED_RGB
        return
    for block in cleaned.split("\n\n"):
        para_text = block.strip()
        if para_text:
            p = doc.add_paragraph(para_text)
            p.paragraph_format.space_after = Pt(6)
            for run in p.runs:
                run.font.size = Pt(10.5)
                run.font.color.rgb = BODY_RGB


def _add_page_number_field(paragraph) -> None:
    """Append a Word XML PAGE field to a footer paragraph."""
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)
    run.font.size = Pt(9)
    run.font.color.rgb = MUTED_RGB


def _configure_footer(doc: Document) -> None:
    """Configure footer with 'Generated by EventScribe' and page numbers."""
    section = doc.sections[0]
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    left_run = p.add_run("Generated by EventScribe   |   Page ")
    left_run.font.size = Pt(9)
    left_run.font.color.rgb = MUTED_RGB
    _add_page_number_field(p)


def build_docx_report_bytes(
    report: Report,
    workshop: Workshop,
    speakers: Sequence[Speaker],
    sessions: Sequence[WorkshopSession],
) -> bytes:
    """
    Build a formal EventScribe DOCX report in memory from a stored Report row.

    Uses only report.sections and frozen report.stats_snapshot (never recomputes stats).
    """
    sections_data: Dict[str, Any] = report.sections or {}
    stats: Dict[str, Any] = report.stats_snapshot or {}
    charts = generate_report_charts(stats)

    doc = Document()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)
    normal_style.font.color.rgb = BODY_RGB

    for sec in doc.sections:
        sec.top_margin = Inches(0.85)
        sec.bottom_margin = Inches(0.85)
        sec.left_margin = Inches(0.9)
        sec.right_margin = Inches(0.9)

    _configure_footer(doc)

    # 1. Cover Page with EventScribe Branding
    brand_p = doc.add_paragraph()
    brand_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    brand_p.paragraph_format.space_before = Pt(36)
    brand_run = brand_p.add_run("EventScribe")
    brand_run.bold = True
    brand_run.font.size = Pt(28)
    brand_run.font.color.rgb = PRIMARY_RGB

    tag_p = doc.add_paragraph()
    tag_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tag_run = tag_p.add_run("Post-Event Workshop Report")
    tag_run.font.size = Pt(13)
    tag_run.font.color.rgb = MUTED_RGB

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(36)
    title_run = title_p.add_run(_safe_text(report.title, workshop.title))
    title_run.bold = True
    title_run.font.size = Pt(20)
    title_run.font.color.rgb = BODY_RGB

    if _safe_text(workshop.subtitle):
        sub_p = doc.add_paragraph()
        sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub_run = sub_p.add_run(_safe_text(workshop.subtitle))
        sub_run.italic = True
        sub_run.font.size = Pt(12)
        sub_run.font.color.rgb = MUTED_RGB

    meta_lines = [
        _safe_text(workshop.institution_name),
        _safe_text(workshop.organizer_department),
        _format_date_range(workshop.start_date, workshop.end_date),
        _safe_text(workshop.venue),
        f"Report Version {report.version}  |  Status: {report.status.title()}",
        f"Generated: {datetime.now(timezone.utc).strftime('%d %B %Y')}",
    ]
    meta_block = doc.add_paragraph()
    meta_block.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_block.paragraph_format.space_before = Pt(42)
    for line in [m for m in meta_lines if m]:
        r = meta_block.add_run(line + "\n")
        r.font.size = Pt(10.5)
        r.font.color.rgb = MUTED_RGB

    doc.add_page_break()

    # 2. Executive Summary
    _add_section_heading(doc, "Executive Summary")
    _add_narrative_paragraphs(doc, sections_data.get("executive_summary"))

    # 3. Background and Objectives
    _add_section_heading(doc, "Background and Objectives")
    _add_narrative_paragraphs(doc, sections_data.get("background_and_objectives"))

    # 4. Event Details
    _add_section_heading(doc, "Event Details")
    detail_candidates = [
        ("Workshop Title", workshop.title),
        ("Subtitle", workshop.subtitle),
        ("Category", workshop.category),
        ("Organizer Department", workshop.organizer_department),
        ("Institution", workshop.institution_name),
        ("Venue", workshop.venue),
        ("Mode", workshop.mode),
        ("Dates", _format_date_range(workshop.start_date, workshop.end_date)),
        ("Target Audience", workshop.target_audience),
    ]
    detail_rows = [[k, _safe_text(v)] for k, v in detail_candidates if _safe_text(v)]
    if detail_rows:
        _add_styled_table(doc, ["Field", "Details"], detail_rows)
    else:
        _add_narrative_paragraphs(doc, None)

    # 5. Speaker Profiles
    _add_section_heading(doc, "Speaker Profiles")
    polished_map: Dict[int, str] = {}
    for item in sections_data.get("speaker_bios") or []:
        if isinstance(item, dict) and isinstance(item.get("speaker_id"), int):
            polished_map[item["speaker_id"]] = _safe_text(item.get("polished_bio"))

    if not speakers:
        _add_narrative_paragraphs(doc, None)
    else:
        for sp in speakers:
            sp_heading = doc.add_paragraph()
            sp_heading.paragraph_format.space_after = Pt(2)
            name_run = sp_heading.add_run(sp.name)
            name_run.bold = True
            name_run.font.size = Pt(11)
            name_run.font.color.rgb = PRIMARY_RGB

            role_parts = [p for p in (_safe_text(sp.title), _safe_text(sp.organization)) if p]
            if role_parts:
                role_run = sp_heading.add_run(f" — {', '.join(role_parts)}")
                role_run.font.size = Pt(10)
                role_run.font.color.rgb = MUTED_RGB

            if _safe_text(sp.expertise):
                exp_p = doc.add_paragraph()
                exp_p.paragraph_format.space_after = Pt(2)
                exp_r = exp_p.add_run(f"Expertise: {_safe_text(sp.expertise)}")
                exp_r.italic = True
                exp_r.font.size = Pt(9.5)
                exp_r.font.color.rgb = MUTED_RGB

            bio_text = polished_map.get(sp.id) or _safe_text(sp.bio) or "Profile details not provided."
            _add_narrative_paragraphs(doc, bio_text)

    # 6. Schedule
    _add_section_heading(doc, "Schedule")
    if not sessions:
        _add_narrative_paragraphs(doc, None)
    else:
        sched_rows: List[List[str]] = []
        for sess in sessions:
            time_str = f"{_format_dt(sess.start_time)} – {ensure_utc(sess.end_time).strftime('%H:%M UTC')}"
            sched_rows.append(
                [
                    time_str,
                    _safe_text(sess.title),
                    _safe_text(sess.session_type).title(),
                    _safe_text(sess.speaker_name, "—"),
                    _safe_text(sess.location, "—"),
                ]
            )
        _add_styled_table(
            doc,
            ["Time", "Session Title", "Type", "Speaker", "Location"],
            sched_rows,
        )

    # 7. Participation Statistics
    _add_section_heading(doc, "Participation Statistics")
    total_participants = int(stats.get("total_participants", 0))
    if total_participants == 0:
        _add_narrative_paragraphs(doc, None)
    else:
        summary_rows = [
            ["Total Participants", str(total_participants)],
            ["Registered", str(int(stats.get("registered_count", 0)))],
            ["Attended", str(int(stats.get("attended_count", 0)))],
            ["Attendance Rate", f"{float(stats.get('attendance_rate', 0.0)):.2f}%"],
        ]
        _add_styled_table(doc, ["Metric", "Value"], summary_rows)

        dept_breakdown = stats.get("breakdown_by_department") or []
        if dept_breakdown:
            dept_rows = [
                [
                    _safe_text(item.get("label"), "Unspecified"),
                    str(int(item.get("registered", 0))),
                    str(int(item.get("attended", 0))),
                    f"{float(item.get('attendance_rate', 0.0)):.2f}%",
                ]
                for item in dept_breakdown
            ]
            _add_styled_table(
                doc,
                ["Department", "Registered", "Attended", "Attendance Rate"],
                dept_rows,
            )

        if charts.get("department_attendance"):
            chart_p = doc.add_paragraph()
            chart_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            chart_p.add_run().add_picture(
                io.BytesIO(charts["department_attendance"]),
                width=Inches(5.8),
            )

    # 8. Feedback Analysis
    _add_section_heading(doc, "Feedback Analysis")
    fb_count = int(stats.get("feedback_count", 0))
    if fb_count == 0:
        _add_narrative_paragraphs(doc, None)
    else:
        avgs = stats.get("average_ratings") or {}
        fb_rows = [
            ["Total Feedback Responses", str(fb_count)],
            ["Responses with Comments", str(int(stats.get("feedback_comment_count", 0)))],
            ["Recommendation Rate", f"{float(stats.get('recommendation_rate', 0.0)):.2f}%"],
            ["Overall Rating Average", f"{float(avgs.get('overall', 0.0)):.2f} / 5.00"],
            ["Content Rating Average", f"{float(avgs.get('content', 0.0)):.2f} / 5.00"],
            ["Speaker Rating Average", f"{float(avgs.get('speaker', 0.0)):.2f} / 5.00"],
            ["Organization Rating Average", f"{float(avgs.get('organization', 0.0)):.2f} / 5.00"],
            ["Combined Category Average", f"{float(avgs.get('combined_average', 0.0)):.2f} / 5.00"],
        ]
        _add_styled_table(doc, ["Feedback Metric", "Value"], fb_rows)

        for chart_key in ("category_averages", "rating_distribution"):
            if charts.get(chart_key):
                cp = doc.add_paragraph()
                cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cp.add_run().add_picture(io.BytesIO(charts[chart_key]), width=Inches(5.6))

    if _safe_text(sections_data.get("feedback_themes")):
        _add_narrative_paragraphs(doc, sections_data.get("feedback_themes"))

    # 9. Key Outcomes
    _add_section_heading(doc, "Key Outcomes")
    _add_narrative_paragraphs(doc, sections_data.get("key_outcomes"))

    # 10. Recommendations
    _add_section_heading(doc, "Recommendations")
    _add_narrative_paragraphs(doc, sections_data.get("recommendations"))

    # 11. Conclusion
    _add_section_heading(doc, "Conclusion")
    _add_narrative_paragraphs(doc, sections_data.get("conclusion"))

    # 12. Approval Signature Block
    _add_section_heading(doc, "Approval Signature Block")
    sig_name = _safe_text(report.signatory_name)
    sig_title = _safe_text(report.signatory_title)

    sig_p = doc.add_paragraph()
    sig_p.paragraph_format.space_before = Pt(18)
    sig_p.add_run("Signature: ______________________________________\n\n")
    if sig_name:
        sig_p.add_run(f"Name: {sig_name}\n")
    else:
        sig_p.add_run("Name: __________________________________________\n")
    if sig_title:
        sig_p.add_run(f"Title / Role: {sig_title}\n")
    else:
        sig_p.add_run("Title / Role: ___________________________________\n")
    sig_p.add_run("Date: ___________________________________________")

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def _ensure_pdf_fonts_registered() -> None:
    """Register bundled DejaVu Sans Unicode fonts with ReportLab once."""
    registered = set(pdfmetrics.getRegisteredFontNames())
    if PDF_FONT_REGULAR not in registered:
        pdfmetrics.registerFont(TTFont(PDF_FONT_REGULAR, str(FONT_DIR / "DejaVuSans.ttf")))
    if PDF_FONT_BOLD not in registered:
        pdfmetrics.registerFont(TTFont(PDF_FONT_BOLD, str(FONT_DIR / "DejaVuSans-Bold.ttf")))
    if PDF_FONT_ITALIC not in registered:
        pdfmetrics.registerFont(
            TTFont(PDF_FONT_ITALIC, str(FONT_DIR / "DejaVuSans-Oblique.ttf"))
        )
    registerFontFamily(
        PDF_FONT_REGULAR,
        normal=PDF_FONT_REGULAR,
        bold=PDF_FONT_BOLD,
        italic=PDF_FONT_ITALIC,
        boldItalic=PDF_FONT_BOLD,
    )


class _EventScribeNumberedCanvas(rl_canvas.Canvas):
    """ReportLab canvas adding footer branding and 'Page X of Y' with DejaVu Sans."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[Dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, total_pages: int) -> None:
        self.saveState()
        page_width, _ = A4
        self.setStrokeColor(RL_GRID)
        self.setLineWidth(0.5)
        self.line(54, 42, page_width - 54, 42)
        self.setFont(PDF_FONT_REGULAR, 8.5)
        self.setFillColor(RL_MUTED)
        self.drawString(54, 28, "Generated by EventScribe")
        self.drawRightString(page_width - 54, 28, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def _pdf_escape(value: Any, default: str = "") -> str:
    """Escape &, <, > for ReportLab Paragraph XML and preserve line breaks."""
    text = _safe_text(value, default=default)
    return xml_escape(text).replace("\n", "<br/>")


def _pdf_styles() -> Dict[str, ParagraphStyle]:
    """Create ReportLab paragraph styles backed strictly by bundled DejaVu Sans."""
    return {
        "brand": ParagraphStyle(
            "ESBrand",
            fontName=PDF_FONT_BOLD,
            fontSize=26,
            leading=32,
            alignment=TA_CENTER,
            textColor=RL_PRIMARY,
        ),
        "tagline": ParagraphStyle(
            "ESTagline",
            fontName=PDF_FONT_REGULAR,
            fontSize=12.5,
            leading=18,
            alignment=TA_CENTER,
            textColor=RL_MUTED,
        ),
        "cover_title": ParagraphStyle(
            "ESCoverTitle",
            fontName=PDF_FONT_BOLD,
            fontSize=19,
            leading=25,
            alignment=TA_CENTER,
            textColor=RL_BODY,
        ),
        "cover_sub": ParagraphStyle(
            "ESCoverSub",
            fontName=PDF_FONT_ITALIC,
            fontSize=11.5,
            leading=16,
            alignment=TA_CENTER,
            textColor=RL_MUTED,
        ),
        "cover_meta": ParagraphStyle(
            "ESCoverMeta",
            fontName=PDF_FONT_REGULAR,
            fontSize=10,
            leading=16,
            alignment=TA_CENTER,
            textColor=RL_MUTED,
        ),
        "h1": ParagraphStyle(
            "ESH1",
            fontName=PDF_FONT_BOLD,
            fontSize=13.5,
            leading=18,
            textColor=RL_PRIMARY,
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "ESBody",
            fontName=PDF_FONT_REGULAR,
            fontSize=10,
            leading=14.5,
            alignment=TA_LEFT,
            textColor=RL_BODY,
            spaceAfter=6,
        ),
        "muted": ParagraphStyle(
            "ESMuted",
            fontName=PDF_FONT_ITALIC,
            fontSize=9.5,
            leading=13.5,
            textColor=RL_MUTED,
            spaceAfter=6,
        ),
        "speaker_name": ParagraphStyle(
            "ESSpeakerName",
            fontName=PDF_FONT_BOLD,
            fontSize=10.5,
            leading=14,
            textColor=RL_PRIMARY,
            spaceBefore=6,
            spaceAfter=2,
            keepWithNext=True,
        ),
        "cell_hdr": ParagraphStyle(
            "ESCellHdr",
            fontName=PDF_FONT_BOLD,
            fontSize=9,
            leading=12,
            textColor=colors.white,
        ),
        "cell": ParagraphStyle(
            "ESCell",
            fontName=PDF_FONT_REGULAR,
            fontSize=9,
            leading=12.5,
            textColor=RL_BODY,
        ),
    }


def _pdf_add_narrative(
    story: List[Any],
    text: Optional[str],
    styles: Dict[str, ParagraphStyle],
) -> None:
    cleaned = _safe_text(text)
    if not cleaned:
        story.append(Paragraph("No data available.", styles["muted"]))
        return
    for block in cleaned.split("\n\n"):
        para_text = block.strip()
        if para_text:
            story.append(Paragraph(_pdf_escape(para_text), styles["body"]))


def _pdf_add_table(
    story: List[Any],
    headers: List[str],
    rows: List[List[str]],
    col_widths: List[float],
    styles: Dict[str, ParagraphStyle],
) -> None:
    table_data: List[List[Paragraph]] = [
        [Paragraph(_pdf_escape(h), styles["cell_hdr"]) for h in headers]
    ]
    for row in rows:
        table_data.append(
            [Paragraph(_pdf_escape(cell), styles["cell"]) for cell in row]
        )

    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), RL_PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, RL_GRID),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    for r_idx in range(1, len(table_data)):
        if r_idx % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), RL_STRIPE))
    table.setStyle(TableStyle(style_cmds))
    story.append(table)
    story.append(Spacer(1, 10))


def _pdf_add_chart(story: List[Any], png_bytes: Optional[bytes], max_width: float) -> None:
    if not png_bytes:
        return
    with PILImage.open(io.BytesIO(png_bytes)) as im:
        px_w, px_h = im.size
    if px_w <= 0 or px_h <= 0:
        return
    width = min(max_width, 420.0)
    height = width * (px_h / px_w)
    max_height = 240.0
    if height > max_height:
        height = max_height
        width = height * (px_w / px_h)
    img = RLImage(io.BytesIO(png_bytes), width=width, height=height)
    img.hAlign = "CENTER"
    story.append(img)
    story.append(Spacer(1, 10))


def build_pdf_report_bytes(
    report: Report,
    workshop: Workshop,
    speakers: Sequence[Speaker],
    sessions: Sequence[WorkshopSession],
) -> bytes:
    """
    Build a formal EventScribe PDF report in memory using ReportLab and bundled DejaVu Sans.

    Uses only report.sections and frozen report.stats_snapshot (never recomputes stats).
    """
    _ensure_pdf_fonts_registered()
    sections_data: Dict[str, Any] = report.sections or {}
    stats: Dict[str, Any] = report.stats_snapshot or {}
    charts = generate_report_charts(stats)
    styles = _pdf_styles()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=58,
        title=_safe_text(report.title, workshop.title),
        author="EventScribe",
    )
    usable_w = doc.width  # ~487 pt
    story: List[Any] = []

    # 1. Cover Page with EventScribe Branding
    story.append(Spacer(1, 48))
    story.append(Paragraph("EventScribe", styles["brand"]))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Post-Event Workshop Report", styles["tagline"]))
    story.append(Spacer(1, 36))
    story.append(
        Paragraph(
            _pdf_escape(_safe_text(report.title, workshop.title)),
            styles["cover_title"],
        )
    )
    if _safe_text(workshop.subtitle):
        story.append(Spacer(1, 8))
        story.append(Paragraph(_pdf_escape(workshop.subtitle), styles["cover_sub"]))

    meta_lines = [
        _safe_text(workshop.institution_name),
        _safe_text(workshop.organizer_department),
        _format_date_range(workshop.start_date, workshop.end_date),
        _safe_text(workshop.venue),
        f"Report Version {report.version}  |  Status: {report.status.title()}",
        f"Generated: {datetime.now(timezone.utc).strftime('%d %B %Y')}",
    ]
    clean_meta = [m for m in meta_lines if m]
    if clean_meta:
        story.append(Spacer(1, 40))
        story.append(
            Paragraph(
                "<br/>".join(_pdf_escape(line) for line in clean_meta),
                styles["cover_meta"],
            )
        )
    story.append(PageBreak())

    # 2. Executive Summary
    story.append(Paragraph("Executive Summary", styles["h1"]))
    _pdf_add_narrative(story, sections_data.get("executive_summary"), styles)

    # 3. Background and Objectives
    story.append(Paragraph("Background and Objectives", styles["h1"]))
    _pdf_add_narrative(story, sections_data.get("background_and_objectives"), styles)

    # 4. Event Details
    story.append(Paragraph("Event Details", styles["h1"]))
    detail_candidates = [
        ("Workshop Title", workshop.title),
        ("Subtitle", workshop.subtitle),
        ("Category", workshop.category),
        ("Organizer Department", workshop.organizer_department),
        ("Institution", workshop.institution_name),
        ("Venue", workshop.venue),
        ("Mode", workshop.mode),
        ("Dates", _format_date_range(workshop.start_date, workshop.end_date)),
        ("Target Audience", workshop.target_audience),
    ]
    detail_rows = [[k, _safe_text(v)] for k, v in detail_candidates if _safe_text(v)]
    if detail_rows:
        _pdf_add_table(
            story,
            ["Field", "Details"],
            detail_rows,
            [usable_w * 0.30, usable_w * 0.70],
            styles,
        )
    else:
        _pdf_add_narrative(story, None, styles)

    # 5. Speaker Profiles
    story.append(Paragraph("Speaker Profiles", styles["h1"]))
    polished_map: Dict[int, str] = {}
    for item in sections_data.get("speaker_bios") or []:
        if isinstance(item, dict) and isinstance(item.get("speaker_id"), int):
            polished_map[item["speaker_id"]] = _safe_text(item.get("polished_bio"))

    if not speakers:
        _pdf_add_narrative(story, None, styles)
    else:
        for sp in speakers:
            role_parts = [p for p in (_safe_text(sp.title), _safe_text(sp.organization)) if p]
            heading_line = _pdf_escape(sp.name)
            if role_parts:
                heading_line += f" — {_pdf_escape(', '.join(role_parts))}"
            story.append(Paragraph(heading_line, styles["speaker_name"]))

            if _safe_text(sp.expertise):
                story.append(
                    Paragraph(
                        f"Expertise: {_pdf_escape(sp.expertise)}",
                        styles["muted"],
                    )
                )

            bio_text = (
                polished_map.get(sp.id)
                or _safe_text(sp.bio)
                or "Profile details not provided."
            )
            _pdf_add_narrative(story, bio_text, styles)

    # 6. Schedule
    story.append(Paragraph("Schedule", styles["h1"]))
    if not sessions:
        _pdf_add_narrative(story, None, styles)
    else:
        sched_rows: List[List[str]] = []
        for sess in sessions:
            time_str = (
                f"{_format_dt(sess.start_time)} – "
                f"{ensure_utc(sess.end_time).strftime('%H:%M UTC')}"
            )
            sched_rows.append(
                [
                    time_str,
                    _safe_text(sess.title),
                    _safe_text(sess.session_type).title(),
                    _safe_text(sess.speaker_name, "—"),
                    _safe_text(sess.location, "—"),
                ]
            )
        _pdf_add_table(
            story,
            ["Time", "Session Title", "Type", "Speaker", "Location"],
            sched_rows,
            [
                usable_w * 0.24,
                usable_w * 0.30,
                usable_w * 0.12,
                usable_w * 0.18,
                usable_w * 0.16,
            ],
            styles,
        )

    # 7. Participation Statistics
    story.append(Paragraph("Participation Statistics", styles["h1"]))
    total_participants = int(stats.get("total_participants", 0))
    if total_participants == 0:
        _pdf_add_narrative(story, None, styles)
    else:
        summary_rows = [
            ["Total Participants", str(total_participants)],
            ["Registered", str(int(stats.get("registered_count", 0)))],
            ["Attended", str(int(stats.get("attended_count", 0)))],
            ["Attendance Rate", f"{float(stats.get('attendance_rate', 0.0)):.2f}%"],
        ]
        _pdf_add_table(
            story,
            ["Metric", "Value"],
            summary_rows,
            [usable_w * 0.55, usable_w * 0.45],
            styles,
        )

        dept_breakdown = stats.get("breakdown_by_department") or []
        if dept_breakdown:
            dept_rows = [
                [
                    _safe_text(item.get("label"), "Unspecified"),
                    str(int(item.get("registered", 0))),
                    str(int(item.get("attended", 0))),
                    f"{float(item.get('attendance_rate', 0.0)):.2f}%",
                ]
                for item in dept_breakdown
            ]
            _pdf_add_table(
                story,
                ["Department", "Registered", "Attended", "Attendance Rate"],
                dept_rows,
                [
                    usable_w * 0.40,
                    usable_w * 0.18,
                    usable_w * 0.18,
                    usable_w * 0.24,
                ],
                styles,
            )

        _pdf_add_chart(story, charts.get("department_attendance"), usable_w)

    # 8. Feedback Analysis
    story.append(Paragraph("Feedback Analysis", styles["h1"]))
    fb_count = int(stats.get("feedback_count", 0))
    if fb_count == 0:
        _pdf_add_narrative(story, None, styles)
    else:
        avgs = stats.get("average_ratings") or {}
        fb_rows = [
            ["Total Feedback Responses", str(fb_count)],
            ["Responses with Comments", str(int(stats.get("feedback_comment_count", 0)))],
            ["Recommendation Rate", f"{float(stats.get('recommendation_rate', 0.0)):.2f}%"],
            ["Overall Rating Average", f"{float(avgs.get('overall', 0.0)):.2f} / 5.00"],
            ["Content Rating Average", f"{float(avgs.get('content', 0.0)):.2f} / 5.00"],
            ["Speaker Rating Average", f"{float(avgs.get('speaker', 0.0)):.2f} / 5.00"],
            ["Organization Rating Average", f"{float(avgs.get('organization', 0.0)):.2f} / 5.00"],
            ["Combined Category Average", f"{float(avgs.get('combined_average', 0.0)):.2f} / 5.00"],
        ]
        _pdf_add_table(
            story,
            ["Feedback Metric", "Value"],
            fb_rows,
            [usable_w * 0.55, usable_w * 0.45],
            styles,
        )
        _pdf_add_chart(story, charts.get("category_averages"), usable_w)
        _pdf_add_chart(story, charts.get("rating_distribution"), usable_w)

    if _safe_text(sections_data.get("feedback_themes")):
        _pdf_add_narrative(story, sections_data.get("feedback_themes"), styles)

    # 9. Key Outcomes
    story.append(Paragraph("Key Outcomes", styles["h1"]))
    _pdf_add_narrative(story, sections_data.get("key_outcomes"), styles)

    # 10. Recommendations
    story.append(Paragraph("Recommendations", styles["h1"]))
    _pdf_add_narrative(story, sections_data.get("recommendations"), styles)

    # 11. Conclusion
    story.append(Paragraph("Conclusion", styles["h1"]))
    _pdf_add_narrative(story, sections_data.get("conclusion"), styles)

    # 12. Approval Signature Block
    story.append(Paragraph("Approval Signature Block", styles["h1"]))
    sig_name = _safe_text(report.signatory_name)
    sig_title = _safe_text(report.signatory_title)
    sig_lines = [
        "",
        "Signature: ______________________________________",
        "",
        f"Name: {_pdf_escape(sig_name)}" if sig_name else "Name: __________________________________________",
        (
            f"Title / Role: {_pdf_escape(sig_title)}"
            if sig_title
            else "Title / Role: ___________________________________"
        ),
        "Date: ___________________________________________",
    ]
    story.append(Paragraph("<br/>".join(sig_lines), styles["body"]))

    doc.build(story, canvasmaker=_EventScribeNumberedCanvas)
    return buf.getvalue()
