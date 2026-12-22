"""
reports/pdf_generator.py
------------------------
Exports a Pandas DataFrame as a formatted A4 PDF report
using ReportLab.
"""

import os
from datetime import datetime

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
)
from reportlab.lib.enums import TA_CENTER

from config.settings import EXPORTS_DIR


def export_pdf(df: pd.DataFrame, title: str, filename: str = None) -> str:
    """
    Write df to an A4 PDF.  Returns the absolute path of the saved file.
    """
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    if filename is None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{stamp}.pdf"
    out_path = os.path.join(EXPORTS_DIR, filename)

    doc = SimpleDocTemplate(
        out_path,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    styles = getSampleStyleSheet()
    story = []

    # Title
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontSize=16,
        spaceAfter=4,
        alignment=TA_CENTER,
    )
    story.append(Paragraph("Haramaya University", title_style))
    story.append(Paragraph("Automated Attendance System", styles["Normal"]))
    story.append(Paragraph(title, styles["Heading2"]))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}",
        styles["Normal"],
    ))
    story.append(Spacer(1, 0.5 * cm))

    if df.empty:
        story.append(Paragraph("No data to display.", styles["Normal"]))
    else:
        # Build table
        headers = list(df.columns)
        data = [headers] + df.astype(str).values.tolist()

        col_width = (A4[0] - 3 * cm) / len(headers)
        col_widths = [col_width] * len(headers)

        tbl = Table(data, colWidths=col_widths, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a73e8")),
            ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
            ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",   (0, 0), (-1, 0), 8),
            ("FONTSIZE",   (0, 1), (-1, -1), 7),
            ("BACKGROUND", (0, 1), (-1, -1), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#f1f3f4")]),
            ("GRID",       (0, 0), (-1, -1), 0.4, colors.HexColor("#e0e0e0")),
            ("ALIGN",      (0, 0), (-1, -1), "LEFT"),
            ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
            ("PADDING",    (0, 0), (-1, -1), 4),
            ("LEFTPADDING",(0, 0), (-1, -1), 6),
        ]))
        story.append(tbl)

    story.append(Spacer(1, 1 * cm))
    story.append(Paragraph(
        f"Total records: {len(df)}",
        styles["Normal"],
    ))

    doc.build(story)
    return out_path


def export_csv(df: pd.DataFrame, filename: str = None) -> str:
    """Write df to a CSV file. Returns the absolute path."""
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    if filename is None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{stamp}.csv"
    out_path = os.path.join(EXPORTS_DIR, filename)
    df.to_csv(out_path, index=False)
    return out_path
