"""Certificate PDF generation — Maharashtra Revenue Department format.

Layout mirrors the official Aaple Sarkar certificates (English version).
All text is Latin-script so no Unicode font is required — works in any
Python environment without extra font files.

IMPORTANT — hackathon DEMO artefact. Every page carries a diagonal SAMPLE
watermark and a DEMO DOCUMENT notice. No government emblem or seal is used.
Do not remove these markings.
"""

import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import lru_cache
from io import BytesIO
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ── Font setup ────────────────────────────────────────────────────────────────
# We prefer a Unicode TTF (for ₹ symbol), but fall back gracefully to
# built-in Helvetica which always works.

_ASSET_FONTS = os.path.join(os.path.dirname(__file__), "..", "assets", "fonts")
_FONT_CANDIDATES = [
    (os.path.join(_ASSET_FONTS, "NotoSans-Regular.ttf"),
     os.path.join(_ASSET_FONTS, "NotoSans-Bold.ttf")),
    ("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
     "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


@lru_cache(maxsize=1)
def _fonts() -> tuple[str, str]:
    """Return (regular_font_name, bold_font_name), registering a TTF if available."""
    for reg_path, bold_path in _FONT_CANDIDATES:
        if os.path.exists(reg_path) and os.path.exists(bold_path):
            try:
                pdfmetrics.registerFont(TTFont("FS-Regular", reg_path))
                pdfmetrics.registerFont(TTFont("FS-Bold", bold_path))
                return "FS-Regular", "FS-Bold"
            except Exception:
                continue
    return "Helvetica", "Helvetica-Bold"


# ── Colours ───────────────────────────────────────────────────────────────────
_BLACK    = colors.HexColor("#000000")
_DARK     = colors.HexColor("#1a1a1a")
_MUTED    = colors.HexColor("#555555")
_BORDER   = colors.HexColor("#333333")
_HEADER   = colors.HexColor("#e8e8e8")
_WARN_BG  = colors.HexColor("#fff3cd")
_WARN_BDR = colors.HexColor("#cc8800")

# ── Helpers ───────────────────────────────────────────────────────────────────

def make_certificate_number(application_id: Any, year: int) -> str:
    return f"FS-CERT-{year}-{str(application_id).replace('-', '')[:8].upper()}"


def _fmt_date(dt: Optional[datetime]) -> str:
    return dt.strftime("%d/%m/%Y") if dt else "—"


def _fmt_date_long(dt: Optional[datetime]) -> str:
    return dt.strftime("%d %B %Y") if dt else "—"


def _inr(value: Any) -> str:
    """Format a number as Indian rupees: Rs. 5,00,000"""
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        return str(value) if value else "Not provided"
    if n == 0:
        return "Not provided"
    s = str(n)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return f"Rs. {s}"


def _inr_words(value: Any) -> str:
    """Simple number-to-words (handles 0 – 9,999,999)."""
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        return "Not provided"
    if n == 0:
        return "Not provided"
    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight",
            "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen",
            "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy",
            "Eighty", "Ninety"]

    def _say(x: int) -> str:
        if x < 20:    return ones[x]
        if x < 100:   return tens[x // 10] + (" " + ones[x % 10] if x % 10 else "")
        if x < 1000:  return ones[x // 100] + " Hundred" + (" " + _say(x % 100) if x % 100 else "")
        if x < 100_000:
            return _say(x // 1000) + " Thousand" + (" " + _say(x % 1000) if x % 1000 else "")
        return _say(x // 100_000) + " Lakh" + (" " + _say(x % 100_000) if x % 100_000 else "")

    return _say(n)


# ── Data class ────────────────────────────────────────────────────────────────

@dataclass
class CertificateData:
    certificate_number: str
    service_code: str           # INCOME_CERT | CASTE_CERT | NCL_CERT
    service_name: str
    applicant_name: str
    state: str = "Maharashtra"
    district: str = ""
    address: str = ""
    taluka: str = ""
    village: str = ""
    application_reference: str = ""
    issued_at: Optional[datetime] = None
    issued_by: str = ""
    form_fields: dict = field(default_factory=dict)
    documents: list[dict] = field(default_factory=list)


# ── Page decoration ────────────────────────────────────────────────────────────

def _decorate_page(canvas, doc) -> None:
    """Double border, SAMPLE watermark, and footer disclaimer on every page."""
    regular, bold = _fonts()
    W, H = A4
    c = canvas
    c.saveState()

    # Outer double border
    c.setStrokeColor(_BORDER)
    c.setLineWidth(2)
    c.rect(8 * mm, 8 * mm, W - 16 * mm, H - 16 * mm)
    c.setLineWidth(0.5)
    c.rect(10 * mm, 10 * mm, W - 20 * mm, H - 20 * mm)

    # Diagonal SAMPLE watermark
    c.setFillColor(colors.Color(0.6, 0.6, 0.6, alpha=0.12))
    c.setFont(bold, 90)
    c.translate(W / 2, H / 2)
    c.rotate(45)
    c.drawCentredString(0, -20, "SAMPLE")
    c.restoreState()

    # Footer disclaimer
    c.saveState()
    c.setFont(regular, 7)
    c.setFillColor(_MUTED)
    c.drawCentredString(
        W / 2, 13 * mm,
        "DEMONSTRATION DOCUMENT — FormSathi hackathon prototype. "
        "Not issued by any government authority. Has no legal validity."
    )
    c.restoreState()

    # Fake barcode top-right
    c.saveState()
    bx = W - 62 * mm
    by = H - 30 * mm
    bw, bh = 50 * mm, 10 * mm
    c.setFillColor(colors.black)
    bar_w = 1.2
    for i in range(int(bw / (bar_w * 2))):
        if i % 4 != 3:
            c.rect(bx + i * bar_w * 2, by, bar_w, bh, fill=1, stroke=0)
    c.setFont(regular, 6.5)
    c.setFillColor(_DARK)
    cert_num = getattr(doc, "cert_number", "")
    c.drawCentredString(bx + bw / 2, by - 3.5 * mm, cert_num)
    c.restoreState()


# ── Style factory ──────────────────────────────────────────────────────────────

def _make_styles() -> dict:
    regular, bold = _fonts()

    def P(name: str, **kw: Any) -> ParagraphStyle:
        fn = kw.pop("fontName", regular)
        return ParagraphStyle(name, fontName=fn, **kw)

    return {
        "office":      P("office",     fontName=bold, fontSize=16, textColor=_DARK,
                          alignment=TA_CENTER, leading=22),
        "ref_line":    P("ref_line",   fontSize=10,   textColor=_DARK,
                          alignment=TA_RIGHT,  leading=14),
        "cert_title":  P("ct",         fontName=bold, fontSize=15, textColor=_DARK,
                          alignment=TA_CENTER, leading=20),
        "body":        P("body",       fontSize=11,   textColor=_DARK,
                          alignment=TA_LEFT,   leading=18, spaceAfter=2),
        "body_small":  P("bsm",        fontSize=9,    textColor=_DARK,
                          alignment=TA_LEFT,   leading=13),
        "tbl_hdr":     P("thdr",       fontName=bold, fontSize=10, textColor=_DARK,
                          alignment=TA_CENTER, leading=14),
        "tbl_cell":    P("tcell",      fontSize=10,   textColor=_DARK,
                          alignment=TA_CENTER, leading=14),
        "tbl_cell_l":  P("tcell_l",    fontSize=10,   textColor=_DARK,
                          alignment=TA_LEFT,   leading=14),
        "doc_item":    P("ditem",      fontSize=10,   textColor=_DARK,
                          alignment=TA_LEFT,   leading=15, leftIndent=4),
        "section_hd":  P("shd",        fontName=bold, fontSize=10, textColor=_DARK,
                          leading=14, spaceBefore=2),
        "sig_label":   P("slbl",       fontSize=9,    textColor=_MUTED, leading=12),
        "sig_name":    P("sname",      fontName=bold, fontSize=10, textColor=_DARK, leading=14),
    }


# ── Shared blocks ──────────────────────────────────────────────────────────────

def _office_header(data: CertificateData, s: dict) -> list:
    """Tahsildar office + cert ref number + divider."""
    return [
        Paragraph("Office of the Tahsildar", s["office"]),
        Spacer(1, 2 * mm),
        Paragraph(
            f"Ref. No. : <b>{data.certificate_number}</b>"
            f"    District : <b>{data.district or '—'}</b>",
            s["ref_line"],
        ),
        Spacer(1, 3 * mm),
        HRFlowable(width="100%", thickness=1.2, color=_BORDER),
        Spacer(1, 4 * mm),
    ]


def _docs_verified(data: CertificateData, s: dict) -> list:
    """Numbered list of documents that were reviewed."""
    if not data.documents:
        return []
    items = [Paragraph("<b>Documents Verified :</b>", s["body"])]
    for i, doc in enumerate(data.documents, 1):
        doc_type = doc.get("document_type", "").replace("_", " ").title()
        filename = doc.get("filename", "")
        line = f"{i}) {doc_type}"
        if filename:
            line += f"  —  {filename}"
        items.append(Paragraph(line, s["doc_item"]))
    items.append(Spacer(1, 5 * mm))
    items.append(HRFlowable(width="100%", thickness=0.5, color=_BORDER))
    items.append(Spacer(1, 4 * mm))
    return items


def _signature_block(data: CertificateData, s: dict, officer_title: str) -> list:
    """Place / Date on the left, Signature block on the right."""
    issued_date = _fmt_date(data.issued_at)
    place = data.district or data.state or "Maharashtra"
    regular, bold = _fonts()

    # Inner signature table — NO <br/> or <i> tags, just plain stacked rows
    sig_inner = Table(
        [
            [Paragraph("Signature valid", s["sig_label"])],
            [HRFlowable(width=55 * mm, thickness=0.5, color=_BORDER)],
            [Paragraph(data.issued_by or "FormSathi Admin (Demo)", s["sig_name"])],
            [Paragraph(officer_title, s["sig_label"])],
            [Paragraph("(Demo reviewer)", s["sig_label"])],
        ],
        colWidths=[60 * mm],
    )

    # Place / Date — two separate rows, no <br/> inside a paragraph
    place_date = Table(
        [
            [Paragraph("<b>Place</b>", s["sig_label"]),
             Paragraph(f": {place}", s["body"])],
            [Paragraph("<b>Date</b>",  s["sig_label"]),
             Paragraph(f": {issued_date}", s["body"])],
        ],
        colWidths=[18 * mm, 52 * mm],
        rowHeights=[6 * mm, 6 * mm],
    )
    place_date.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 2),
        ("TOPPADDING",    (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))

    outer = Table(
        [[place_date, "", sig_inner]],
        colWidths=[70 * mm, 30 * mm, 70 * mm],
    )
    outer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM")]))
    return [Spacer(1, 10 * mm), outer]


def _demo_notice(s: dict) -> list:
    """Amber DEMO DOCUMENT banner at the bottom of the story."""
    regular, bold = _fonts()
    notice = Table(
        [[Paragraph(
            "<b>DEMO DOCUMENT</b> — This certificate was generated by the FormSathi "
            "hackathon prototype and was NOT issued by any government authority. "
            "It has no legal validity and cannot be used for any official purpose.",
            ParagraphStyle("notice", fontName=bold, fontSize=8,
                           textColor=colors.HexColor("#7c4700"), leading=12),
        )]],
        colWidths=[170 * mm],
    )
    notice.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), _WARN_BG),
        ("BOX",           (0, 0), (-1, -1), 1, _WARN_BDR),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return [Spacer(1, 7 * mm), notice]


# ── Certificate stories ────────────────────────────────────────────────────────

def _income_cert_story(data: CertificateData, s: dict) -> list:
    f = data.form_fields

    # Pull income — check multiple possible field names
    income_raw = (
        f.get("annual_family_income")
        or f.get("annual_income")
        or f.get("income")
        or None
    )
    income_display = _inr(income_raw)
    income_words   = _inr_words(income_raw)

    village  = f.get("village")  or f.get("address") or data.address or "—"
    taluka   = f.get("taluka")   or data.taluka       or data.district or "—"
    district = f.get("district") or data.district     or "—"

    issued_at  = data.issued_at or datetime.now()
    fiscal_year = f.get("fiscal_year") or f"{issued_at.year - 1}-{str(issued_at.year)[-2:]}"
    valid_till  = issued_at + timedelta(days=365)

    story: list = []
    story += _office_header(data, s)
    story += _docs_verified(data, s)

    # Title
    story.append(Paragraph("INCOME CERTIFICATE", s["cert_title"]))
    story.append(Paragraph("(Annual Income — 1 Year)", ParagraphStyle(
        "sub", fontName=_fonts()[0], fontSize=10, textColor=_MUTED,
        alignment=TA_CENTER, leading=14)))
    story.append(Spacer(1, 6 * mm))

    # Certification paragraph
    story.append(Paragraph(
        f"This is to certify that <b>{data.applicant_name}</b>, "
        f"resident of village / address <b>{village}</b>, "
        f"Taluka <b>{taluka}</b>, District <b>{district}</b>, "
        f"State <b>Maharashtra</b>, "
        "is an applicant. Based on the Talathi report, the total annual income of the "
        "applicant and all members of their family from all sources is as given below.",
        s["body"],
    ))
    story.append(Spacer(1, 5 * mm))

    # Income table
    tbl = Table(
        [
            [Paragraph("<b>Year</b>",                  s["tbl_hdr"]),
             Paragraph("<b>Annual Income (Rs.)</b>",   s["tbl_hdr"]),
             Paragraph("<b>Amount in Words</b>",       s["tbl_hdr"])],
            [Paragraph(fiscal_year,   s["tbl_cell"]),
             Paragraph(income_display, s["tbl_cell"]),
             Paragraph(income_words,   s["tbl_cell"])],
        ],
        colWidths=[35 * mm, 55 * mm, 80 * mm],
    )
    tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), _HEADER),
        ("BOX",           (0, 0), (-1, -1), 1,   _BORDER),
        ("INNERGRID",     (0, 0), (-1, -1), 0.5, _BORDER),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 4),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 5 * mm))

    # Continuation paragraph
    story.append(Paragraph(
        f"This certificate is issued to <b>{data.applicant_name}</b> on the basis of "
        "documents submitted to this office and the Talathi report.",
        s["body"],
    ))
    story.append(Spacer(1, 3 * mm))

    # Validity
    story.append(Paragraph(
        f"This certificate is valid until <b>{_fmt_date_long(valid_till)}</b>.",
        s["body"],
    ))

    story += _signature_block(data, s, "Nayab Tahsildar / Tahsildar")
    story += _demo_notice(s)
    return story


def _caste_cert_story(data: CertificateData, s: dict) -> list:
    f = data.form_fields

    caste_cat  = (f.get("caste_category") or "OBC").upper()
    caste_name = (f.get("caste_name") or "—").upper()
    father_name = f.get("father_name") or f.get("guardian_name") or ""
    village    = f.get("village")  or f.get("address") or data.address or "—"
    taluka     = f.get("taluka")   or data.taluka       or data.district or "—"
    district   = f.get("district") or data.district     or "—"

    cat_full_map = {
        "SC":   "Scheduled Caste",
        "ST":   "Scheduled Tribe",
        "OBC":  "Other Backward Class",
        "VJNT": "Vimukta Jati and Nomadic Tribe",
        "SBC":  "Special Backward Category",
        "NT":   "Nomadic Tribe",
    }
    cat_resolution_map = {
        "OBC": (
            "under the Govt. Resolution Education, Social Welfare Department "
            "No. CBC-1461/M Dt.21/11/1961; Govt. Resolution Education, Social Welfare "
            "Department No. CBC-1467/M,DT.13/10/1967; Govt. Resolution Education, "
            "Social Welfare, Cultural Affairs and Sports Department "
            "No.CBC.1494/Case No.236/BCC-5 Dt.07/12/1994 as amended from time to time."
        ),
    }
    cat_full       = cat_full_map.get(caste_cat, caste_cat)
    cat_resolution = cat_resolution_map.get(caste_cat, "")

    appendix_map = {"SC": "A", "ST": "B", "OBC": "D", "VJNT": "C", "SBC": "D", "NT": "C"}
    appendix = appendix_map.get(caste_cat, "D")

    year = (data.issued_at or datetime.now()).year
    serial_suffix = data.certificate_number.replace("FS-CERT-", "").replace(f"{year}-", "")
    cert_serial   = f"DHU/CSC/DHL/{caste_cat}/{serial_suffix}/{year}"

    story: list = []

    # Appendix header — plain text only, no HTML tags that Helvetica can't handle
    story.append(Paragraph(f"Appendix '{appendix}'", s["office"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "Form of certificate to be produced by Other Backward Classes, Vimukta Jati (A), "
        "Nomadic Tribe (B, C, D) and Special Backward Category and their synonyms belonging "
        "to the State of Maharashtra.",
        s["body_small"],
    ))
    story.append(Spacer(1, 3 * mm))
    # Cert ref in a two-column row — avoids &nbsp; issues
    ref_tbl = Table(
        [[Paragraph(f"Ref. No. : <b>{data.certificate_number}</b>", s["body_small"]),
          Paragraph(f"District : <b>{data.district or '—'}</b>", s["ref_line"])]],
        colWidths=[100 * mm, 70 * mm],
    )
    ref_tbl.setStyle(TableStyle([
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(ref_tbl)
    story.append(Spacer(1, 3 * mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=_BORDER))
    story.append(Spacer(1, 4 * mm))

    # Documents verified (above the title, like the official format)
    story += _docs_verified(data, s)

    # Title
    story.append(Paragraph("CASTE CERTIFICATE", s["cert_title"]))
    story.append(Spacer(1, 6 * mm))

    # Paragraph 1 — main certification
    para1 = (
        f"This is to certify that <b>{data.applicant_name}</b>"
    )
    if father_name:
        para1 += f", son/daughter of <b>{father_name}</b>,"
    para1 += (
        f" resident of village <b>{village}</b>, "
        f"Tal. <b>{taluka}</b>, Dist. <b>{district}</b> "
        f"of the State <b>MAHARASHTRA</b> belongs to the "
        f"<b>{caste_name}</b> caste/community/tribe "
        f"which is recognised as <b>{cat_full}</b> "
    )
    if cat_resolution:
        para1 += cat_resolution
    story.append(Paragraph(para1, s["body"]))
    story.append(Spacer(1, 4 * mm))

    # Paragraph 2 — residence
    story.append(Paragraph(
        f"2. <b>{data.applicant_name}</b> and their family ordinarily reside(s) in "
        f"village <b>{village}</b>, Tal. <b>{taluka}</b>, "
        f"Dist. <b>{district}</b> of the State of <b>Maharashtra</b>.",
        s["body"],
    ))
    story.append(Spacer(1, 5 * mm))

    # Notes
    story.append(Paragraph(
        "Note: The term 'Ordinary' used here shall have the same meaning as in "
        "Section 20 of the Representation of the People Act, 1950.",
        s["body_small"],
    ))
    story.append(Paragraph(
        "This certificate is issued on the basis of documents supplied by the applicant. "
        "If found false, the applicant will be liable for cancellation and prosecution.",
        s["body_small"],
    ))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(f"<b>{cert_serial}</b>", s["body"]))

    story += _signature_block(data, s, "Deputy Collector / Sub-Divisional Officer")
    story += _demo_notice(s)
    return story


def _ncl_cert_story(data: CertificateData, s: dict) -> list:
    f = data.form_fields

    caste_cat   = (f.get("caste_category") or "OBC").upper()
    caste_name  = (f.get("caste_name") or "—").upper()
    income_raw  = (
        f.get("annual_family_income")
        or f.get("annual_income")
        or f.get("income")
        or None
    )
    income_display = _inr(income_raw)
    income_words   = _inr_words(income_raw)
    village  = f.get("village")  or f.get("address") or data.address or "—"
    taluka   = f.get("taluka")   or data.taluka       or data.district or "—"
    district = f.get("district") or data.district     or "—"

    issued_at   = data.issued_at or datetime.now()
    fiscal_year = f.get("fiscal_year") or f"{issued_at.year - 1}-{str(issued_at.year)[-2:]}"
    valid_till  = issued_at + timedelta(days=365)

    father_name = f.get("father_name") or f.get("guardian_name") or ""
    # Validity: sample issued 12/10/2020 is valid to 31-Mar-2023, i.e. 31 March two
    # years after the end of the financial year of issue. Verify against current rules.
    fy_end_year = issued_at.year + 1 if issued_at.month >= 4 else issued_at.year
    valid_upto = datetime(fy_end_year + 2, 3, 31)
    cat_full_map = {
        "OBC":  "Other Backward Class",
        "VJNT": "Vimukta Jati and Nomadic Tribe",
        "SBC":  "Special Backward Category",
        "NT":   "Nomadic Tribe",
    }
    cat_full = cat_full_map.get(caste_cat, caste_cat)
    year = issued_at.year
    serial_suffix = data.certificate_number.replace("FS-CERT-", "").replace(f"{year}-", "")
    cert_serial = f"DHU/NCL/DHL/{caste_cat}/{serial_suffix}/{year}"

    story: list = []

    # Header — Form B-2 (Amended), Rule 5(5)(4)(IV): one sheet with Part-A (caste)
    # and Part-B (non-creamy layer), as issued on Aaple Sarkar.
    story.append(Paragraph("Form B-2 (Amended)", s["office"]))
    story.append(Paragraph("RULE 5(5)(4)(IV)", s["cert_title"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "<b>Form of Caste Certificate to be issued to Other Backward Classes, Vimukta Jati (A), "
        "Nomadic Tribes (B, C &amp; D), Special Backward Class, Educationally and Socially "
        "Backward Class and Special Backward Class (A) and its synonyms belonging to the "
        "State of Maharashtra.</b>",
        ParagraphStyle("b2hdr", parent=s["body_small"], alignment=TA_CENTER),
    ))
    story.append(Spacer(1, 3 * mm))

    story += _docs_verified(data, s)

    # Registration row: Reg./Case No, Year, Outward No, Dated
    reg_tbl = Table(
        [
            [Paragraph("SDO/Non Creamy OBC", s["body_small"]),
             Paragraph(f"Reg./Case No : <b>{data.application_reference or '—'}</b>", s["body_small"]),
             Paragraph(f"Year : <b>{fiscal_year}</b>", s["body_small"])],
            [Paragraph("", s["body_small"]),
             Paragraph(f"Outward No : <b>{data.certificate_number}</b>", s["body_small"]),
             Paragraph(f"Dated : <b>{_fmt_date(issued_at)}</b>", s["body_small"])],
        ],
        colWidths=[40 * mm, 80 * mm, 50 * mm],
    )
    reg_tbl.setStyle(TableStyle([
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("TOPPADDING",    (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    story.append(reg_tbl)
    story.append(Spacer(1, 5 * mm))

    # ── PART-A: Caste certificate ──
    story.append(Paragraph("CASTE CERTIFICATE (PART-A)", s["cert_title"]))
    story.append(Spacer(1, 3 * mm))
    para1 = f"This is to certify that <b>{data.applicant_name}</b>"
    if father_name:
        para1 += f" Son/Daughter of <b>{father_name}</b>"
    para1 += (
        f" of village <b>{village}</b>, taluka <b>{taluka}</b>, district <b>{district}</b> "
        f"of the State of Maharashtra belongs to the <b>{caste_name}</b> caste which is "
        f"recognised as <b>{cat_full}</b> under the Government Resolution No "
        "CBC-10/2008/P.K.597 Revised/MVK dated 30/01/2014 as amended from time to time."
    )
    story.append(Paragraph(para1, s["body"]))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        f"<b>{data.applicant_name}</b> and/or his/her family ordinarily reside(s) in village "
        f"<b>{village}</b>, taluka <b>{taluka}</b>, district <b>{district}</b> of the State of "
        "Maharashtra.",
        s["body"],
    ))
    story.append(Spacer(1, 5 * mm))

    # ── PART-B: Non-creamy layer certificate ──
    story.append(Paragraph("NON-CREAMY LAYER CERTIFICATE (PART-B)", s["cert_title"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        f"This is to certify that <b>{data.applicant_name}</b> does <b>not</b> belong to the "
        "persons/sections (Creamy-layer) mentioned in the Government of Maharashtra Gazette, "
        "Part IV-B, dated 29th January 2004, Maharashtra State Public Service Commission "
        "(Reservation for S.C./S.T./D.T.(V.J.)/N.T., S.B.C. &amp; O.B.C.) Act, 2001 and "
        "instructions and guidelines laid down in the Government Resolution, Social Justice, "
        "Cultural Affairs, Sports and Special Assistance Department No. "
        "CBC-10/2001/Pra.Kra.120/Mavak-5, dated 1st November 2001, "
        "CBC-1094/Pra.Kra.86/Mavak-5, dated 16th June 1994, CBC-1094/Pra.Kra.86/Mavak-5, "
        "dated 5th June 1997 and Government Resolution No. CBC-10/2001/Pra.Kra.111/Mavak-5, "
        "dated 29th May 2003 and Government Resolution No. VJNT-2014/C.R.118/VJNT-1, "
        "dated 31st July 2014 and Government Resolution No. CBC-10/2008/Pra.Kra.697/VJNT-1, "
        "dated 16 Dec 2017.",
        s["body"],
    ))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        f"This Certificate is valid for the period upto <b>{_fmt_date_long(valid_upto)}</b> "
        "from the date of issue.",
        s["body"],
    ))

    story += _signature_block(data, s, "Sub-Divisional Officer")
    story += _demo_notice(s)
    return story


# ── Main entry point ───────────────────────────────────────────────────────────

def build_certificate_pdf(data: CertificateData) -> bytes:
    """Render the certificate PDF and return the bytes."""
    s = _make_styles()

    builders = {
        "INCOME_CERT": _income_cert_story,
        "CASTE_CERT":  _caste_cert_story,
        "NCL_CERT":    _ncl_cert_story,
    }
    story = builders.get(data.service_code, _income_cert_story)(data, s)

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title=f"{data.service_name} — {data.certificate_number} (DEMO)",
        author="FormSathi prototype",
    )
    doc.cert_number = data.certificate_number  # type: ignore[attr-defined]
    doc.build(story, onFirstPage=_decorate_page, onLaterPages=_decorate_page)
    return buf.getvalue()
