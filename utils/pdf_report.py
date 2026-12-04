"""
pdf_report.py
--------------
Builds the "Patient Profile & Health Report" PDF.

It contains the patient's face photo (if captured), their personal and
medical details, the latest health score, AI risk predictions, key factors
and recommendations. Works with or without a health record / photo.
"""

import io
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
    Image, KeepTogether,
)

from utils.photo import circular_png

TEAL = colors.HexColor("#0d9488")
TEAL_DARK = colors.HexColor("#0f766e")
SKY = colors.HexColor("#0ea5e9")
INK = colors.HexColor("#0f2a33")
MUTED = colors.HexColor("#64808c")
SOFT = colors.HexColor("#e8f6f5")
LINE = colors.HexColor("#cfe3e2")
GREEN = colors.HexColor("#16a34a")
AMBER = colors.HexColor("#d97706")
RED = colors.HexColor("#dc2626")

PAGE_W, PAGE_H = A4
MARGIN = 1.8 * cm
HEADER_H = 3.1 * cm


def _risk_style(pct):
    if pct >= 60:
        return "High", RED
    if pct >= 30:
        return "Moderate", AMBER
    return "Low", GREEN


def _draw_page(canvas, doc):
    canvas.saveState()
    # header band
    canvas.setFillColor(TEAL_DARK)
    canvas.rect(0, PAGE_H - HEADER_H, PAGE_W, HEADER_H, stroke=0, fill=1)
    canvas.setFillColor(SKY)
    canvas.rect(PAGE_W * 0.62, PAGE_H - HEADER_H, PAGE_W * 0.38, HEADER_H, stroke=0, fill=1)
    canvas.setFillColor(TEAL)
    canvas.rect(PAGE_W * 0.35, PAGE_H - HEADER_H, PAGE_W * 0.27, HEADER_H, stroke=0, fill=1)

    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 20)
    canvas.drawString(MARGIN, PAGE_H - 1.45 * cm, "HealthTwin")
    canvas.setFont("Helvetica", 10.5)
    canvas.drawString(MARGIN, PAGE_H - 2.15 * cm, "Patient Profile & Health Report")
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 1.45 * cm,
                           datetime.now().strftime("%d %b %Y"))
    canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 2.05 * cm,
                           datetime.now().strftime("%I:%M %p"))

    # footer
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN, 1.5 * cm, PAGE_W - MARGIN, 1.5 * cm)
    canvas.setFillColor(MUTED)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(MARGIN, 1.0 * cm,
                      "AI-generated for informational purposes only - not a medical diagnosis.")
    canvas.drawRightString(PAGE_W - MARGIN, 1.0 * cm, f"Page {doc.page}")
    canvas.restoreState()


def _val(x, suffix=""):
    if x is None or x == "":
        return "-"
    return f"{x}{suffix}"


def build_report(target, user, record=None, xai=None, tips=None, top_habit_changes=None,
                 profile=None, photo_bytes=None):
    """
    target: a file path or a file-like object (e.g. io.BytesIO).
    Returns the same target.
    """
    xai = xai or {}
    tips = tips or []
    top_habit_changes = top_habit_changes or []
    profile = profile or {}

    base = getSampleStyleSheet()
    h2 = ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12.5,
                        textColor=TEAL_DARK, spaceBefore=14, spaceAfter=6)
    normal = ParagraphStyle("n", parent=base["Normal"], fontName="Helvetica", fontSize=9.5,
                            textColor=INK, leading=13.5)
    small = ParagraphStyle("s", parent=normal, fontSize=8.5, textColor=MUTED)
    name_style = ParagraphStyle("name", parent=normal, fontName="Helvetica-Bold", fontSize=18,
                                leading=22, textColor=INK)
    label = ParagraphStyle("label", parent=normal, fontSize=8, textColor=MUTED, leading=10)
    cell = ParagraphStyle("cell", parent=normal, fontSize=9.5, leading=12.5)
    bigscore = ParagraphStyle("bigscore", parent=normal, leading=38)

    doc = BaseDocTemplate(target, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                          topMargin=HEADER_H + 0.8 * cm, bottomMargin=2.0 * cm,
                          title="Patient Profile & Health Report",
                          author="Health Digital Twin")
    frame = Frame(MARGIN, 2.0 * cm, PAGE_W - 2 * MARGIN, PAGE_H - HEADER_H - 0.8 * cm - 2.0 * cm,
                  id="main", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=_draw_page)])
    content_w = PAGE_W - 2 * MARGIN

    story = []

    # ------------------------------------------------------------------
    # Patient card: photo + identity
    # ------------------------------------------------------------------
    if photo_bytes:
        try:
            photo_flow = Image(io.BytesIO(circular_png(photo_bytes)), width=3.6 * cm, height=3.6 * cm)
        except Exception:
            photo_flow = Paragraph("No photo", small)
    else:
        photo_flow = Paragraph("<para align='center'>No photo<br/>on file</para>", small)

    gender = str(user.get("gender") or "-").title()
    age = user.get("age")
    bits = [f"{age} yrs" if age else None, gender if gender != "-" else None,
            profile.get("blood_group") and f"Blood group {profile['blood_group']}"]
    sub = "  |  ".join(b for b in bits if b)

    ident = [
        Paragraph(user.get("name", "-"), name_style),
        Paragraph(sub or "&nbsp;", normal),
        Spacer(1, 4),
        Paragraph(f"<font color='#64808c'>Email</font>  {user.get('email', '-')}", normal),
        Paragraph(f"<font color='#64808c'>Phone</font>  {_val(profile.get('phone'))}", normal),
        Paragraph(f"<font color='#64808c'>Patient ID</font>  HT-{int(user.get('id', 0)):05d}", normal),
    ]
    card = Table([[photo_flow, ident]], colWidths=[4.4 * cm, content_w - 4.4 * cm])
    card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), SOFT),
        ("ROUNDEDCORNERS", [10, 10, 10, 10]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(card)

    # ------------------------------------------------------------------
    # Personal & medical details
    # ------------------------------------------------------------------
    story.append(Paragraph("Personal Details", h2))
    height, weight = profile.get("height_cm"), profile.get("weight_kg")
    details = [
        ("Date of birth", _val(profile.get("date_of_birth"))),
        ("Height / Weight", f"{_val(height, ' cm')}  /  {_val(weight, ' kg')}"),
        ("City", _val(profile.get("city"))),
        ("Address", _val(profile.get("address"))),
        ("Emergency contact", f"{_val(profile.get('emergency_name'))}  ({_val(profile.get('emergency_phone'))})"),
    ]
    t = Table([[Paragraph(k, label), Paragraph(v, cell)] for k, v in details],
              colWidths=[4.2 * cm, content_w - 4.2 * cm])
    t.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(t)

    story.append(Paragraph("Medical Background", h2))
    med = [
        ("Known allergies", _val(profile.get("allergies"))),
        ("Existing conditions", _val(profile.get("conditions"))),
        ("Current medications", _val(profile.get("medications"))),
    ]
    t = Table([[Paragraph(k, label), Paragraph(str(v).replace("\n", "<br/>"), cell)] for k, v in med],
              colWidths=[4.2 * cm, content_w - 4.2 * cm])
    t.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(t)

    # ------------------------------------------------------------------
    # Health score + sub-scores + vitals
    # ------------------------------------------------------------------
    if record:
        story.append(Paragraph("Digital Twin Health Score", h2))
        score = record["health_score"]
        big = Table([[
            Paragraph(f"<font size='30' color='#0f766e'><b>{score}</b></font>"
                      f"<font size='11' color='#64808c'> / 100</font>", bigscore),
            Paragraph(f"Recorded {record.get('recorded_at', '')} (UTC)", small),
        ]], colWidths=[6 * cm, content_w - 6 * cm])
        big.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        story.append(big)
        story.append(Spacer(1, 6))

        sub = Table([
            ["Metabolic", "Cardiovascular", "Sleep", "Activity"],
            [record["metabolic_score"], record["cardio_score"],
             record["sleep_score"], record["activity_score"]],
        ], colWidths=[content_w / 4] * 4)
        sub.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), TEAL_DARK),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("FONTSIZE", (0, 1), (-1, 1), 14),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 1), (-1, 1), INK),
            ("BACKGROUND", (0, 1), (-1, 1), SOFT),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LINEAFTER", (0, 0), (-2, -1), 0.5, colors.white),
        ]))
        story.append(sub)

        story.append(Paragraph("Latest Vitals", h2))
        vit = [
            ["BMI", _val(record.get("bmi")), "Blood pressure",
             f"{int(record['systolic_bp'])}/{int(record['diastolic_bp'])} mmHg"],
            ["Glucose", f"{int(record['glucose'])} mg/dL", "Sleep", f"{record['sleep_hours']} h / night"],
            ["Activity", f"{int(record['activity_min_per_week'])} min / week", "Water", f"{record['water_intake_l']} L / day"],
        ]
        vt = Table([[Paragraph(a, label), Paragraph(f"<b>{b}</b>", cell),
                     Paragraph(c, label), Paragraph(f"<b>{d}</b>", cell)] for a, b, c, d in vit],
                   colWidths=[2.6 * cm, content_w / 2 - 2.6 * cm, 3.2 * cm, content_w / 2 - 3.2 * cm])
        vt.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ]))
        story.append(vt)

        # risks with coloured level chips
        risk_heading = Paragraph("Predicted Chronic Disease Risk", h2)
        rows = [["Condition", "Predicted risk", "Level"]]
        styles = [
            ("BACKGROUND", (0, 0), (-1, 0), TEAL_DARK),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
        ]
        for i, (lbl, key) in enumerate([("Diabetes", "diabetes_risk"),
                                        ("Hypertension", "hypertension_risk"),
                                        ("Heart disease", "heart_risk")], start=1):
            pct = record[key]
            level, col = _risk_style(pct)
            rows.append([lbl, f"{pct}%", level])
            styles += [("TEXTCOLOR", (2, i), (2, i), col), ("FONTNAME", (2, i), (2, i), "Helvetica-Bold")]
        rt = Table(rows, colWidths=[content_w * 0.5, content_w * 0.25, content_w * 0.25])
        rt.setStyle(TableStyle(styles))
        story.append(KeepTogether([risk_heading, rt]))

        if xai:
            story.append(Paragraph("Key Contributing Factors (Explainable AI)", h2))
            for disease, factors in xai.items():
                names = ", ".join(f["friendly_name"] for f in factors if f["feature"] != "none")
                if names:
                    story.append(Paragraph(f"<b>{disease.title()}:</b> {names}", normal))
                    story.append(Spacer(1, 3))

        if top_habit_changes:
            habit_heading = Paragraph("Highest-Impact Recommended Changes", h2)
            data = [["Change", "Avg. risk reduction", "Score gain"]]
            for h in top_habit_changes[:5]:
                data.append([h["change"], f"{h['risk_reduction_pct']} pts", f"+{h['health_score_gain']}"])
            ht = Table(data, colWidths=[content_w * 0.56, content_w * 0.24, content_w * 0.20])
            ht.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), TEAL_DARK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ]))
            story.append(KeepTogether([habit_heading, ht]))

        if tips:
            story.append(Paragraph("Personalised Recommendations", h2))
            for tip in tips:
                story.append(Paragraph(f"&bull;&nbsp; {tip}", normal))
                story.append(Spacer(1, 3))
    else:
        story.append(Spacer(1, 10))
        story.append(Paragraph(
            "<i>No health check-in has been logged yet, so scores and risk predictions are not "
            "included. Log a check-in on the dashboard and regenerate this report.</i>", small))

    story.append(Spacer(1, 18))
    story.append(Paragraph(
        "<i>This report is generated by an AI-based predictive model for informational purposes only "
        "and does not constitute a medical diagnosis. Please consult a qualified healthcare "
        "professional for clinical decisions.</i>", small))

    doc.build(story)
    return target
