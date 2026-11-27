"""Generate a clean 1-page PDF of docs/opportunity-map.pdf using fpdf2."""

from pathlib import Path
from fpdf import FPDF


OUT_PATH = Path(__file__).resolve().parent.parent / "docs" / "opportunity-map.pdf"


def build_pdf() -> None:
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    # Header
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 9, "Samako AI Automation Opportunity Map [A]", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(80, 80, 80)
    pdf.multi_cell(
        0,
        5,
        "Assumptions Note: Scores and operational hypotheses [A] are inferred from the public job description and synthetic analysis. "
        "Designed to be corrected with Samako's team in week 1. Scoring (1-5): Impact (5=highest), Effort (5=easiest), Risk (5=lowest risk).",
    )
    pdf.ln(3)

    # Table header
    col_widths = [8, 72, 22, 16, 16, 16, 16, 111]
    headers = ["#", "Candidate Automation", "Dept", "Imp", "Eff", "Risk", "Total", "Decision & Rationale"]
    pdf.set_fill_color(15, 23, 42)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9)
    for w, h in zip(col_widths, headers):
        pdf.cell(w, 8, h, border=1, fill=True, align="C" if w <= 22 else "L")
    pdf.ln()

    rows = [
        ("1", "Multilingual Support Triage & Grounded Drafting (NL/DE/EN)", "Support", "5", "4", "5", "14",
         "BUILT IN THIS POC. High repetitive volume [A]; human approval keeps risk low while proving LLMs + RAG + safety gates."),
        ("2", "Bol.com, Amazon & Shopify Review Mining -> Listing Fixes", "Product", "4", "4", "5", "13",
         "Next (Phase 2). Clusters recurring complaints (leakage, unclear instructions) into actionable product & listing updates."),
        ("3", "Internal SOP & Onboarding Q&A over ClickUp / Docs", "Ops", "4", "4", "5", "13",
         "Next (Phase 2). Speeds up onboarding new hires without interrupting operators; needs real internal SOP exports."),
        ("4", "Localized Ad & Listing Copy Variants (Brand-Voice Checked)", "Marketing", "3", "4", "4", "11",
         "Later (Phase 3). Easy to build, but lower ROI without Samako's real brand-voice guide and conversion baseline."),
        ("5", "Supplier, Freight & 3PL Invoice Extraction + PO Matching", "Finance", "4", "3", "3", "10",
         "Later (Phase 3). Strong time saver once real invoice PDFs and accounting tolerance rules are available."),
        ("6", "PO & Multi-Channel Stock Exception Digest", "Ops", "4", "2", "3", "9",
         "Do NOT build solo. Supply chain already has active ownership; co-design with whoever owns supply chain using real 3PL/lead-time data."),
    ]

    pdf.set_font("Helvetica", "", 8.5)
    for idx, row in enumerate(rows):
        is_selected = idx == 0
        pdf.set_fill_color(224, 242, 254) if is_selected else pdf.set_fill_color(248, 250, 252)
        pdf.set_text_color(15, 23, 42)
        row_height = 14
        x_start = pdf.get_x()
        y_start = pdf.get_y()
        for c_idx, (w, val) in enumerate(zip(col_widths, row)):
            pdf.set_xy(x_start + sum(col_widths[:c_idx]), y_start)
            if c_idx in (1, 7):
                pdf.multi_cell(w, 4.6, val, border=0, fill=False)
                pdf.set_xy(x_start + sum(col_widths[:c_idx]), y_start)
                pdf.rect(x_start + sum(col_widths[:c_idx]), y_start, w, row_height)
            else:
                pdf.cell(w, row_height, val, border=1, fill=is_selected, align="C")
        pdf.set_xy(x_start, y_start + row_height)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "First-Week Discovery Questions", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    for q in [
        "1. Which helpdesk holds support tickets today (Gorgias, Zendesk, Freshdesk, Gmail)?",
        "2. What is the real weekly ticket split across NL, DE, and EN, and across Shopify vs Bol.com vs Amazon?",
        "3. What EUR refund/compensation threshold should always require a human lead?",
        "4. Which internal SOPs or existing operational planners should we integrate with rather than replace?",
    ]:
        pdf.cell(0, 5, q, new_x="LMARGIN", new_y="NEXT")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(OUT_PATH))
    print(f"Generated {OUT_PATH}")


if __name__ == "__main__":
    build_pdf()
