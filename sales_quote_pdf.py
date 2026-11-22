"""Sales Quotation PDF — Abdullah Traders → Client.

Takes line items (from supplier quotes) + markup settings and produces a
branded client-facing sales quotation PDF. The buying price is NEVER
shown; only the selling price appears on the document.

No secrets, no supplier names, no buying prices ever written to the PDF.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PAGE_W, PAGE_H = A4
LEFT = RIGHT = 14 * mm


# ---------------------------------------------------------------- data model --

@dataclass
class SalesQuoteLine:
    description: str
    part_number: str = ""
    quantity: Optional[float] = None
    unit: str = "PCS"
    buy_price: Optional[float] = None        # from supplier quote (NEVER on PDF)
    margin_pct: float = 0.0                  # e.g. 15.0 → 15 %
    sell_price: Optional[float] = None       # override; if None, computed from buy + margin
    currency: str = "USD"
    lead_time: str = ""
    notes: str = ""

    @property
    def computed_sell_price(self) -> Optional[float]:
        if self.sell_price is not None:
            return round(self.sell_price, 2)
        if self.buy_price is not None:
            return round(self.buy_price * (1 + self.margin_pct / 100), 2)
        return None

    @property
    def line_total(self) -> Optional[float]:
        sp = self.computed_sell_price
        if sp is not None and self.quantity:
            return round(sp * self.quantity, 2)
        return None


@dataclass
class SalesQuote:
    client_name: str = ""
    client_ref: str = ""                     # client's own PO / inquiry ref
    our_ref: str = ""                        # Abdullah Traders quote ref
    quote_date: date = field(default_factory=date.today)
    valid_days: int = 7
    delivery_terms: str = "CPT Lahore Airport / FCA"
    payment_terms: str = "100% advance"
    currency: str = "USD"
    lines: list[SalesQuoteLine] = field(default_factory=list)
    notes: str = ""

    @property
    def valid_until(self) -> date:
        return self.quote_date + timedelta(days=self.valid_days)

    @property
    def grand_total(self) -> Optional[float]:
        totals = [ln.line_total for ln in self.lines if ln.line_total is not None]
        return round(sum(totals), 2) if totals else None


# ------------------------------------------------------------------ helpers --

def _fmt_date(d: date) -> str:
    return d.strftime("%d-%b-%Y")


def _accent_color(accent_hex: str = "#EA7424") -> colors.Color:
    h = accent_hex.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return colors.Color(r / 255, g / 255, b / 255)


def _styles(accent: colors.Color) -> dict:
    base = dict(fontName="Times-Roman", fontSize=8.6, leading=11)
    return {
        "body":   ParagraphStyle("body",   **base),
        "right":  ParagraphStyle("right",  alignment=2, **base),
        "right_b":ParagraphStyle("right_b",alignment=2, **{**base, "fontName": "Times-Bold"}),
        "bold":   ParagraphStyle("bold",   **{**base, "fontName": "Times-Bold"}),
        "cell":   ParagraphStyle("cell",   fontName="Times-Roman", fontSize=7.8, leading=10),
        "head":   ParagraphStyle("head",   fontName="Times-Roman", fontSize=8.2, leading=10),
        "note":   ParagraphStyle("note",   fontName="Times-Roman", fontSize=7,   leading=9),
    }


def _header(canvas: Canvas, doc, company: dict, accent: colors.Color, sq: SalesQuote) -> None:
    canvas.saveState()
    if doc.page == 1:
        top = PAGE_H - 15
        box_h = 110
        canvas.setLineWidth(0.8)

        # Left column — company identity
        canvas.setFont("Times-Bold", 15)
        canvas.setFillColor(accent)
        canvas.drawString(LEFT, top - 18, company.get("name", "Abdullah Traders"))
        canvas.setFont("Times-Roman", 7.5)
        canvas.setFillColor(colors.HexColor("#374151"))
        for i, line in enumerate([
            company.get("address", ""),
            f"Tel: {company.get('phone', '')}  |  {company.get('email', '')}",
            f"NTN: {company.get('ntn', '')}  |  STRN: {company.get('strn', '')}",
        ]):
            if line.strip():
                canvas.drawString(LEFT, top - 32 - i * 11, line)

        # Right column — document title
        canvas.setFont("Times-Bold", 13)
        canvas.setFillColor(accent)
        canvas.drawRightString(PAGE_W - RIGHT, top - 18, "SALES QUOTATION")
        canvas.setFont("Times-Roman", 7.8)
        canvas.setFillColor(colors.HexColor("#374151"))
        meta_lines = [
            f"Our Ref:  {sq.our_ref or '—'}",
            f"Date:        {_fmt_date(sq.quote_date)}",
            f"Valid until: {_fmt_date(sq.valid_until)}",
            f"Client Ref:  {sq.client_ref or '—'}",
        ]
        for i, ml in enumerate(meta_lines):
            canvas.drawRightString(PAGE_W - RIGHT, top - 32 - i * 11, ml)

        # Horizontal rule
        canvas.setStrokeColor(accent)
        canvas.setLineWidth(1.2)
        canvas.line(LEFT, PAGE_H - 15 - box_h + 2, PAGE_W - RIGHT, PAGE_H - 15 - box_h + 2)

    # Footer
    canvas.setFont("Times-Roman", 7)
    canvas.setFillColor(colors.HexColor("#9CA3AF"))
    canvas.drawString(LEFT, 20, f"{company.get('name', 'Abdullah Traders')} | Quotation {sq.our_ref}")
    canvas.drawRightString(PAGE_W - RIGHT, 20, f"Page {doc.page}")
    canvas.restoreState()


# ----------------------------------------------------------------- main API --

def build_sales_quote_pdf(sq: SalesQuote, company: dict) -> bytes:
    """Return a Sales Quotation PDF as bytes.

    Buying prices are computed internally but NEVER written to the PDF.
    Only selling prices appear on the document.
    """
    accent = _accent_color(company.get("accent", "#EA7424"))
    st = _styles(accent)
    buf = io.BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        topMargin=130,
        bottomMargin=28 * mm,
        leftMargin=LEFT,
        rightMargin=RIGHT,
    )

    story = []

    # ---- Addressed to ----
    if sq.client_name:
        story.append(Paragraph(f"<b>Attn:</b> {sq.client_name}", st["body"]))
        story.append(Spacer(1, 6))

    # ---- Intro ----
    story.append(Paragraph(
        "Dear Sir/Madam,<br/>"
        "We are pleased to offer our best quotation for the following items as per your inquiry:",
        st["body"],
    ))
    story.append(Spacer(1, 10))

    # ---- Line items table ----
    cur = sq.currency
    hdr = ["#", "Description / Part No.", "Qty", "Unit", f"Unit Price\n({cur})", f"Total\n({cur})"]
    col_w = [
        10 * mm,  # #
        78 * mm,  # Description
        14 * mm,  # Qty
        14 * mm,  # Unit
        26 * mm,  # Unit Price
        26 * mm,  # Total
    ]

    data = [[Paragraph(f"<b>{h}</b>", st["head"]) for h in hdr]]
    for i, ln in enumerate(sq.lines, start=1):
        sp = ln.computed_sell_price
        total = ln.line_total
        pn = f"<i>{ln.part_number}</i><br/>" if ln.part_number else ""
        desc_cell = Paragraph(f"{pn}{ln.description}", st["cell"])
        data.append([
            Paragraph(str(i), st["cell"]),
            desc_cell,
            Paragraph(f"{ln.quantity:g}" if ln.quantity else "TBC", st["cell"]),
            Paragraph(ln.unit or "PCS", st["cell"]),
            Paragraph(f"{sp:,.2f}" if sp is not None else "TBC", st["right"]),
            Paragraph(f"{total:,.2f}" if total is not None else "—", st["right"]),
        ])

    # Grand total row
    gt = sq.grand_total
    data.append([
        Paragraph("", st["cell"]),
        Paragraph("", st["cell"]),
        Paragraph("", st["cell"]),
        Paragraph("", st["cell"]),
        Paragraph("<b>TOTAL</b>", st["right_b"]),
        Paragraph(f"<b>{cur} {gt:,.2f}</b>" if gt is not None else "<b>TBC</b>", st["right_b"]),
    ])

    tbl = Table(data, colWidths=col_w, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, 0),  accent),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  colors.white),
        ("FONTNAME",     (0, 0), (-1, 0),  "Times-Bold"),
        ("FONTSIZE",     (0, 0), (-1, 0),  8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F9FAFB")]),
        ("BACKGROUND",   (0, -1), (-1, -1), colors.HexColor("#FFF3E8")),
        ("LINEBELOW",    (0, 0),  (-1, 0),  0.6, accent),
        ("LINEBELOW",    (0, -2), (-1, -2), 1.0, accent),
        ("LINEBELOW",    (0, -1), (-1, -1), 0.4, colors.HexColor("#D1D5DB")),
        ("GRID",         (0, 0),  (-1, -1), 0.3, colors.HexColor("#E5E7EB")),
        ("VALIGN",       (0, 0),  (-1, -1), "MIDDLE"),
        ("TOPPADDING",   (0, 0),  (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0),  (-1, -1), 4),
        ("LEFTPADDING",  (0, 0),  (-1, -1), 5),
        ("RIGHTPADDING", (0, 0),  (-1, -1), 5),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 12))

    # ---- Terms block ----
    terms = [
        f"<b>Currency:</b> {cur}",
        f"<b>Delivery terms:</b> {sq.delivery_terms}",
        f"<b>Payment terms:</b> {sq.payment_terms}",
        f"<b>Validity:</b> {_fmt_date(sq.valid_until)}",
        "<b>Prices:</b> Exclusive of sales tax. GST / sales tax applicable as per law.",
    ]
    for t in terms:
        story.append(Paragraph(t, st["body"]))
    story.append(Spacer(1, 6))

    if sq.notes:
        story.append(Paragraph(f"<b>Notes:</b> {sq.notes}", st["body"]))
        story.append(Spacer(1, 6))

    # ---- Closing ----
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "We look forward to your valued order. Please feel free to contact us for any clarification.",
        st["body"],
    ))
    story.append(Spacer(1, 20))
    story.append(Paragraph(f"<b>{company.get('name', 'Abdullah Traders')}</b>", st["bold"]))
    story.append(Paragraph(company.get("email", ""), st["body"]))

    doc.build(
        story,
        onFirstPage=lambda c, d: _header(c, d, company, accent, sq),
        onLaterPages=lambda c, d: _header(c, d, company, accent, sq),
    )
    return buf.getvalue()
