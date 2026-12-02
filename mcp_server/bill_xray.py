from __future__ import annotations

import base64
import re
import time
from pathlib import Path
from typing import Any

try:
    import pymupdf as fitz
except ImportError:
    import fitz


def format_rs_ascii(amount: float | int | None) -> str:
    """Format INR with Indian comma grouping using ASCII 'Rs.' for built-in PDF fonts."""
    n = int(round(float(amount or 0)))
    s = str(abs(n))
    if len(s) <= 3:
        grouped = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        parts: list[str] = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        grouped = ",".join(reversed(parts)) + "," + last3
    return f"-Rs. {grouped}" if n < 0 else f"Rs. {grouped}"


def _extract_dup_fields(item: dict[str, Any]) -> tuple[str, float, str]:
    """Defensively extract (description, amount_inr, reason) from any auditor duplicate shape."""
    desc = ""
    for key in (
        "duplicate_item",
        "duplicate_description",
        "flagged_item",
        "matched_item",
        "item_b",
        "second_item",
        "line_item",
        "item_description",
        "description",
        "charge_name",
        "item",
        "item_name",
        "name",
        "original_item",
        "item_a",
    ):
        val = item.get(key)
        if val:
            desc = val
            break
    if not desc:
        str_candidates = [
            v.strip()
            for k, v in item.items()
            if isinstance(v, str)
            and len(v.strip()) >= 4
            and any(ch.isalpha() for ch in v)
            and k.lower() not in {"date", "status", "reason", "category", "rule_id"}
        ]
        if str_candidates:
            desc = max(str_candidates, key=len)
    if isinstance(desc, dict):
        desc = desc.get("description") or desc.get("item") or desc.get("name") or ""
    desc = str(desc).strip()

    raw_amt = (
        item.get("overcharge_inr")
        or item.get("duplicate_amount_inr")
        or item.get("amount_inr")
        or item.get("amount")
        or item.get("price")
        or 0
    )
    try:
        amount = float(str(raw_amt).replace(",", "").replace("₹", "").strip() or 0)
    except ValueError:
        amount = 0.0

    score = item.get("similarity") or item.get("similarity_score") or item.get("score")
    reason = f"{int(round(float(score)))}% match" if score is not None else "Duplicate"
    return desc, amount, reason


def _candidate_search_terms(description: str) -> list[str]:
    """Generate progressively shorter search strings so wrapped PDF rows still match."""
    clean = re.sub(r"\s+", " ", description).strip()
    if "|" in clean:
        clean = max((part.strip() for part in clean.split("|")), key=len, default=clean)
    if not clean:
        return []
    terms: list[str] = [clean]

    # Strip parenthetical notes like "(Repeat)" or "(Day 2)" if full string doesn't match
    no_parens = re.sub(r"\([^)]*\)", "", clean).strip()
    if no_parens and no_parens not in terms:
        terms.append(no_parens)

    words = [w for w in re.split(r"[\s/\-,]+", no_parens or clean) if len(w) >= 3]
    if len(words) >= 3:
        terms.append(" ".join(words[:3]))
    if len(words) >= 2:
        terms.append(" ".join(words[:2]))
    if words:
        longest = max(words, key=len)
        if len(longest) >= 5 and longest not in terms:
            terms.append(longest)
    return terms


def annotate_bill_pdf(
    pdf_source: bytes | str | Path,
    duplicate_items: list[dict[str, Any]],
    total_overcharge_inr: float | None = None,
    dpi: int = 145,
) -> dict[str, Any]:
    """
    Deterministically red-line duplicate charges directly onto a hospital bill PDF.
    Returns annotated PDF bytes, base64 PNG previews per page, and highlight metadata.
    """
    t0 = time.perf_counter()

    if isinstance(pdf_source, (str, Path)):
        doc = fitz.open(str(pdf_source))
    else:
        doc = fitz.open(stream=pdf_source, filetype="pdf")

    try:
        normalized_dupes: list[tuple[str, float, str]] = []
        for raw in duplicate_items or []:
            if isinstance(raw, dict):
                desc, amt, reason = _extract_dup_fields(raw)
                if desc:
                    normalized_dupes.append((desc, amt, reason))
            elif isinstance(raw, str) and raw.strip():
                normalized_dupes.append((raw.strip(), 0.0, "Duplicate"))

        computed_overcharge = (
            float(total_overcharge_inr)
            if total_overcharge_inr is not None
            else sum(amt for _, amt, _ in normalized_dupes)
        )

        # Track y-bands already highlighted per page so two items never stamp on top of each other
        used_bands: dict[int, list[float]] = {}
        matches: list[dict[str, Any]] = []

        for desc, amount, reason in normalized_dupes:
            terms = _candidate_search_terms(desc)
            found_hit = None

            # Collect all occurrences across pages for the best matching search term
            for term in terms:
                occurrences: list[tuple[int, Any]] = []
                for page_idx in range(len(doc)):
                    page = doc[page_idx]
                    rects = page.search_for(term)
                    for r in rects:
                        occurrences.append((page_idx, r))
                if occurrences:
                    # Prefer the LAST unused occurrence (typically the repeated duplicate row)
                    for page_idx, rect in reversed(occurrences):
                        bands = used_bands.setdefault(page_idx, [])
                        if not any(abs(rect.y0 - y) < 8.0 for y in bands):
                            found_hit = (page_idx, rect, term)
                            bands.append(rect.y0)
                            break
                    if found_hit:
                        break

            if not found_hit:
                continue

            page_idx, rect, matched_term = found_hit
            page = doc[page_idx]
            pw = page.rect.width

            # Highlight full line-item row cleanly across the bill table
            row_left = max(24.0, min(rect.x0 - 6.0, 42.0))
            row_right = pw - 24.0
            row_rect = fitz.Rect(row_left, rect.y0 - 2.5, row_right, rect.y1 + 2.5)

            page.draw_rect(
                row_rect,
                color=(0.82, 0.12, 0.12),
                fill=(0.95, 0.24, 0.24),
                fill_opacity=0.16,
                width=1.1,
                overlay=True,
            )

            # Solid red stamp pill on the right edge of the flagged row
            tag_text = f"DUPLICATE -{format_rs_ascii(amount)}" if amount > 0 else "DUPLICATE CHARGE"
            tag_w = max(96.0, len(tag_text) * 4.5 + 14.0)
            tag_h = max(13.0, row_rect.height)
            tag_rect = fitz.Rect(row_right - tag_w, row_rect.y0, row_right, row_rect.y0 + tag_h)

            page.draw_rect(
                tag_rect,
                color=(0.72, 0.09, 0.09),
                fill=(0.82, 0.12, 0.12),
                fill_opacity=0.92,
                width=0.5,
                overlay=True,
            )
            page.insert_text(
                fitz.Point(tag_rect.x0 + 5.0, tag_rect.y1 - 3.2),
                tag_text,
                fontsize=7.2,
                fontname="hebo",
                color=(1.0, 1.0, 1.0),
                overlay=True,
            )

            matches.append(
                {
                    "page": page_idx + 1,
                    "description": desc,
                    "matched_term": matched_term,
                    "amount_inr": amount,
                    "reason": reason,
                }
            )

        # Stamp a clean audit header ribbon at the top of Page 1
        if len(doc) > 0:
            p0 = doc[0]
            pw = p0.rect.width
            ribbon = fitz.Rect(18.0, 10.0, pw - 18.0, 30.0)
            has_dupes = len(matches) > 0
            bg = (0.78, 0.11, 0.11) if has_dupes else (0.08, 0.50, 0.24)
            p0.draw_rect(ribbon, color=bg, fill=bg, fill_opacity=0.94, width=0.5, overlay=True)
            banner_txt = (
                f"CLAIMBACK MCP RED-PEN X-RAY  |  {len(matches)} DUPLICATE(S) FLAGGED  |  "
                f"OVERCHARGE: {format_rs_ascii(computed_overcharge)}  |  DETERMINISTIC (0 LLM)"
                if has_dupes
                else "CLAIMBACK MCP RED-PEN X-RAY  |  0 DUPLICATE CHARGES FLAGGED  |  DETERMINISTIC (0 LLM)"
            )
            p0.insert_text(
                fitz.Point(ribbon.x0 + 8.0, ribbon.y1 - 6.2),
                banner_txt,
                fontsize=7.8,
                fontname="hebo",
                color=(1.0, 1.0, 1.0),
                overlay=True,
            )

        annotated_bytes = doc.tobytes(garbage=3, deflate=True)
        page_images_b64: list[str] = []
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            page_images_b64.append(base64.b64encode(pix.tobytes("png")).decode("ascii"))

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "pdf_bytes": annotated_bytes,
            "page_images_base64": page_images_b64,
            "pages_count": len(doc),
            "highlighted_count": len(matches),
            "total_overcharge_inr": computed_overcharge,
            "matches": matches,
            "latency_ms": latency_ms,
        }
    finally:
        doc.close()
