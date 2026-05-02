# -*- coding: utf-8 -*-
from __future__ import annotations

from io import BytesIO
from typing import Any

from docx import Document
from docx.shared import Pt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

DOCX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
PDF_CONTENT_TYPE = "application/pdf"
MD_CONTENT_TYPE = "text/markdown; charset=utf-8"


def _decode(markdown_bytes: bytes) -> str:
    return markdown_bytes.decode("utf-8", errors="replace")


def _clean_text(text: Any) -> str:
    value = "" if text is None else str(text)
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .strip()
    )


def _strip_markdown_inline(text: str) -> str:
    value = str(text or "")
    for token in ("**", "__", "`"):
        value = value.replace(token, "")
    return value.strip()


def _is_table_separator(line: str) -> bool:
    s = line.strip()
    if not s.startswith("|") or not s.endswith("|"):
        return False
    body = s.strip("|").replace(" ", "")
    return bool(body) and all(ch in "-:|" for ch in body)


def _parse_table(lines: list[str], start: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    i = start
    while i < len(lines):
        line = lines[i].strip()
        if not (line.startswith("|") and line.endswith("|")):
            break
        if not _is_table_separator(line):
            rows.append([c.strip() for c in line.strip("|").split("|")])
        i += 1
    return rows, i


def _is_numbered_line(stripped: str) -> bool:
    token = stripped.split(". ", 1)[0]
    return token.isdigit() and ". " in stripped


def markdown_to_docx(markdown_bytes: bytes, *, title: str | None = None) -> bytes:
    text = _decode(markdown_bytes)
    lines = text.splitlines()

    doc = Document()
    styles = doc.styles
    styles["Normal"].font.name = "Calibri"
    styles["Normal"].font.size = Pt(10)

    if title:
        doc.add_heading(title, level=0)

    in_code = False
    code_lines: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()

        if stripped.startswith("```"):
            if not in_code:
                in_code = True
                code_lines = []
            else:
                in_code = False
                if code_lines:
                    p = doc.add_paragraph()
                    run = p.add_run("\n".join(code_lines))
                    run.font.name = "Consolas"
                    run.font.size = Pt(8)
            i += 1
            continue

        if in_code:
            code_lines.append(line)
            i += 1
            continue

        if not stripped:
            doc.add_paragraph("")
            i += 1
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            rows, next_i = _parse_table(lines, i)
            if rows:
                max_cols = max(len(r) for r in rows)
                table = doc.add_table(rows=len(rows), cols=max_cols)
                table.style = "Table Grid"
                for r_idx, row in enumerate(rows):
                    for c_idx in range(max_cols):
                        cell_text = row[c_idx] if c_idx < len(row) else ""
                        table.cell(r_idx, c_idx).text = _strip_markdown_inline(cell_text)
                i = next_i
                continue

        if stripped.startswith("# "):
            doc.add_heading(_strip_markdown_inline(stripped[2:]), level=1)
        elif stripped.startswith("## "):
            doc.add_heading(_strip_markdown_inline(stripped[3:]), level=2)
        elif stripped.startswith("### "):
            doc.add_heading(_strip_markdown_inline(stripped[4:]), level=3)
        elif stripped.startswith("#### "):
            doc.add_heading(_strip_markdown_inline(stripped[5:]), level=4)
        elif stripped.startswith("- "):
            doc.add_paragraph(_strip_markdown_inline(stripped[2:]), style="List Bullet")
        elif _is_numbered_line(stripped):
            doc.add_paragraph(_strip_markdown_inline(stripped), style="List Number")
        elif stripped.startswith(">"):
            p = doc.add_paragraph()
            run = p.add_run(_strip_markdown_inline(stripped.lstrip("> ").strip()))
            run.italic = True
        else:
            doc.add_paragraph(_strip_markdown_inline(stripped))
        i += 1

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def markdown_to_pdf(markdown_bytes: bytes, *, title: str | None = None) -> bytes:
    text = _decode(markdown_bytes)
    lines = text.splitlines()

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="SmallCode",
            parent=styles["Code"],
            fontSize=7,
            leading=9,
        )
    )

    story: list[Any] = []
    if title:
        story.append(Paragraph(_clean_text(title), styles["Title"]))
        story.append(Spacer(1, 12))

    in_code = False
    code_lines: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()

        if stripped.startswith("```"):
            if not in_code:
                in_code = True
                code_lines = []
            else:
                in_code = False
                if code_lines:
                    story.append(Preformatted("\n".join(code_lines), styles["SmallCode"]))
                    story.append(Spacer(1, 6))
            i += 1
            continue

        if in_code:
            code_lines.append(line)
            i += 1
            continue

        if not stripped:
            story.append(Spacer(1, 6))
            i += 1
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            rows, next_i = _parse_table(lines, i)
            if rows:
                clean_rows = [
                    [_strip_markdown_inline(str(cell)) for cell in row]
                    for row in rows
                ]
                table = Table(clean_rows, repeatRows=1)
                table.setStyle(
                    TableStyle(
                        [
                            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("FONTSIZE", (0, 0), (-1, -1), 7),
                        ]
                    )
                )
                story.append(table)
                story.append(Spacer(1, 8))
                i = next_i
                continue

        if stripped.startswith("# "):
            story.append(
                Paragraph(_clean_text(_strip_markdown_inline(stripped[2:])), styles["Title"])
            )
        elif stripped.startswith("## "):
            story.append(
                Paragraph(_clean_text(_strip_markdown_inline(stripped[3:])), styles["Heading1"])
            )
        elif stripped.startswith("### "):
            story.append(
                Paragraph(_clean_text(_strip_markdown_inline(stripped[4:])), styles["Heading2"])
            )
        elif stripped.startswith("#### "):
            story.append(
                Paragraph(_clean_text(_strip_markdown_inline(stripped[5:])), styles["Heading3"])
            )
        elif stripped.startswith("- "):
            story.append(
                Paragraph(
                    "• " + _clean_text(_strip_markdown_inline(stripped[2:])),
                    styles["BodyText"],
                )
            )
        elif stripped.startswith(">"):
            story.append(
                Paragraph(
                    "<i>"
                    + _clean_text(_strip_markdown_inline(stripped.lstrip("> ").strip()))
                    + "</i>",
                    styles["BodyText"],
                )
            )
        else:
            story.append(
                Paragraph(_clean_text(_strip_markdown_inline(stripped)), styles["BodyText"])
            )

        story.append(Spacer(1, 4))
        i += 1

    doc.build(story)
    return buf.getvalue()


def export_document_variants(
    *,
    base_name: str,
    markdown_bytes: bytes,
    title: str | None = None,
    include_markdown: bool = True,
) -> dict[str, tuple[bytes, str]]:
    output: dict[str, tuple[bytes, str]] = {}

    if include_markdown:
        output[f"{base_name}.md"] = (markdown_bytes, MD_CONTENT_TYPE)

    output[f"{base_name}.docx"] = (
        markdown_to_docx(markdown_bytes, title=title),
        DOCX_CONTENT_TYPE,
    )
    output[f"{base_name}.pdf"] = (
        markdown_to_pdf(markdown_bytes, title=title),
        PDF_CONTENT_TYPE,
    )
    return output
