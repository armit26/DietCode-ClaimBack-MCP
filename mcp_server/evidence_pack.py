from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import textwrap
from typing import Any

try:
    import pymupdf as fitz
except ImportError:
    import fitz

from mcp_server.bill_xray import format_rs_ascii


def _to_pdf_ascii(text: Any) -> str:
    """Convert Unicode punctuation/currency to clean ASCII for built-in PDF fonts."""
    s = str(text or "")
    replacements = {
        "₹": "Rs. ",
        "—": " - ",
        "–": "-",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
        "•": "-",
        "·": "|",
        "✓": "[OK]",
        "✗": "[X]",
        "\u00a0": " ",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    s = re.sub(r"Rs\.\s+", "Rs. ", s)
    return s.encode("ascii", errors="ignore").decode("ascii")


def _extract_dup_row(item: dict[str, Any]) -> tuple[str, float, str]:
    desc = (
        item.get("duplicate_item")
        or item.get("description")
        or item.get("item")
        or item.get("item_name")
        or item.get("name")
        or "Flagged line item"
    )
    if isinstance(desc, dict):
        desc = desc.get("description") or desc.get("item") or "Flagged line item"
    raw_amt = (
        item.get("overcharge_inr")
        or item.get("duplicate_amount_inr")
        or item.get("amount_inr")
        or item.get("amount")
        or 0
    )
    try:
        amt = float(str(raw_amt).replace(",", "").replace("₹", "").strip() or 0)
    except ValueError:
        amt = 0.0
    sim = item.get("similarity") or item.get("similarity_score") or item.get("score")
    sim_str = f"{int(round(float(sim)))}%" if sim is not None else "Flagged"
    return _to_pdf_ascii(desc), amt, sim_str


def build_evidence_pack_pdf(
    case_summary: dict[str, Any],
    breaches: list[dict[str, Any]],
    duplicate_charges: list[dict[str, Any]],
    total_duplicate_overcharge_inr: float,
    gro_draft_text: str,
    bill_pdf_path: Path | None = None,
    xray_pdf_bytes: bytes | None = None,
) -> dict[str, Any]:
    """
    Generate a multi-page Bima Bharosa / Insurance Ombudsman Evidence Pack PDF
    and merge the Red-Pen X-Ray annotated hospital bill as Exhibit A.
    """
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    bill_sha256 = "N/A (No PDF attached)"
    bill_filename = "sample_bill_bengaluru.pdf"
    if bill_pdf_path and Path(bill_pdf_path).exists():
        raw_bill = Path(bill_pdf_path).read_bytes()
        bill_sha256 = hashlib.sha256(raw_bill).hexdigest()
        bill_filename = Path(bill_pdf_path).name

    doc = fitz.open()
    page_w, page_h = 595.0, 842.0  # A4 portrait
    margin_x = 40.0
    content_w = page_w - 2 * margin_x
    bottom_limit = page_h - 46.0

    def new_page() -> tuple[Any, float]:
        pg = doc.new_page(width=page_w, height=page_h)
        # Subtle footer
        pg.draw_line(
            fitz.Point(margin_x, page_h - 32),
            fitz.Point(page_w - margin_x, page_h - 32),
            color=(0.82, 0.85, 0.90),
            width=0.6,
        )
        pg.insert_text(
            fitz.Point(margin_x, page_h - 20),
            "ClaimBack MCP | Deterministic IRDAI 2024 Evidence Dossier (0 LLM Calls)",
            fontsize=7.5,
            fontname="helv",
            color=(0.45, 0.48, 0.55),
        )
        pg.insert_text(
            fitz.Point(page_w - margin_x - 52, page_h - 20),
            f"Page {len(doc)}",
            fontsize=7.5,
            fontname="hebo",
            color=(0.35, 0.38, 0.45),
        )
        return pg, 44.0

    def ensure_space(pg: Any, y: float, needed: float) -> tuple[Any, float]:
        if y + needed > bottom_limit:
            return new_page()
        return pg, y

    def draw_section_header(pg: Any, y: float, title: str) -> tuple[Any, float]:
        pg, y = ensure_space(pg, y, 28.0)
        rect = fitz.Rect(margin_x, y, page_w - margin_x, y + 20.0)
        pg.draw_rect(rect, color=(0.10, 0.12, 0.40), fill=(0.94, 0.96, 1.0), width=0.6)
        pg.insert_text(
            fitz.Point(margin_x + 8, y + 13.5),
            _to_pdf_ascii(title),
            fontsize=9.5,
            fontname="hebo",
            color=(0.10, 0.12, 0.40),
        )
        return pg, y + 28.0

    # --- PAGE 1: HEADER BANNER ---
    page, y = new_page()
    banner = fitz.Rect(margin_x, 30.0, page_w - margin_x, 86.0)
    page.draw_rect(banner, color=(0.09, 0.11, 0.36), fill=(0.09, 0.11, 0.36))
    page.insert_text(
        fitz.Point(margin_x + 14, 52.0),
        "CLAIMBACK MCP - BIMA BHAROSA / OMBUDSMAN EVIDENCE PACK",
        fontsize=12.5,
        fontname="hebo",
        color=(1.0, 1.0, 1.0),
    )
    page.insert_text(
        fitz.Point(margin_x + 14, 68.0),
        f"Case ID: {_to_pdf_ascii(case_summary.get('case_id') or 'CB-204')}  |  Generated: {generated_utc}  |  Engine: Deterministic Python (0 LLM)",
        fontsize=8.2,
        fontname="helv",
        color=(0.82, 0.87, 0.98),
    )
    y = 98.0

    # --- SECTION 1: CASE & POLICY SUMMARY ---
    page, y = draw_section_header(page, y, "1. CASE, POLICY & TAMPER-PROOF INTEGRITY SUMMARY")

    summary_rows = [
        ("Policyholder", _to_pdf_ascii(case_summary.get("policyholder_name") or "Policyholder")),
        ("Policy Number", _to_pdf_ascii(case_summary.get("policy_number") or "N/A")),
        ("Insurer", _to_pdf_ascii(case_summary.get("insurer") or "Health Insurer")),
        ("Claimed Amount", format_rs_ascii(case_summary.get("claimed_amount_inr") or 0)),
        ("Continuous Coverage", f"{int(case_summary.get('continuous_coverage_months') or 0)} months"),
        ("Flagged Overcharge", format_rs_ascii(total_duplicate_overcharge_inr)),
        ("Source Hospital Bill", _to_pdf_ascii(bill_filename)),
        ("Bill SHA-256 Hash", bill_sha256),
    ]
    for label, val in summary_rows:
        page, y = ensure_space(page, y, 16.0)
        page.insert_text(fitz.Point(margin_x + 4, y + 10), f"{label}:", fontsize=8.5, fontname="hebo", color=(0.22, 0.25, 0.32))
        page.insert_text(fitz.Point(margin_x + 130, y + 10), val[:78], fontsize=8.5, fontname="helv", color=(0.10, 0.12, 0.16))
        y += 14.5
    y += 8.0

    # --- SECTION 2: VIOLATED IRDAI 2024 RULES ---
    page, y = draw_section_header(page, y, f"2. VIOLATED IRDAI 2024 MANDATES ({len(breaches)} FLAGGED)")
    if not breaches:
        page.insert_text(fitz.Point(margin_x + 4, y + 10), "No IRDAI 2024 rule violations flagged.", fontsize=8.8, fontname="helv", color=(0.08, 0.45, 0.22))
        y += 18.0
    else:
        for idx, b in enumerate(breaches, 1):
            b_title = _to_pdf_ascii(b.get("title") or b.get("rule_name") or b.get("rule_id") or f"Rule {idx}")
            b_cite = _to_pdf_ascii(b.get("citation") or b.get("circular") or "IRDAI Master Circular on Health Insurance (May / Sep 2024)")
            b_reason = _to_pdf_ascii(b.get("reason") or b.get("finding") or b.get("description") or "")
            wrapped_reason = textwrap.wrap(b_reason, width=92)[:3] if b_reason else []
            block_h = 28.0 + len(wrapped_reason) * 11.5
            page, y = ensure_space(page, y, block_h + 6.0)

            box = fitz.Rect(margin_x, y, page_w - margin_x, y + block_h)
            page.draw_rect(box, color=(0.85, 0.22, 0.22), fill=(1.0, 0.96, 0.96), width=0.6)
            page.insert_text(fitz.Point(margin_x + 8, y + 12), f"{idx}. {b_title}", fontsize=9.0, fontname="hebo", color=(0.70, 0.10, 0.10))
            page.insert_text(fitz.Point(margin_x + 8, y + 23), f"Citation: {b_cite[:92]}", fontsize=7.8, fontname="helv", color=(0.35, 0.38, 0.45))
            cy = y + 34
            for ln in wrapped_reason:
                page.insert_text(fitz.Point(margin_x + 8, cy), ln, fontsize=8.0, fontname="helv", color=(0.15, 0.18, 0.22))
                cy += 11.0
            y += block_h + 6.0
    y += 4.0

    # --- SECTION 3: RAPIDFUZZ DUPLICATE CHARGES TABLE ---
    page, y = draw_section_header(page, y, f"3. RAPIDFUZZ DUPLICATE HOSPITAL CHARGES ({len(duplicate_charges)} ITEMS | {format_rs_ascii(total_duplicate_overcharge_inr)})")
    if not duplicate_charges:
        page.insert_text(fitz.Point(margin_x + 4, y + 10), "0 duplicate charges detected in the itemized hospital bill.", fontsize=8.8, fontname="helv", color=(0.08, 0.45, 0.22))
        y += 18.0
    else:
        # Table header
        page, y = ensure_space(page, y, 20.0)
        hdr = fitz.Rect(margin_x, y, page_w - margin_x, y + 16.0)
        page.draw_rect(hdr, color=(0.78, 0.80, 0.85), fill=(0.95, 0.96, 0.98), width=0.5)
        page.insert_text(fitz.Point(margin_x + 6, y + 11.5), "#", fontsize=8.0, fontname="hebo")
        page.insert_text(fitz.Point(margin_x + 26, y + 11.5), "Flagged Duplicate Line Item", fontsize=8.0, fontname="hebo")
        page.insert_text(fitz.Point(page_w - margin_x - 140, y + 11.5), "Match", fontsize=8.0, fontname="hebo")
        page.insert_text(fitz.Point(page_w - margin_x - 85, y + 11.5), "Overcharge", fontsize=8.0, fontname="hebo")
        y += 18.0

        for idx, item in enumerate(duplicate_charges, 1):
            desc, amt, sim_str = _extract_dup_row(item if isinstance(item, dict) else {"description": str(item)})
            page, y = ensure_space(page, y, 16.0)
            page.insert_text(fitz.Point(margin_x + 6, y + 10), str(idx), fontsize=8.2, fontname="helv")
            page.insert_text(fitz.Point(margin_x + 26, y + 10), desc[:58], fontsize=8.2, fontname="helv")
            page.insert_text(fitz.Point(page_w - margin_x - 140, y + 10), sim_str, fontsize=8.2, fontname="helv", color=(0.35, 0.38, 0.45))
            page.insert_text(fitz.Point(page_w - margin_x - 85, y + 10), format_rs_ascii(amt), fontsize=8.2, fontname="hebo", color=(0.72, 0.10, 0.10))
            page.draw_line(fitz.Point(margin_x, y + 14), fitz.Point(page_w - margin_x, y + 14), color=(0.90, 0.91, 0.94), width=0.4)
            y += 16.0
    y += 8.0

    # --- SECTION 4: GRO APPEAL LETTER ---
    page, y = draw_section_header(page, y, "4. GRIEVANCE REDRESSAL OFFICER (GRO) APPEAL DRAFT")
    clean_draft = _to_pdf_ascii(gro_draft_text or "GRO appeal letter not generated yet.")
    for para in clean_draft.splitlines():
        if not para.strip():
            y += 6.0
            continue
        for line in textwrap.wrap(para, width=96):
            page, y = ensure_space(page, y, 13.0)
            page.insert_text(fitz.Point(margin_x + 4, y + 9.5), line, fontsize=8.4, fontname="helv", color=(0.12, 0.14, 0.18))
            y += 11.8

    # --- EXHIBIT A: MERGE RED-PEN X-RAY ANNOTATED HOSPITAL BILL ---
    exhibit_pages = 0
    if xray_pdf_bytes:
        try:
            xray_doc = fitz.open(stream=xray_pdf_bytes, filetype="pdf")
            exhibit_pages = len(xray_doc)
            if exhibit_pages > 0:
                doc.insert_pdf(xray_doc)
            xray_doc.close()
        except Exception:
            exhibit_pages = 0

    pdf_bytes = doc.tobytes(garbage=3, deflate=True)
    total_pages = len(doc)
    doc.close()

    return {
        "pdf_bytes": pdf_bytes,
        "total_pages": total_pages,
        "exhibit_pages": exhibit_pages,
        "bill_sha256": bill_sha256,
    }
