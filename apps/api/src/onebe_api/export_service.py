"""Course export ZIP packager, manifest builder, and download service (E13-S02/S03, E14)."""

from __future__ import annotations

import hashlib
import html
import io
import json
import textwrap
import threading
import zipfile
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

from fastapi import Request
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.audit import build_entry
from onebe_api.courses import (
    CourseError,
    CourseNotFoundError,
    CourseStateError,
    ExportNotFoundError,
)
from onebe_api.engine.types import ACTIVE_RUN_STATUSES
from onebe_api.game_packs import GamePack, GamePackRegistry
from onebe_api.media_service import MediaService
from onebe_api.models import (
    AssessmentItemRow,
    CourseRow,
    ExportJobRow,
    LessonRow,
    MediaAssetRow,
    RunRow,
    new_id,
    utcnow,
)
from onebe_api.schemas import validate_document
from onebe_api.security import User
from onebe_api.storage import ObjectStorage

_EXPORT_TTL = timedelta(days=7)
_FIXED_ZIP_DT = (2026, 1, 1, 0, 0, 0)


class ExportExpiredError(CourseError):
    """Raised when an export download link has expired or its archive is missing."""


def _iso_utc(dt: datetime) -> str:
    value = dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _pdf_escape(text: str) -> str:
    normalized = (
        text.replace("\u2014", "--")
        .replace("\u2013", "-")
        .replace("\u2192", "->")
        .replace("\u2022", "*")
    )
    ascii_text = normalized.encode("latin-1", "replace").decode("latin-1")
    return ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf_document(
    *,
    title: str,
    subtitle: str,
    lines: Sequence[str],
    footer: str,
) -> bytes:
    """Build a valid multi-page PDF 1.4 handout or slide-deck document using Type1 Helvetica."""
    wrapped: list[tuple[bool, str]] = [
        (True, chunk) for chunk in textwrap.wrap(title.strip(), width=50) or ["ONEBE"]
    ]
    if subtitle.strip():
        for chunk in textwrap.wrap(subtitle.strip(), width=76):
            wrapped.append((False, chunk))
    wrapped.append((False, ""))
    for line in lines:
        stripped = line.rstrip()
        if not stripped:
            wrapped.append((False, ""))
            continue
        is_heading = stripped.startswith("# ") or stripped.startswith("## ")
        clean = stripped.lstrip("# ").strip()
        for chunk in textwrap.wrap(clean, width=78) or [""]:
            wrapped.append((is_heading, chunk))

    lines_per_page = 38
    pages = [
        wrapped[idx : idx + lines_per_page]
        for idx in range(0, max(1, len(wrapped)), lines_per_page)
    ]

    # Object allocation:
    # 1: Catalog, 2: Pages, 3: Font Regular (Helvetica), 4: Font Bold (Helvetica-Bold),
    # then pairs of (Page, ContentStream) starting at 5.
    objects: list[bytes] = []
    page_ids = [5 + i * 2 for i in range(len(pages))]
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [ {kids} ] /Count {len(pages)} >>".encode("latin-1"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    for page_idx, page_lines in enumerate(pages):
        page_obj_id = 5 + page_idx * 2
        content_obj_id = page_obj_id + 1
        stream_cmds: list[str] = ["BT"]
        y = 748
        for is_bold, content_line in page_lines:
            font = "/F2" if is_bold else "/F1"
            size = 13 if is_bold else 10
            stream_cmds.append(f"{font} {size} Tf")
            stream_cmds.append(f"1 0 0 1 54 {y} Tm ({_pdf_escape(content_line)}) Tj")
            y -= 16
        footer_text = f"{footer} — Page {page_idx + 1} of {len(pages)}"
        footer_chunks = textwrap.wrap(footer_text, width=96) or [""]
        footer_y = 48 if len(footer_chunks) > 1 else 36
        for f_line in footer_chunks[:3]:
            stream_cmds.append(f"/F1 8 Tf 1 0 0 1 54 {footer_y} Tm ({_pdf_escape(f_line)}) Tj")
            footer_y -= 11
        stream_cmds.append("ET")
        stream_bytes = "\n".join(stream_cmds).encode("latin-1")

        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {content_obj_id} 0 R >>"
            ).encode("latin-1")
        )
        objects.append(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream"
        )

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for obj_num, body in enumerate(objects, start=1):
        offsets.append(buf.tell())
        buf.write(f"{obj_num} 0 obj\n".encode("latin-1"))
        buf.write(body)
        buf.write(b"\nendobj\n")

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        (f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n").encode(
            "latin-1"
        )
    )
    return buf.getvalue()


def _slide_xml(title: str, bullets: Sequence[str], footer: str) -> bytes:
    esc = html.escape
    bullet_paras = []
    for line in bullets[:8]:
        bullet_paras.append(
            '<a:p><a:r><a:rPr lang="en-US" sz="1800" dirty="0">'
            '<a:solidFill><a:srgbClr val="1F2937"/></a:solidFill></a:rPr>'
            f"<a:t>{esc(line)}</a:t></a:r></a:p>"
        )
    if not bullet_paras:
        bullet_paras.append('<a:p><a:endParaRPr lang="en-US"/></a:p>')

    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree>"
        '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Title"/>'
        '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="title"/></p:nvPr>'
        '</p:nvSpPr><p:spPr><a:xfrm><a:off x="457200" y="365125"/>'
        '<a:ext cx="11277600" cy="914400"/></a:xfrm></p:spPr><p:txBody><a:bodyPr/>'
        f'<a:lstStyle/><a:p><a:r><a:rPr lang="en-US" sz="3200" b="1">'
        f'<a:solidFill><a:srgbClr val="111827"/></a:solidFill></a:rPr>'
        f"<a:t>{esc(title)}</a:t></a:r></a:p></p:txBody></p:sp>"
        '<p:sp><p:nvSpPr><p:cNvPr id="3" name="Body"/>'
        '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph idx="1"/></p:nvPr>'
        '</p:nvSpPr><p:spPr><a:xfrm><a:off x="457200" y="1463040"/>'
        '<a:ext cx="11277600" cy="4389120"/></a:xfrm></p:spPr><p:txBody><a:bodyPr/>'
        f"<a:lstStyle/>{''.join(bullet_paras)}</p:txBody></p:sp>"
        '<p:sp><p:nvSpPr><p:cNvPr id="4" name="Footer"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        '<p:spPr><a:xfrm><a:off x="457200" y="6126480"/><a:ext cx="11277600" cy="457200"/></a:xfrm>'
        "</p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:r>"
        '<a:rPr lang="en-US" sz="1000"><a:solidFill><a:srgbClr val="6B7280"/></a:solidFill>'
        f"</a:rPr><a:t>{esc(footer)}</a:t></a:r></a:p></p:txBody></p:sp>"
        "</p:spTree></p:cSld></p:sld>"
    )
    return xml.encode("utf-8")


def build_pptx_deck(slides: Sequence[tuple[str, Sequence[str]]], footer: str) -> bytes:
    """Build a valid OOXML `.pptx` presentation archive for a module."""
    buf = io.BytesIO()
    slide_items = list(slides) or [("Module Overview", ["No lesson slides generated."])]

    slide_overrides = "\n".join(
        f'  <Override PartName="/ppt/slides/slide{i}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(1, len(slide_items) + 1)
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        f"{slide_overrides}"
        "</Types>"
    ).encode()

    root_rels = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="rId1" Type="'
        b'http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        b'Target="ppt/presentation.xml"/>'
        b"</Relationships>"
    )

    pres_rel_rows = [
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" '
        'Target="slideMasters/slideMaster1.xml"/>',
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" '
        'Target="theme/theme1.xml"/>',
    ]
    sld_id_rows = []
    for idx in range(1, len(slide_items) + 1):
        rid = f"rId{idx + 2}"
        pres_rel_rows.append(
            f'<Relationship Id="{rid}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
            f'Target="slides/slide{idx}.xml"/>'
        )
        sld_id_rows.append(f'<p:sldId id="{255 + idx}" r:id="{rid}"/>')

    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{''.join(pres_rel_rows)}"
        "</Relationships>"
    ).encode()

    presentation_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        f"<p:sldIdLst>{''.join(sld_id_rows)}</p:sldIdLst>"
        '<p:sldSz cx="12192000" cy="6858000" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/>'
        "</p:presentation>"
    ).encode()

    slide_master = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        b'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        b'<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FAFAFA"/></a:solidFill>'
        b"<a:effectLst/></p:bgPr></p:bg><p:spTree>"
        b'<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        b"<p:grpSpPr/></p:spTree></p:cSld>"
        b'<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" '
        b'accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" '
        b'accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        b'<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
        b"</p:sldMaster>"
    )

    slide_master_rels = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="rId1" '
        b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" '
        b'Target="../slideLayouts/slideLayout1.xml"/>'
        b"</Relationships>"
    )

    slide_layout = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        b'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="titleAndObj">'
        b"<p:cSld><p:spTree>"
        b'<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        b"<p:grpSpPr/></p:spTree></p:cSld>"
        b"</p:sldLayout>"
    )

    slide_layout_rels = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="rId1" '
        b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" '
        b'Target="../slideMasters/slideMaster1.xml"/>'
        b"</Relationships>"
    )

    theme_xml = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="ONEBE">'
        b'<a:themeElements><a:clrScheme name="ONEBE">'
        b'<a:dk1><a:srgbClr val="111827"/></a:dk1><a:lt1><a:srgbClr val="FAFAFA"/></a:lt1>'
        b'<a:dk2><a:srgbClr val="1F2937"/></a:dk2><a:lt2><a:srgbClr val="F3F4F6"/></a:lt2>'
        b'<a:accent1><a:srgbClr val="FF5500"/></a:accent1>'
        b'<a:accent2><a:srgbClr val="0F766E"/></a:accent2>'
        b'<a:accent3><a:srgbClr val="D97706"/></a:accent3>'
        b'<a:accent4><a:srgbClr val="15803D"/></a:accent4>'
        b'<a:accent5><a:srgbClr val="1D4ED8"/></a:accent5>'
        b'<a:accent6><a:srgbClr val="6B7280"/></a:accent6>'
        b'<a:hlink><a:srgbClr val="FF5500"/></a:hlink>'
        b'<a:folHlink><a:srgbClr val="9A3412"/></a:folHlink>'
        b"</a:clrScheme>"
        b'<a:fontScheme name="ONEBE"><a:majorFont><a:latin typeface="Arial"/></a:majorFont>'
        b'<a:minorFont><a:latin typeface="Arial"/></a:minorFont></a:fontScheme>'
        b'<a:fmtScheme name="ONEBE"><a:fillStyleLst/><a:lnStyleLst/><a:effectStyleLst/>'
        b"<a:bgFillStyleLst/></a:fmtScheme></a:themeElements></a:theme>"
    )

    slide_rels = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="rId1" '
        b'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" '
        b'Target="../slideLayouts/slideLayout1.xml"/>'
        b"</Relationships>"
    )

    entries: list[tuple[str, bytes]] = [
        ("[Content_Types].xml", content_types),
        ("_rels/.rels", root_rels),
        ("ppt/presentation.xml", presentation_xml),
        ("ppt/_rels/presentation.xml.rels", pres_rels),
        ("ppt/slideMasters/slideMaster1.xml", slide_master),
        ("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels),
        ("ppt/slideLayouts/slideLayout1.xml", slide_layout),
        ("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels),
        ("ppt/theme/theme1.xml", theme_xml),
    ]
    for idx, (s_title, bullets) in enumerate(slide_items, start=1):
        entries.append((f"ppt/slides/slide{idx}.xml", _slide_xml(s_title, bullets, footer)))
        entries.append((f"ppt/slides/_rels/slide{idx}.xml.rels", slide_rels))

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, payload in sorted(entries, key=lambda item: item[0]):
            info = zipfile.ZipInfo(arcname, date_time=_FIXED_ZIP_DT)
            zf.writestr(info, payload)
    return buf.getvalue()


def _lesson_markdown(
    lesson: Mapping[str, Any],
    assessments: Sequence[Mapping[str, Any]],
    notice: str,
) -> str:
    lines: list[str] = [f"# {lesson.get('title', 'Lesson')}", ""]

    lines.append("## Learning Objectives")
    for oid in lesson.get("objective_ids", []):
        lines.append(f"- `{oid}`")
    lines.append("")

    explanation = str(lesson.get("explanation") or "").strip()
    if explanation:
        lines.extend(["## Lesson Walkthrough", "", explanation, ""])

    examples = lesson.get("examples") or []
    if examples:
        lines.append("## Worked Examples")
        for ex in examples:
            if isinstance(ex, Mapping):
                lines.append(f"- **{ex.get('title', 'Example')}**: {ex.get('body', '')}")
        lines.append("")

    breakdowns = lesson.get("tactical_breakdowns") or []
    if breakdowns:
        lines.append("## Tactical Breakdowns")
        for tb in breakdowns:
            if isinstance(tb, Mapping):
                lines.append(f"### {tb.get('title', 'Breakdown')}")
                if tb.get("situation"):
                    lines.append(str(tb["situation"]))
                for step in tb.get("steps") or []:
                    lines.append(f"- {step}")
                if tb.get("key_takeaway"):
                    lines.append(f"Key takeaway: {tb['key_takeaway']}")
                lines.append("")

    drills = lesson.get("drills") or []
    if drills:
        lines.append("## Practice Drills")
        for drill in drills:
            if isinstance(drill, Mapping):
                instr = "; ".join(str(s) for s in drill.get("instructions") or [])
                lines.append(f"- **{drill.get('title', 'Drill')}**: {instr}")
        lines.append("")

    claims = lesson.get("claims") or []
    if claims:
        lines.append("## Verified Game Claims & Sources")
        for claim in claims:
            if isinstance(claim, Mapping):
                ver = claim.get("verification") or {}
                src = ", ".join(str(s) for s in ver.get("source_ids", [])) or "none"
                lines.append(
                    f"- [{ver.get('status', 'unverified')}] "
                    f"{claim.get('text', '')} (sources: {src})"
                )
        lines.append("")

    if assessments:
        lines.append("## Lesson Assessments")
        for idx, item in enumerate(assessments, start=1):
            prompt = str(item.get("stem") or item.get("prompt") or "")
            lines.append(f"### Assessment {idx} ({item.get('type', 'item')})")
            lines.append(prompt)
            for opt in item.get("options") or []:
                if isinstance(opt, Mapping):
                    mark = " [correct]" if opt.get("correct") else ""
                    lines.append(f"- {opt.get('text', '')}{mark}")
            if item.get("explanation"):
                lines.append(f"Answer rationale: {item['explanation']}")
            lines.append("")

    lines.extend(["---", f"*{notice}*", ""])
    return "\n".join(lines)


def _lesson_html(
    lesson: Mapping[str, Any],
    course_title: str,
    assessments: Sequence[Mapping[str, Any]],
    notice: str,
) -> str:
    esc = html.escape
    title = esc(str(lesson.get("title", "Lesson")))
    explanation_paras = "".join(
        f"<p>{esc(p)}</p>" for p in str(lesson.get("explanation") or "").splitlines() if p.strip()
    )
    drills_html = "".join(
        f"<li><strong>{esc(str(d.get('title', 'Drill')))}</strong>: "
        f"{esc('; '.join(str(s) for s in d.get('instructions') or []))}</li>"
        for d in lesson.get("drills") or []
        if isinstance(d, Mapping)
    )
    takeaways_html = "".join(
        f"<li>{esc(str(tb.get('key_takeaway', '')))}</li>"
        for tb in lesson.get("tactical_breakdowns") or []
        if isinstance(tb, Mapping) and tb.get("key_takeaway")
    )
    assessments_html = "".join(
        f'<article class="assessment">'
        f"<h3>{esc(str(a.get('stem') or a.get('prompt') or 'Assessment'))}</h3>"
        f'<p class="meta">Type: {esc(str(a.get("type", "item")))}</p>'
        f"{'<p>' + esc(str(a['explanation'])) + '</p>' if a.get('explanation') else ''}"
        f"</article>"
        for a in assessments
    )
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        f"  <title>{title} — {esc(course_title)}</title>\n"
        "  <style>"
        "body{font-family:system-ui,-apple-system,sans-serif;max-width:48rem;margin:2rem auto;"
        "padding:0 1.25rem;color:#111827;background:#fafafa;line-height:1.6}"
        "h1,h2{color:#111827}header{border-bottom:2px solid #ff5500;padding-bottom:.75rem;"
        "margin-bottom:1.5rem}.meta{color:#4b5563;font-size:.875rem}"
        ".assessment{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:1rem;"
        "margin:.75rem 0}footer{margin-top:2.5rem;padding-top:1rem;border-top:1px solid #e5e7eb;"
        "font-size:.8125rem;color:#4b5563}</style>\n"
        "</head>\n"
        "<body>\n"
        f'  <header><p class="meta">{esc(course_title)}</p><h1>{title}</h1></header>\n'
        f"  <section><h2>Walkthrough</h2>{explanation_paras}</section>\n"
        + (
            f"  <section><h2>Practice drills</h2><ul>{drills_html}</ul></section>\n"
            if drills_html
            else ""
        )
        + (
            f"  <section><h2>Key takeaways</h2><ul>{takeaways_html}</ul></section>\n"
            if takeaways_html
            else ""
        )
        + (
            f"  <section><h2>Assessments</h2>{assessments_html}</section>\n"
            if assessments_html
            else ""
        )
        + f"  <footer>{esc(notice)}</footer>\n"
        "</body>\n</html>\n"
    )


def _format_export_job(row: ExportJobRow) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": row.id,
        "course_id": row.course_id,
        "course_version": row.course_version,
        "status": row.status,
        "created_at": _iso_utc(row.created_at),
    }
    if row.download_url:
        out["download_url"] = row.download_url
    if row.expires_at is not None:
        out["expires_at"] = _iso_utc(row.expires_at)
    if row.size_bytes is not None:
        out["size_bytes"] = row.size_bytes
    if row.sha256:
        out["sha256"] = row.sha256
    if row.manifest_summary is not None:
        out["manifest_summary"] = row.manifest_summary
    if row.error is not None:
        out["error"] = row.error
    return out


class ExportService:
    """Packages approved ONEBE courses into verifiable ZIP distributions (E14-S01 to E14-S03)."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        *,
        game_packs: GamePackRegistry,
        storage: ObjectStorage,
        schemas_dir: Path,
        media_service: MediaService | None = None,
    ) -> None:
        self._factory = session_factory
        self._packs = game_packs
        self._storage = storage
        self._schemas_dir = schemas_dir
        self._media = media_service
        self._lock_guard = threading.Lock()
        self._course_locks: dict[str, threading.Lock] = {}

    def _course_lock(self, course_id: str) -> threading.Lock:
        with self._lock_guard:
            lock = self._course_locks.get(course_id)
            if lock is None:
                lock = threading.Lock()
                self._course_locks[course_id] = lock
            return lock

    def start_export(
        self,
        course_id: str,
        *,
        actor: User,
        course_sync: Any = None,
    ) -> dict[str, Any]:
        with self._course_lock(course_id):
            return self._start_export_locked(course_id, actor=actor, course_sync=course_sync)

    def _start_export_locked(
        self,
        course_id: str,
        *,
        actor: User,
        course_sync: Any = None,
    ) -> dict[str, Any]:
        if course_sync is not None:
            course_sync(course_id)
        now = utcnow()
        with self._factory() as session:
            course = session.execute(
                select(CourseRow).where(CourseRow.id == course_id).with_for_update()
            ).scalar_one_or_none()
            if course is None:
                raise CourseNotFoundError(course_id)
            active_run = session.execute(
                select(RunRow.id)
                .where(
                    RunRow.course_id == course_id,
                    RunRow.status.in_(sorted(ACTIVE_RUN_STATUSES)),
                )
                .limit(1)
            ).scalar_one_or_none()
            if active_run is not None:
                raise CourseStateError(f"Cannot export course while run {active_run} is active")
            if course.status not in {"approved", "exported"} or course.course_doc is None:
                raise CourseStateError(
                    "Course must be approved by a Domain Reviewer before export (PRD §8)."
                )
            lesson_ids = set(
                session.scalars(select(LessonRow.id).where(LessonRow.course_id == course_id)).all()
            )
            video_lesson_ids = {
                lid
                for lid in session.scalars(
                    select(MediaAssetRow.lesson_id).where(
                        MediaAssetRow.course_id == course_id,
                        MediaAssetRow.kind == "video_mp4",
                    )
                ).all()
                if lid is not None
            }
            missing_video_lessons = sorted(lesson_ids - video_lesson_ids)
            course_status = course.status

        if missing_video_lessons and course_status == "approved" and self._media is not None:
            if len(missing_video_lessons) == len(lesson_ids):
                # Render all missing lessons in parallel via MediaService Phase 2 thread pool.
                self._media.produce_media(course_id, actor=actor, reuse_clips=True)
            else:
                for missing_lid in missing_video_lessons:
                    self._media.produce_media(
                        course_id, actor=actor, lesson_id=missing_lid, reuse_clips=True
                    )

        export_id = new_id("exp")
        course_version = 1
        written_storage_key: str | None = None
        try:
            with self._factory() as session:
                course = session.execute(
                    select(CourseRow).where(CourseRow.id == course_id).with_for_update()
                ).scalar_one_or_none()
                if course is None:
                    raise CourseNotFoundError(course_id)
                course_version = course.version
                if course.status not in {"approved", "exported"} or course.course_doc is None:
                    raise CourseStateError(
                        "Course must be approved by a Domain Reviewer before export (PRD §8)."
                    )
                pack = self._packs.get(course.game, include_disabled=True)
                if pack is None:
                    raise CourseStateError(f"Game pack '{course.game}' is unavailable")

                job = ExportJobRow(
                    id=export_id,
                    course_id=course.id,
                    course_version=course.version,
                    status="running",
                    requested_by=actor.id,
                    download_url=None,
                    storage_key=None,
                    size_bytes=None,
                    sha256=None,
                    manifest_summary=None,
                    error=None,
                    expires_at=None,
                    created_at=now,
                    updated_at=now,
                )
                session.add(job)
                session.flush()

                zip_bytes, manifest_summary = self._assemble_zip(
                    session,
                    export_id=export_id,
                    course=course,
                    pack=pack,
                    exported_at=now,
                )
                stored = self._storage.put_bytes(f"exports/{course.id}/{export_id}.zip", zip_bytes)
                written_storage_key = stored.key
                finished = utcnow()
                job.status = "succeeded"
                job.download_url = f"/api/v1/exports/{export_id}/download"
                job.storage_key = stored.key
                job.size_bytes = stored.size_bytes
                job.sha256 = stored.sha256
                job.manifest_summary = manifest_summary
                job.expires_at = finished + _EXPORT_TTL
                job.updated_at = finished

                course.status = "exported"
                course.updated_at = finished
                updated_doc = dict(course.course_doc)
                updated_doc["status"] = "exported"
                course.course_doc = updated_doc

                session.add(
                    build_entry(
                        action="export.completed",
                        target_kind="export",
                        target_id=job.id,
                        actor_id=actor.id,
                        actor_email=actor.email,
                        details={
                            "course_id": course.id,
                            "course_version": course.version,
                            "size_bytes": stored.size_bytes,
                            "sha256": stored.sha256,
                            "counts": manifest_summary,
                        },
                    )
                )
                session.commit()
                session.refresh(job)
                return _format_export_job(job)
        except Exception as exc:
            if written_storage_key is not None:
                self._storage.delete(written_storage_key)
            if not isinstance(exc, (CourseNotFoundError, CourseStateError)):
                err_msg = (str(exc).strip() or type(exc).__name__)[:500]
                failed_at = utcnow()
                with self._factory() as err_session:
                    err_session.add(
                        ExportJobRow(
                            id=export_id,
                            course_id=course_id,
                            course_version=course_version,
                            status="failed",
                            requested_by=actor.id,
                            error=err_msg,
                            created_at=now,
                            updated_at=failed_at,
                        )
                    )
                    err_session.add(
                        build_entry(
                            action="export.failed",
                            target_kind="export",
                            target_id=export_id,
                            actor_id=actor.id,
                            actor_email=actor.email,
                            details={"course_id": course_id, "error": err_msg},
                        )
                    )
                    err_session.commit()
            raise

    def _assemble_zip(
        self,
        session: Session,
        *,
        export_id: str,
        course: CourseRow,
        pack: GamePack,
        exported_at: datetime,
    ) -> tuple[bytes, dict[str, int]]:
        if course.course_doc is None:
            raise CourseStateError("Course has no generated document to export")
        course_doc = course.course_doc
        lesson_rows = {
            row.id: row.doc
            for row in session.scalars(
                select(LessonRow)
                .where(LessonRow.course_id == course.id)
                .order_by(LessonRow.order_index, LessonRow.id)
            ).all()
        }
        assessment_rows = list(
            session.scalars(
                select(AssessmentItemRow)
                .where(AssessmentItemRow.course_id == course.id)
                .order_by(AssessmentItemRow.order_index, AssessmentItemRow.id)
            ).all()
        )
        asset_rows = list(
            session.scalars(
                select(MediaAssetRow)
                .where(MediaAssetRow.course_id == course.id)
                .order_by(MediaAssetRow.created_at, MediaAssetRow.id)
            ).all()
        )

        notice = (
            f"{pack.trademark_notice}\n"
            "Independent educational curriculum exported by ONEBE. "
            "No game-client files or proprietary publisher assets are included."
        )
        footer_line = pack.trademark_notice
        course_title = str(course_doc["frame"]["title"])

        files_map: dict[str, tuple[str, str, bytes]] = {}
        files_map["NOTICE.txt"] = ("notice", "text/plain", (notice + "\n").encode("utf-8"))

        # Map existing generated media assets cleanly.
        lesson_assets: dict[tuple[str, str], MediaAssetRow] = {}
        diagram_assets: list[MediaAssetRow] = []
        course_thumb: MediaAssetRow | None = None
        for asset in asset_rows:
            if asset.kind == "diagram_svg":
                diagram_assets.append(asset)
            elif asset.kind == "thumbnail_course":
                course_thumb = asset
            elif asset.lesson_id:
                lesson_assets[(asset.lesson_id, asset.kind)] = asset

        assessments_by_lesson: dict[str, list[dict[str, Any]]] = {}
        manifest_assessments: list[dict[str, Any]] = []
        for a_row in assessment_rows:
            doc = a_row.doc
            if a_row.lesson_id:
                assessments_by_lesson.setdefault(a_row.lesson_id, []).append(doc)
            prompt = str(doc.get("stem") or doc.get("prompt") or doc.get("title") or "Assessment")
            manifest_assessments.append(
                {
                    "id": a_row.id,
                    "module_id": a_row.module_id,
                    "lesson_id": a_row.lesson_id,
                    "type": str(doc["type"]),
                    "prompt": prompt[:300],
                    "objective_ids": list(doc.get("objective_ids") or ["obj-1"]),
                }
            )

        manifest_modules: list[dict[str, Any]] = []
        counts: dict[str, int] = {
            "lessons": 0,
            "assessments": len(assessment_rows),
            "handouts_pdf": 0,
            "slide_decks_pptx": 0,
            "slide_decks_pdf": 0,
            "videos_mp4": 0,
            "subtitles_vtt": 0,
            "diagrams_svg": 0,
            "thumbnails_png": 0,
        }

        if course_thumb is not None:
            files_map["thumbnails/course.png"] = (
                "thumbnail_course",
                course_thumb.mime_type,
                self._storage.get_bytes(course_thumb.storage_key),
            )
            counts["thumbnails_png"] += 1

        for d_idx, d_asset in enumerate(diagram_assets, start=1):
            d_path = f"diagrams/{d_asset.id}.svg"
            files_map[d_path] = (
                "diagram_svg",
                "image/svg+xml",
                self._storage.get_bytes(d_asset.storage_key),
            )
            counts["diagrams_svg"] += 1
            _ = d_idx

        for mod in course_doc.get("modules", []):
            mod_id = str(mod["id"])
            mod_title = str(mod["title"])
            slides_pptx_path = f"slides/{mod_id}.pptx"
            slides_pdf_path = f"slides/{mod_id}.pdf"
            slide_entries: list[tuple[str, Sequence[str]]] = [
                (course_title, [mod_title, f"Game pack: {pack.name} (patch {pack.patch_version})"])
            ]
            pdf_lines: list[str] = [f"# {mod_title}", ""]
            manifest_lessons: list[dict[str, Any]] = []

            for les_ref in mod.get("lessons", []):
                les_id = str(les_ref["id"])
                les_doc = lesson_rows.get(les_id, les_ref)
                les_title = str(les_doc.get("title") or les_ref.get("title") or les_id)
                les_assessments = assessments_by_lesson.get(les_id, [])

                md_path = f"lessons/{les_id}.md"
                html_path = f"lessons/{les_id}.html"
                pdf_path = f"handouts/{les_id}.pdf"

                md_bytes = _lesson_markdown(les_doc, les_assessments, notice).encode("utf-8")
                html_bytes = _lesson_html(les_doc, course_title, les_assessments, notice).encode(
                    "utf-8"
                )
                handout_lines = [
                    "## Walkthrough",
                    str(les_doc.get("explanation") or ""),
                    "",
                    "## Tactical Takeaways",
                    *[
                        f"- {tb['key_takeaway']}"
                        for tb in les_doc.get("tactical_breakdowns") or []
                        if isinstance(tb, Mapping) and tb.get("key_takeaway")
                    ],
                ]
                handout_bytes = build_pdf_document(
                    title=les_title,
                    subtitle=f"{course_title} · {mod_title}",
                    lines=handout_lines,
                    footer=footer_line,
                )

                files_map[md_path] = ("lesson_markdown", "text/markdown", md_bytes)
                files_map[html_path] = ("lesson_html", "text/html", html_bytes)
                files_map[pdf_path] = ("handout_pdf", "application/pdf", handout_bytes)
                counts["lessons"] += 1
                counts["handouts_pdf"] += 1

                takeaways = [
                    str(tb["key_takeaway"])
                    for tb in les_doc.get("tactical_breakdowns") or []
                    if isinstance(tb, Mapping) and tb.get("key_takeaway")
                ]
                bullets = takeaways or [f"Lesson {les_title}"]
                slide_entries.append((les_title, bullets))
                pdf_lines.append(f"## {les_title}")
                pdf_lines.extend([f"- {b}" for b in bullets])
                pdf_lines.append("")

                verified_ids: list[str] = []
                for cl in les_doc.get("claims") or []:
                    if isinstance(cl, Mapping):
                        ver = cl.get("verification") or {}
                        if ver.get("status") == "verified":
                            verified_ids.extend(str(s) for s in ver.get("source_ids", []))

                les_manifest: dict[str, Any] = {
                    "id": les_id,
                    "title": les_title.strip()[:140],
                    "markdown_path": md_path,
                    "html_path": html_path,
                    "handout_pdf_path": pdf_path,
                    "assessment_ids": [str(a["id"]) for a in les_assessments],
                    "verified_source_ids": sorted(set(verified_ids)),
                }

                vid_asset = lesson_assets.get((les_id, "video_mp4"))
                if vid_asset is not None:
                    v_path = f"media/{les_id}.mp4"
                    files_map[v_path] = (
                        "video_mp4",
                        "video/mp4",
                        self._storage.get_bytes(vid_asset.storage_key),
                    )
                    les_manifest["video_mp4_path"] = v_path
                    counts["videos_mp4"] += 1

                vtt_asset = lesson_assets.get((les_id, "subtitles_vtt"))
                if vtt_asset is not None:
                    sub_path = f"media/{les_id}.vtt"
                    files_map[sub_path] = (
                        "subtitles_vtt",
                        "text/vtt",
                        self._storage.get_bytes(vtt_asset.storage_key),
                    )
                    les_manifest["subtitles_vtt_path"] = sub_path
                    counts["subtitles_vtt"] += 1

                wav_asset = lesson_assets.get((les_id, "audio_wav"))
                if wav_asset is not None:
                    w_path = f"media/{les_id}.wav"
                    files_map[w_path] = (
                        "audio_wav",
                        "audio/wav",
                        self._storage.get_bytes(wav_asset.storage_key),
                    )
                    les_manifest["audio_wav_path"] = w_path

                thumb_asset = lesson_assets.get((les_id, "thumbnail_lesson"))
                if thumb_asset is not None:
                    t_path = f"thumbnails/{les_id}.png"
                    files_map[t_path] = (
                        "thumbnail_lesson",
                        "image/png",
                        self._storage.get_bytes(thumb_asset.storage_key),
                    )
                    les_manifest["thumbnail_png_path"] = t_path
                    counts["thumbnails_png"] += 1

                manifest_lessons.append(les_manifest)

            pptx_bytes = build_pptx_deck(slide_entries, footer_line)
            slides_pdf_bytes = build_pdf_document(
                title=f"{mod_title} — Slide Deck",
                subtitle=course_title,
                lines=pdf_lines,
                footer=footer_line,
            )
            files_map[slides_pptx_path] = (
                "slide_deck_pptx",
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                pptx_bytes,
            )
            files_map[slides_pdf_path] = ("slide_deck_pdf", "application/pdf", slides_pdf_bytes)
            counts["slide_decks_pptx"] += 1
            counts["slide_decks_pdf"] += 1

            manifest_modules.append(
                {
                    "id": mod_id,
                    "title": mod_title.strip()[:140],
                    "slides_pptx_path": slides_pptx_path,
                    "slides_pdf_path": slides_pdf_path,
                    "lessons": manifest_lessons,
                }
            )

        manifest_files = [
            {
                "path": path,
                "kind": kind,
                "mime_type": mime,
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
            for path, (kind, mime, payload) in sorted(files_map.items(), key=lambda kv: kv[0])
        ]

        manifest_doc: dict[str, Any] = {
            "schema_version": "1.0.0",
            "export_id": export_id,
            "course_id": course.id,
            "course_version": course.version,
            "exported_at": _iso_utc(exported_at),
            "game_pack": {
                "id": pack.id,
                "name": pack.name,
                "patch_version": pack.patch_version,
                "trademark_notice": pack.trademark_notice,
            },
            "course": {
                "title": course_title.strip()[:140],
                "topic": str(course_doc["input"]["topic"]).strip()[:300],
                "skill_level": str(course_doc["input"]["skill_level"]),
                "language": str(course_doc["input"]["language"]),
                "status": "exported",
                "objectives": [
                    {
                        "id": str(obj["id"]),
                        "statement": str(
                            obj.get("text") or obj.get("statement") or obj["id"]
                        ).strip()[:300],
                    }
                    for obj in course_doc["frame"]["objectives"]
                ],
                "modules": manifest_modules,
            },
            "assessments": manifest_assessments,
            "files": manifest_files,
            "counts": counts,
            "non_affiliation_notice": notice,
        }
        validate_document("export-manifest", manifest_doc, schemas_dir=self._schemas_dir)
        manifest_bytes = (json.dumps(manifest_doc, indent=2) + "\n").encode("utf-8")

        zip_buf = io.BytesIO()
        with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            info = zipfile.ZipInfo("manifest.json", date_time=_FIXED_ZIP_DT)
            zf.writestr(info, manifest_bytes)
            for path, (_kind, _mime, payload) in sorted(files_map.items(), key=lambda kv: kv[0]):
                zf.writestr(zipfile.ZipInfo(path, date_time=_FIXED_ZIP_DT), payload)
        return zip_buf.getvalue(), counts

    def list_course_exports(self, course_id: str) -> list[dict[str, Any]]:
        with self._factory() as session:
            if session.get(CourseRow, course_id) is None:
                raise CourseNotFoundError(course_id)
            rows = list(
                session.scalars(
                    select(ExportJobRow)
                    .where(ExportJobRow.course_id == course_id)
                    .order_by(desc(ExportJobRow.created_at), desc(ExportJobRow.id))
                ).all()
            )
            return [_format_export_job(row) for row in rows]

    def get_export(self, export_id: str) -> dict[str, Any]:
        with self._factory() as session:
            job = session.get(ExportJobRow, export_id)
            if job is None:
                raise ExportNotFoundError(export_id)
            return _format_export_job(job)

    def read_export_archive(self, export_id: str) -> tuple[bytes, str, str]:
        with self._factory() as session:
            job = session.get(ExportJobRow, export_id)
            if job is None:
                raise ExportNotFoundError(export_id)
            if job.status != "succeeded" or not job.storage_key:
                raise ExportNotFoundError(f"Export archive {export_id} is not available")
            if job.expires_at is not None:
                expires = (
                    job.expires_at
                    if job.expires_at.tzinfo is not None
                    else job.expires_at.replace(tzinfo=UTC)
                )
                if expires < utcnow():
                    raise ExportExpiredError(f"Export download {export_id} has expired")
            try:
                payload = self._storage.get_bytes(job.storage_key)
            except OSError as exc:
                raise ExportExpiredError(
                    f"Export archive {export_id} is no longer available"
                ) from exc
            filename = f"onebe-{job.course_id}-v{job.course_version}-{job.id}.zip"
            checksum = job.sha256 or hashlib.sha256(payload).hexdigest()
            return payload, filename, checksum


def get_export_service(request: Request) -> ExportService:
    """FastAPI dependency returning the app-scoped ExportService."""
    return cast(ExportService, request.app.state.exports)
