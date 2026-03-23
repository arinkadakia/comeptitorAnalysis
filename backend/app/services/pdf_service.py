"""
PDF generation service — produces a comprehensive research report PDF.
"""
import io
import logging
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable, KeepTogether,
)
from reportlab.platypus.flowables import HRFlowable

logger = logging.getLogger(__name__)

# ── Brand colours ──────────────────────────────────────────────────────────────
BRAND_DARK   = colors.HexColor("#0f172a")
BRAND_BLUE   = colors.HexColor("#2563eb")
BRAND_LIGHT  = colors.HexColor("#f8fafc")
BRAND_BORDER = colors.HexColor("#e2e8f0")
BRAND_MUTED  = colors.HexColor("#64748b")
BRAND_GREEN  = colors.HexColor("#16a34a")
BRAND_RED    = colors.HexColor("#dc2626")
BRAND_AMBER  = colors.HexColor("#d97706")


def _styles():
    base = getSampleStyleSheet()
    custom = {}

    custom["cover_title"] = ParagraphStyle(
        "cover_title", parent=base["Title"],
        fontSize=32, textColor=BRAND_DARK, leading=38,
        alignment=TA_LEFT, spaceAfter=8,
    )
    custom["cover_sub"] = ParagraphStyle(
        "cover_sub", parent=base["Normal"],
        fontSize=13, textColor=BRAND_MUTED, leading=18,
        alignment=TA_LEFT, spaceAfter=4,
    )
    custom["h1"] = ParagraphStyle(
        "h1", parent=base["Heading1"],
        fontSize=18, textColor=BRAND_DARK, leading=24,
        spaceBefore=20, spaceAfter=8,
        borderPad=0,
    )
    custom["h2"] = ParagraphStyle(
        "h2", parent=base["Heading2"],
        fontSize=13, textColor=BRAND_BLUE, leading=18,
        spaceBefore=14, spaceAfter=6,
    )
    custom["h3"] = ParagraphStyle(
        "h3", parent=base["Heading3"],
        fontSize=11, textColor=BRAND_DARK, leading=15,
        spaceBefore=10, spaceAfter=4,
    )
    custom["body"] = ParagraphStyle(
        "body", parent=base["Normal"],
        fontSize=10, textColor=BRAND_DARK, leading=15,
        alignment=TA_JUSTIFY, spaceAfter=6,
    )
    custom["bullet"] = ParagraphStyle(
        "bullet", parent=base["Normal"],
        fontSize=10, textColor=BRAND_DARK, leading=14,
        leftIndent=16, spaceAfter=3,
        bulletIndent=4,
    )
    custom["muted"] = ParagraphStyle(
        "muted", parent=base["Normal"],
        fontSize=9, textColor=BRAND_MUTED, leading=13,
        spaceAfter=3,
    )
    custom["label"] = ParagraphStyle(
        "label", parent=base["Normal"],
        fontSize=8, textColor=BRAND_MUTED, leading=12,
        spaceAfter=1, spaceBefore=0,
    )
    custom["value"] = ParagraphStyle(
        "value", parent=base["Normal"],
        fontSize=10, textColor=BRAND_DARK, leading=14,
        spaceAfter=0, fontName="Helvetica-Bold",
    )
    return custom


def _divider():
    return HRFlowable(width="100%", thickness=1, color=BRAND_BORDER, spaceAfter=10, spaceBefore=4)


def _section_header(text: str, styles: dict):
    return [
        Paragraph(text, styles["h1"]),
        _divider(),
    ]


def _safe(val, fallback="—") -> str:
    if val is None:
        return fallback
    s = str(val).strip()
    return s if s else fallback


def _bullet_list(items: list, styles: dict) -> list:
    out = []
    for item in items:
        text = item if isinstance(item, str) else str(item)
        if text.strip():
            out.append(Paragraph(f"• {text}", styles["bullet"]))
    return out


def generate_report_pdf(job_data: dict) -> bytes:
    """
    Generate a comprehensive PDF report from the full job data dict.
    Returns raw PDF bytes.
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.85 * inch,
        bottomMargin=0.85 * inch,
        title="Competitive Intelligence Report",
    )

    styles = _styles()
    story = []

    job         = job_data.get("job", {})
    target      = job_data.get("target_company") or {}
    competitors = job_data.get("competitors") or []
    insights    = job_data.get("insights") or []
    reports     = job_data.get("reports") or []

    company_name  = _safe(job.get("company_name"), "Unknown Company")
    website       = _safe(job.get("website"))
    research_goal = _safe(job.get("research_goal"))
    generated_at  = datetime.utcnow().strftime("%B %d, %Y")

    # ── Cover page ────────────────────────────────────────────────────────────
    story.append(Spacer(1, 1.2 * inch))

    # Blue accent bar
    story.append(Table(
        [[""]],
        colWidths=[6.8 * inch], rowHeights=[6],
        style=TableStyle([("BACKGROUND", (0,0), (-1,-1), BRAND_BLUE)]),
    ))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("Competitive Intelligence Report", styles["cover_sub"]))
    story.append(Paragraph(company_name, styles["cover_title"]))
    story.append(Paragraph(website, styles["cover_sub"]))
    story.append(Spacer(1, 0.25 * inch))
    story.append(Paragraph(f"Research Goal: {research_goal}", styles["muted"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph(f"Generated {generated_at}", styles["muted"]))
    story.append(Spacer(1, 1.5 * inch))

    # Summary stats row
    n_competitors = len(competitors)
    n_insights    = len(insights)
    n_reports     = len(reports)

    stats_data = [[
        Paragraph(str(n_competitors), styles["value"]),
        Paragraph(str(n_insights), styles["value"]),
        Paragraph(str(n_reports), styles["value"]),
    ], [
        Paragraph("Competitors Analyzed", styles["label"]),
        Paragraph("Strategic Insights", styles["label"]),
        Paragraph("Reports Generated", styles["label"]),
    ]]
    stats_table = Table(stats_data, colWidths=[2.2 * inch] * 3)
    stats_table.setStyle(TableStyle([
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("BACKGROUND", (0,0), (-1,-1), BRAND_LIGHT),
        ("BOX", (0,0), (-1,-1), 1, BRAND_BORDER),
        ("INNERGRID", (0,0), (-1,-1), 0.5, BRAND_BORDER),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))
    story.append(stats_table)
    story.append(PageBreak())

    # ── Find comprehensive report ─────────────────────────────────────────────
    comprehensive = next((r for r in reports if r.get("report_type") == "comprehensive"), None)
    exec_summary_report = next((r for r in reports if r.get("report_type") == "executive_summary"), None)

    # ── Executive Summary ─────────────────────────────────────────────────────
    story.extend(_section_header("Executive Summary", styles))

    exec_text = None
    if exec_summary_report:
        exec_text = exec_summary_report.get("executive_summary")
        sc = exec_summary_report.get("structured_content") or {}
        if not exec_text and sc:
            exec_text = sc.get("situation") or sc.get("opportunity")
    if comprehensive and not exec_text:
        sc = comprehensive.get("structured_content") or {}
        exec_text = sc.get("executive_narrative") or comprehensive.get("executive_summary")
    if not exec_text:
        exec_text = f"Competitive intelligence analysis for {company_name}, covering {n_competitors} competitors and {n_insights} strategic insights."

    story.append(Paragraph(exec_text, styles["body"]))

    # Key findings
    key_findings = []
    if comprehensive:
        sc = comprehensive.get("structured_content") or {}
        key_findings = sc.get("key_findings") or []
    if not key_findings and exec_summary_report:
        sc = exec_summary_report.get("structured_content") or {}
        key_findings = sc.get("key_findings") or []

    if key_findings:
        story.append(Spacer(1, 0.1 * inch))
        story.append(Paragraph("Key Findings", styles["h2"]))
        story.extend(_bullet_list(key_findings[:8], styles))

    story.append(PageBreak())

    # ── Competitor Landscape ──────────────────────────────────────────────────
    story.extend(_section_header("Competitor Landscape", styles))
    story.append(Paragraph(
        f"Analysis of {n_competitors} direct competitors identified in {company_name}'s market.",
        styles["body"],
    ))
    story.append(Spacer(1, 0.1 * inch))

    for comp in competitors:
        name     = _safe(comp.get("name"))
        site     = _safe(comp.get("website", ""))
        desc     = _safe(comp.get("description"))
        score    = comp.get("relevance_score", 0)
        metrics  = comp.get("metrics") or {}

        score_label = (
            "Direct Competitor" if score >= 0.9 else
            "Strong Competitor" if score >= 0.7 else
            "Adjacent Competitor" if score >= 0.5 else
            "Partial Overlap"
        )

        header_data = [[
            Paragraph(f"<b>{name}</b>", styles["body"]),
            Paragraph(score_label, styles["muted"]),
        ]]
        header_table = Table(header_data, colWidths=[4.5 * inch, 2.2 * inch])
        header_table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), BRAND_LIGHT),
            ("TOPPADDING", (0,0), (-1,-1), 6),
            ("BOTTOMPADDING", (0,0), (-1,-1), 6),
            ("LEFTPADDING", (0,0), (0,-1), 8),
            ("RIGHTPADDING", (-1,0), (-1,-1), 8),
            ("ALIGN", (1,0), (1,0), "RIGHT"),
        ]))

        block = [
            header_table,
            Paragraph(f'<font color="#64748b" size="8">{site.replace("https://","").replace("http://","")}</font>', styles["muted"]),
        ]
        if desc and desc != "—":
            block.append(Paragraph(desc, styles["body"]))

        # Show extracted data if available
        messaging = comp.get("messaging") or {}
        if messaging and isinstance(messaging, dict):
            headline = messaging.get("headline") or messaging.get("primary_message")
            if headline and "not available" not in str(headline).lower():
                block.append(Paragraph(f"<b>Messaging:</b> {headline}", styles["body"]))

        services = comp.get("services") or {}
        if services and isinstance(services, dict):
            service_list = services.get("primary_services") or services.get("offerings") or []
            if service_list and isinstance(service_list, list):
                block.append(Paragraph("<b>Key Services:</b>", styles["body"]))
                block.extend(_bullet_list(service_list[:4], styles))

        block.append(Spacer(1, 0.12 * inch))
        story.append(KeepTogether(block))

    story.append(PageBreak())

    # ── Strategic Insights ────────────────────────────────────────────────────
    if insights:
        story.extend(_section_header("Strategic Insights", styles))

        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
        sorted_insights = sorted(insights, key=lambda x: severity_order.get(x.get("severity", "info"), 4))

        current_category = None
        for insight in sorted_insights[:30]:
            category = _safe(insight.get("category", "General")).replace("_", " ").title()
            if category != current_category:
                story.append(Paragraph(category, styles["h2"]))
                current_category = category

            severity = _safe(insight.get("severity", "info")).upper()
            title    = _safe(insight.get("title"))
            summary  = _safe(insight.get("summary"))
            evidence = insight.get("evidence")

            sev_color = (
                "#dc2626" if severity in ("CRITICAL","HIGH") else
                "#d97706" if severity == "MEDIUM" else
                "#2563eb"
            )

            title_para = Paragraph(
                f'<font color="{sev_color}" size="8"><b>[{severity}]</b></font>  <b>{title}</b>',
                styles["body"],
            )
            block = [title_para, Paragraph(summary, styles["body"])]
            if evidence:
                if isinstance(evidence, list):
                    block.extend(_bullet_list(evidence[:3], styles))
                elif isinstance(evidence, str) and evidence != "—":
                    block.append(Paragraph(evidence, styles["muted"]))
            block.append(Spacer(1, 0.08 * inch))
            story.append(KeepTogether(block))

        story.append(PageBreak())

    # ── Strategic Recommendations ─────────────────────────────────────────────
    story.extend(_section_header("Strategic Recommendations", styles))

    recommendations = []
    if comprehensive:
        sc = comprehensive.get("structured_content") or {}
        roadmap = sc.get("roadmap") or []
        if roadmap:
            recommendations = roadmap
        if not recommendations:
            recommendations = sc.get("recommendations") or []

    if not recommendations:
        for r in reports:
            sc = r.get("structured_content") or {}
            recs = sc.get("recommendations") or []
            if recs:
                recommendations = recs
                break

    if recommendations:
        for i, rec in enumerate(recommendations[:12], 1):
            if isinstance(rec, dict):
                action    = _safe(rec.get("action") or rec.get("title") or rec.get("name"))
                rationale = rec.get("rationale") or rec.get("description") or rec.get("content")
                impact    = rec.get("estimated_impact") or rec.get("impact")
                effort    = rec.get("effort")
                timeframe = rec.get("timeframe")

                meta_parts = []
                if impact:   meta_parts.append(f"Impact: {impact}")
                if effort:   meta_parts.append(f"Effort: {effort}")
                if timeframe: meta_parts.append(f"Timeline: {timeframe}")
                meta = "  ·  ".join(meta_parts)

                block = [Paragraph(f"<b>{i}. {action}</b>", styles["h3"])]
                if rationale:
                    block.append(Paragraph(str(rationale), styles["body"]))
                if meta:
                    block.append(Paragraph(meta, styles["muted"]))
                block.append(Spacer(1, 0.08 * inch))
                story.append(KeepTogether(block))
            elif isinstance(rec, str) and rec.strip():
                story.append(Paragraph(f"• {rec}", styles["bullet"]))
    else:
        story.append(Paragraph("No structured recommendations available.", styles["muted"]))

    # ── Deep-dive report sections ─────────────────────────────────────────────
    deep_dive_types = [
        ("icp_report",               "ICP & Buyer Profile"),
        ("gtm_revenue_audit",        "GTM & Revenue Audit"),
        ("conversion_architecture",  "Conversion Architecture"),
        ("strategic_roadmap",        "Strategic Roadmap"),
        ("competitive_intelligence", "Competitive Intelligence"),
    ]

    for report_type, section_title in deep_dive_types:
        report = next((r for r in reports if r.get("report_type") == report_type), None)
        if not report:
            continue
        sc = report.get("structured_content") or {}
        if not sc:
            continue

        sections = sc.get("sections") or []
        if not sections and not sc.get("key_findings"):
            continue

        story.append(PageBreak())
        story.extend(_section_header(section_title, styles))

        exec_s = report.get("executive_summary")
        if exec_s:
            story.append(Paragraph(exec_s, styles["body"]))
            story.append(Spacer(1, 0.1 * inch))

        kf = sc.get("key_findings") or []
        if kf:
            story.append(Paragraph("Key Findings", styles["h2"]))
            story.extend(_bullet_list(kf[:6], styles))

        for section in sections[:6]:
            if not isinstance(section, dict):
                continue
            title   = _safe(section.get("title"))
            content = section.get("content")
            recs    = section.get("recommendations") or []

            story.append(Paragraph(title, styles["h2"]))
            if content:
                story.append(Paragraph(str(content), styles["body"]))
            if recs:
                story.extend(_bullet_list(recs[:5], styles))

    # ── Footer note ───────────────────────────────────────────────────────────
    story.append(Spacer(1, 0.3 * inch))
    story.append(_divider())
    story.append(Paragraph(
        f"Generated by Competitive Intelligence Platform · {generated_at} · Confidential",
        styles["muted"],
    ))

    doc.build(story)
    return buf.getvalue()
