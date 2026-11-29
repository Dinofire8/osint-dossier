"""
report.py — full dossier PDF export
"""

import re
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape
from modules.helpers import now, target_dir, slug


# ── Colour palette ────────────────────────────────────────────────────────────
DARK      = "#0d1117"
DARK2     = "#161b22"
ACCENT    = "#1a1a2e"
CYAN      = "#0e7490"
CYAN_LIGHT= "#cffafe"
RED       = "#dc2626"
RED_LIGHT = "#fee2e2"
YELLOW    = "#d97706"
YEL_LIGHT = "#fef3c7"
GREY_LIGHT= "#f8fafc"
GREY_MID  = "#e2e8f0"
TEXT_DARK = "#0f172a"
TEXT_DIM  = "#64748b"
WHITE     = "#ffffff"


def generate_dossier_pdf(target_name: str, meta: dict) -> Path:
    """
    Generate a full OSINT dossier PDF for a target.
    Saved to targets/{slug}/dossier-{slug}.pdf
    Returns the output path.
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable, KeepTogether, PageBreak,
    )
    from reportlab.platypus.flowables import HRFlowable

    d        = target_dir(target_name)
    d.mkdir(parents=True, exist_ok=True)
    pdf_path = d / f"dossier-{slug(target_name)}.pdf"

    PAGE_W = A4[0] - 4*cm  # usable width

    doc = SimpleDocTemplate(
        str(pdf_path), pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=2.5*cm, bottomMargin=2*cm,
        title=f"OSINT Dossier — {meta.get('name', target_name)}",
        author="osint-dossier",
    )

    # ── Styles ────────────────────────────────────────────────────────────────
    C = colors

    def hex_color(h):
        return C.HexColor(h)

    styles = getSampleStyleSheet()

    title_s = ParagraphStyle("dt", parent=styles["Title"],
        fontSize=22, textColor=hex_color(WHITE),
        spaceAfter=2, leading=26)

    sub_s = ParagraphStyle("ds", parent=styles["Normal"],
        fontSize=10, textColor=hex_color(CYAN_LIGHT),
        spaceAfter=1)

    h2_s = ParagraphStyle("dh2", parent=styles["Heading2"],
        fontSize=12, textColor=hex_color(WHITE),
        spaceBefore=0, spaceAfter=4,
        backColor=hex_color(ACCENT),
        borderPad=6, leading=16)

    body_s = ParagraphStyle("db", parent=styles["Normal"],
        fontSize=9, textColor=hex_color(TEXT_DARK),
        spaceAfter=3, leading=13)

    dim_s = ParagraphStyle("ddim", parent=styles["Normal"],
        fontSize=8, textColor=hex_color(TEXT_DIM),
        spaceAfter=2, leading=11)

    meta_key_s = ParagraphStyle("dmk", parent=styles["Normal"],
        fontSize=9, textColor=hex_color(TEXT_DIM), leading=13)

    meta_val_s = ParagraphStyle("dmv", parent=styles["Normal"],
        fontSize=9, textColor=hex_color(TEXT_DARK),
        fontName="Helvetica-Bold", leading=13)

    def hr():
        return HRFlowable(width="100%", thickness=0.5,
                          color=hex_color(GREY_MID), spaceAfter=6, spaceBefore=2)

    def section_header(title: str, colour: str = ACCENT):
        return Table(
            [[Paragraph(f"<b>{title}</b>", ParagraphStyle(
                "sh", parent=styles["Normal"],
                fontSize=11, textColor=hex_color(WHITE),
                leading=14,
            ))]],
            colWidths=[PAGE_W],
            style=TableStyle([
                ("BACKGROUND", (0,0), (-1,-1), hex_color(colour)),
                ("TOPPADDING",    (0,0), (-1,-1), 6),
                ("BOTTOMPADDING", (0,0), (-1,-1), 6),
                ("LEFTPADDING",   (0,0), (-1,-1), 10),
            ])
        )

    def data_table(headers: list, rows: list, col_widths: list,
                   header_bg: str = ACCENT, alt_bg: str = GREY_LIGHT):
        if not rows:
            return None
        table_rows = [headers] + rows
        t = Table(table_rows, colWidths=col_widths, repeatRows=1)
        style = [
            ("BACKGROUND",    (0,0), (-1,0),  hex_color(header_bg)),
            ("TEXTCOLOR",     (0,0), (-1,0),  hex_color(WHITE)),
            ("FONTNAME",      (0,0), (-1,0),  "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,-1), 8),
            ("TOPPADDING",    (0,0), (-1,-1), 4),
            ("BOTTOMPADDING", (0,0), (-1,-1), 4),
            ("LEFTPADDING",   (0,0), (-1,-1), 6),
            ("RIGHTPADDING",  (0,0), (-1,-1), 6),
            ("GRID",          (0,0), (-1,-1), 0.3, hex_color(GREY_MID)),
            ("VALIGN",        (0,0), (-1,-1), "TOP"),
            ("WORDWRAP",      (0,0), (-1,-1), True),
        ]
        for i in range(1, len(table_rows)):
            bg = alt_bg if i % 2 == 0 else WHITE
            style.append(("BACKGROUND", (0,i), (-1,i), hex_color(bg)))
        t.setStyle(TableStyle(style))
        return t

    def esc(text) -> str:
        """Escape user data for reportlab's XML-ish Paragraph markup ('<', '&' crash it)."""
        return _xml_escape(str(text))

    def p(text, style=None):
        if not text:
            return Paragraph("—", style or body_s)
        text = str(text)
        # Our own header cells are "<b>Label</b>"; everything else is user data
        if not re.fullmatch(r"<b>[^<>&]*</b>", text):
            text = esc(text)
        return Paragraph(text, style or body_s)

    def sp(h=0.2):
        return Spacer(1, h*cm)

    # ── Cover block ───────────────────────────────────────────────────────────
    name    = meta.get("name", target_name)
    ttype   = meta.get("type", "person").upper()
    facts   = meta.get("facts", {})
    created = meta.get("created", now())
    summary = meta.get("summary", "")

    cover_inner = [
        [Paragraph(f"<b>{esc(name)}</b>", title_s)],
        [Paragraph(f"{ttype}  ·  Generated {now()}", sub_s)],
    ]
    if summary:
        cover_inner.append([sp(0.3)])
        cover_inner.append([Paragraph(esc(summary), ParagraphStyle(
            "cov_sum", parent=styles["Normal"],
            fontSize=10, textColor=hex_color(CYAN_LIGHT), leading=14,
        ))])

    cover = Table(cover_inner, colWidths=[PAGE_W], style=TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), hex_color(DARK)),
        ("TOPPADDING",    (0,0), (-1,-1), 12),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
        ("LEFTPADDING",   (0,0), (-1,-1), 14),
        ("RIGHTPADDING",  (0,0), (-1,-1), 14),
    ]))

    story = [cover, sp(0.4)]

    # ── Facts / key details ───────────────────────────────────────────────────
    if facts:
        story.append(section_header("Key Details"))
        story.append(sp(0.15))
        fact_rows = []
        field_order = ["DOB", "Age", "Real name", "Location", "Employer", "Phone"]
        shown = set()
        for field in field_order:
            if facts.get(field):
                fact_rows.append([
                    Paragraph(field, meta_key_s),
                    Paragraph(esc(facts[field]), meta_val_s),
                ])
                shown.add(field)
        for k, v in facts.items():
            if k not in shown:
                fact_rows.append([Paragraph(esc(k), meta_key_s), Paragraph(esc(v), meta_val_s)])

        t = data_table(
            [Paragraph("<b>Field</b>", dim_s), Paragraph("<b>Value</b>", dim_s)],
            fact_rows,
            [4*cm, PAGE_W - 4*cm],
        )
        if t:
            story += [t, sp(0.4)]

    # ── Emails ────────────────────────────────────────────────────────────────
    emails = meta.get("emails", [])
    if emails:
        story.append(section_header("Email Addresses"))
        story.append(sp(0.15))
        rows = []
        for e in emails:
            v = "✓ Verified" if e.get("verified") else "Unverified"
            rows.append([
                p(e.get("email","")),
                p(v),
                p(e.get("source","")),
                p(e.get("notes","")),
            ])
        t = data_table(
            [p("<b>Email</b>"), p("<b>Status</b>"), p("<b>Source</b>"), p("<b>Notes</b>")],
            rows,
            [6.5*cm, 2.8*cm, 3*cm, PAGE_W-12.3*cm],
        )
        if t:
            story += [t, sp(0.4)]

    # ── Aliases ───────────────────────────────────────────────────────────────
    aliases = meta.get("aliases", [])
    if aliases:
        story.append(section_header("Aliases & Usernames"))
        story.append(sp(0.15))
        rows = []
        for a in aliases:
            rows.append([
                p(a.get("alias","")),
                p(a.get("context","")),
                p(a.get("platform","")),
                p(a.get("confidence","")),
                p(a.get("source","")),
            ])
        t = data_table(
            [p("<b>Alias</b>"), p("<b>Context</b>"), p("<b>Platform</b>"),
             p("<b>Confidence</b>"), p("<b>Source</b>")],
            rows,
            [4*cm, 3*cm, 3*cm, 2.5*cm, PAGE_W-12.5*cm],
        )
        if t:
            story += [t, sp(0.4)]

    # ── Social media ──────────────────────────────────────────────────────────
    social = meta.get("social", [])
    if social:
        story.append(section_header("Social Media"))
        story.append(sp(0.15))
        rows = []
        for s in social:
            rows.append([
                p(s.get("platform","")),
                p(s.get("username","") or "—"),
                p(s.get("url","") or "—"),
                p(s.get("notes","")),
            ])
        t = data_table(
            [p("<b>Platform</b>"), p("<b>Username</b>"), p("<b>URL</b>"), p("<b>Notes</b>")],
            rows,
            [3.5*cm, 3.5*cm, 5*cm, PAGE_W-12*cm],
        )
        if t:
            story += [t, sp(0.4)]

    # ── Physical description ──────────────────────────────────────────────────
    physical = meta.get("physical", {})
    vehicles = meta.get("vehicles", [])
    if physical or vehicles:
        story.append(section_header("Physical & Vehicles"))
        story.append(sp(0.15))
        if physical:
            rows = []
            for k, label in [("height","Height"),("build","Build"),("hair","Hair"),
                              ("eyes","Eyes"),("marks","Distinguishing Marks"),
                              ("last_seen_wearing","Last Seen Wearing")]:
                if physical.get(k):
                    rows.append([Paragraph(label, meta_key_s),
                                 Paragraph(esc(physical[k]), meta_val_s)])
            t = data_table(
                [p("<b>Field</b>"), p("<b>Value</b>")],
                rows, [4*cm, PAGE_W-4*cm],
            )
            if t:
                story += [t, sp(0.2)]

        if vehicles:
            rows = []
            for v in vehicles:
                desc = " ".join(filter(None,[v.get("year"),v.get("colour"),
                                             v.get("make"),v.get("model")]))
                rows.append([
                    p(v.get("plate","")),
                    p(v.get("type","")),
                    p(desc),
                    p(v.get("registered_to","") or "—"),
                    p(v.get("confidence","")),
                ])
            t = data_table(
                [p("<b>Plate</b>"), p("<b>Type</b>"), p("<b>Description</b>"),
                 p("<b>Reg. To</b>"), p("<b>Confidence</b>")],
                rows,
                [3*cm, 2*cm, 5*cm, 3.5*cm, PAGE_W-13.5*cm],
            )
            if t:
                story += [t, sp(0.4)]

    # ── Addresses ─────────────────────────────────────────────────────────────
    addresses = meta.get("addresses", [])
    if addresses:
        story.append(section_header("Known Addresses"))
        story.append(sp(0.15))
        rows = []
        for a in addresses:
            period = f"{a.get('date_from','?')} → {a.get('date_to','?')}"
            rows.append([
                p(a.get("address","")),
                p(a.get("type","")),
                p(period),
                p(a.get("confidence","")),
                p(a.get("source","")),
            ])
        t = data_table(
            [p("<b>Address</b>"), p("<b>Type</b>"), p("<b>Period</b>"),
             p("<b>Confidence</b>"), p("<b>Source</b>")],
            rows,
            [5.5*cm, 2*cm, 3.5*cm, 2.5*cm, PAGE_W-13.5*cm],
        )
        if t:
            story += [t, sp(0.4)]

    # ── Domains ───────────────────────────────────────────────────────────────
    domains = meta.get("domains", [])
    if domains:
        story.append(section_header("Domains & Infrastructure"))
        story.append(sp(0.15))
        rows = []
        for d2 in domains:
            rows.append([
                p(d2.get("domain","")),
                p(d2.get("type","")),
                p(d2.get("source","")),
                p(d2.get("notes","")),
            ])
        t = data_table(
            [p("<b>Domain</b>"), p("<b>Type</b>"), p("<b>Source</b>"), p("<b>Notes</b>")],
            rows,
            [6*cm, 2.5*cm, 3*cm, PAGE_W-11.5*cm],
        )
        if t:
            story += [t, sp(0.4)]

    # ── Breaches ──────────────────────────────────────────────────────────────
    breaches = meta.get("breaches", [])
    if breaches:
        story.append(section_header("Data Breaches", colour=RED))
        story.append(sp(0.15))
        rows = []
        for b in breaches:
            rows.append([
                p(b.get("name","")),
                p(b.get("date","?")),
                p(b.get("data_types","")),
                p(b.get("source","")),
            ])
        t = data_table(
            [p("<b>Breach</b>"), p("<b>Date</b>"), p("<b>Data Types</b>"), p("<b>Source</b>")],
            rows,
            [4*cm, 2.5*cm, 6*cm, PAGE_W-12.5*cm],
            header_bg=RED,
        )
        if t:
            story += [t, sp(0.4)]

    # ── Relationships ─────────────────────────────────────────────────────────
    rels = meta.get("relationships", [])
    if rels:
        story.append(section_header("Relationships", colour="#4a1d96"))
        story.append(sp(0.15))
        rows = []
        for r in rels:
            p2     = r.get("person", {})
            facts2 = p2.get("facts", {})
            emails2 = p2.get("emails", [])
            email_str = emails2[0]["email"] if emails2 else "—"
            rows.append([
                p(p2.get("name","?")),
                p(r.get("type","?")),
                p(facts2.get("Age","")),
                p(facts2.get("Location","")),
                p(email_str),
            ])
        t = data_table(
            [p("<b>Name</b>"), p("<b>Type</b>"), p("<b>Age</b>"),
             p("<b>Location</b>"), p("<b>Email</b>")],
            rows,
            [4*cm, 2.5*cm, 1.5*cm, 4*cm, PAGE_W-12*cm],
            header_bg="#4a1d96",
        )
        if t:
            story += [t, sp(0.4)]

    # ── Timeline ──────────────────────────────────────────────────────────────
    timeline = sorted(meta.get("timeline", []), key=lambda e: e.get("date",""))
    if timeline:
        story.append(section_header("Timeline", colour="#92400e"))
        story.append(sp(0.15))
        rows = []
        for e in timeline:
            rows.append([
                p(e.get("date","")),
                p(e.get("title","")),
                p(e.get("detail","")),
                p(e.get("source","")),
            ])
        t = data_table(
            [p("<b>Date</b>"), p("<b>Event</b>"), p("<b>Detail</b>"), p("<b>Source</b>")],
            rows,
            [2.5*cm, 4*cm, 6*cm, PAGE_W-12.5*cm],
            header_bg="#92400e",
        )
        if t:
            story += [t, sp(0.4)]

    # ── Notes ─────────────────────────────────────────────────────────────────
    notes = meta.get("notes", [])
    if notes:
        story.append(section_header("Notes", colour="#065f46"))
        story.append(sp(0.15))
        for n in notes:
            note_block = Table(
                [[
                    Paragraph(esc(n.get("date","")), dim_s),
                    Paragraph(esc(n.get("content","")).replace("\n","<br/>"), body_s),
                ]],
                colWidths=[3*cm, PAGE_W-3*cm],
                style=TableStyle([
                    ("VALIGN",        (0,0), (-1,-1), "TOP"),
                    ("LEFTPADDING",   (0,0), (-1,-1), 6),
                    ("TOPPADDING",    (0,0), (-1,-1), 3),
                    ("BOTTOMPADDING", (0,0), (-1,-1), 3),
                    ("LINEBELOW",     (0,0), (-1,-1), 0.3, hex_color(GREY_MID)),
                ])
            )
            story.append(note_block)
        story.append(sp(0.4))

    # ── Footer line ───────────────────────────────────────────────────────────
    story.append(hr())
    story.append(Paragraph(
        f"Generated by osint-dossier  ·  {now()}  ·  CONFIDENTIAL — FOR AUTHORISED USE ONLY",
        ParagraphStyle("foot", parent=styles["Normal"],
            fontSize=7, textColor=hex_color(TEXT_DIM),
            alignment=1)  # centre
    ))

    doc.build(story)
    return pdf_path
