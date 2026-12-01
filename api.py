import hashlib
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from google_tools import (
    create_claim_sla_event,
    create_gmail_draft,
    find_and_read_drive_file,
)
from mcp_server.auditor import (
    AuditReport,
    RuleBreach,
    build_gro_draft,
    build_sla_reminders,
    detect_duplicate_bill_items,
    load_case,
    load_rules,
    mask_pii,
)
from mcp_server.pdf_parser import PDFParseError, extract_bill_items
from mcp_server.server import mcp

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
UPLOADS_DIR = BASE_DIR / "uploads"
VOICE_DIR = BASE_DIR / "voice_clips"
VAULT_DB = UPLOADS_DIR / "claimback_vault.db"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
VOICE_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="ClaimBack MCP API", version="2.0.0")

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
app.mount("/voice_clips", StaticFiles(directory=str(VOICE_DIR)), name="voice_clips")


# ---------------------------------------------------------------------------
# Local DPDP Audit Vault (SQLite + gitignored uploads/ directory)
# ---------------------------------------------------------------------------
def _get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(VAULT_DB))
    conn.row_factory = sqlite3.Row
    return conn


def init_vault_db() -> None:
    with _get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_vault (
                record_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                case_id TEXT NOT NULL,
                bill_filename TEXT NOT NULL,
                policy_filename TEXT,
                sha256 TEXT NOT NULL,
                bill_path TEXT NOT NULL,
                policy_path TEXT,
                items_extracted INTEGER NOT NULL,
                duplicate_total_inr INTEGER NOT NULL,
                breach_count INTEGER NOT NULL
            )
            """
        )


init_vault_db()


def save_vault_record(
    record_id: str,
    case_id: str,
    bill_filename: str,
    policy_filename: Optional[str],
    sha256: str,
    bill_path: Path,
    policy_path: Optional[Path],
    items_extracted: int,
    duplicate_total_inr: int,
    breach_count: int,
) -> dict:
    created_at = datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")
    with _get_db() as conn:
        conn.execute(
            """
            INSERT INTO audit_vault (
                record_id, created_at, case_id, bill_filename, policy_filename,
                sha256, bill_path, policy_path, items_extracted,
                duplicate_total_inr, breach_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                created_at,
                case_id,
                bill_filename,
                policy_filename,
                sha256,
                str(bill_path),
                str(policy_path) if policy_path else None,
                items_extracted,
                duplicate_total_inr,
                breach_count,
            ),
        )
    return {
        "record_id": record_id,
        "created_at": created_at,
        "case_id": case_id,
        "bill_filename": bill_filename,
        "policy_filename": policy_filename,
        "sha256": sha256[:16],
        "items_extracted": items_extracted,
        "duplicate_total_inr": duplicate_total_inr,
        "breach_count": breach_count,
        "storage_backend": "Local SQLite + Ephemeral Vault (DPDP 1-Click Purge Ready)",
    }


class AuditRequest(BaseModel):
    case_id: str = "CB-204"
    coverage_months: Optional[int] = None
    cashless_hours: Optional[float] = None
    discharge_hours: Optional[float] = None
    reimbursement_days: Optional[int] = None
    pmc_or_crc_attached: Optional[bool] = None
    clauses_cited: Optional[bool] = None
    extra_bill_desc: Optional[str] = None
    extra_bill_amount: Optional[int] = None


class ApprovalRequest(AuditRequest):
    user_approved: bool = False
    to_email: str = "test.dietcode@gmail.com"


def evaluate_audit(
    req: AuditRequest,
    override_bill_items: Optional[List[dict]] = None,
    bill_source: str = "Sample Case JSON (CB-204)",
) -> dict:
    rules_data = load_rules()
    rules_by_id = {r["rule_id"]: r for r in rules_data["rules"]}
    case = load_case(req.case_id)

    history = case["drive_policy_history"]
    renewals = history["continuous_renewals"]
    active_years = sum(1 for r in renewals if r.get("status") == "Active")
    default_months = (active_years * 12) + history.get("ported_or_migrated_months", 0)

    coverage_months = req.coverage_months if req.coverage_months is not None else default_months
    original_si = history.get("initial_sum_insured_inr", 0)
    claim = case["rejection_email"]

    cashless_hrs = (
        req.cashless_hours
        if req.cashless_hours is not None
        else claim.get("cashless_request_hours_taken", 0)
    )
    discharge_hrs = (
        req.discharge_hours
        if req.discharge_hours is not None
        else claim.get("discharge_approval_hours_taken", 0)
    )
    reimb_days = (
        req.reimbursement_days
        if req.reimbursement_days is not None
        else claim.get("reimbursement_days_since_submission", 0)
    )
    pmc_attached = (
        req.pmc_or_crc_attached
        if req.pmc_or_crc_attached is not None
        else claim.get("pmc_or_crc_approval_attached", True)
    )
    clauses_cited = (
        req.clauses_cited
        if req.clauses_cited is not None
        else claim.get("specific_policy_clauses_cited", True)
    )

    all_rules_eval = []
    breaches = []

    # 1. Cashless 1-Hr
    r1 = rules_by_id["IRDAI_CASHLESS_1HR"]
    if cashless_hrs > 1:
        b = RuleBreach(
            rule_id=r1["rule_id"],
            rule_name=r1["name"],
            status="VIOLATED",
            citation=r1["citation"],
            finding=f"Initial cashless decision took {cashless_hrs} hrs (IRDAI limit: 1 hr).",
        )
        breaches.append(b)
        all_rules_eval.append(b.model_dump())
    else:
        all_rules_eval.append(
            {
                "rule_id": r1["rule_id"],
                "rule_name": r1["name"],
                "status": "COMPLIANT",
                "citation": r1["citation"],
                "finding": f"Initial cashless decision completed in {cashless_hrs} hr(s) — within 1-hr IRDAI mandate.",
            }
        )

    # 2. Discharge 3-Hr
    r2 = rules_by_id["IRDAI_DISCHARGE_3HR"]
    if discharge_hrs > 3:
        b = RuleBreach(
            rule_id=r2["rule_id"],
            rule_name=r2["name"],
            status="VIOLATED",
            citation=r2["citation"],
            finding=(
                f"Final discharge authorization took {discharge_hrs} hrs (IRDAI limit: 3 hrs). "
                "Extra hospital charges caused by delay must be borne by the insurer from shareholders' funds."
            ),
        )
        breaches.append(b)
        all_rules_eval.append(b.model_dump())
    else:
        all_rules_eval.append(
            {
                "rule_id": r2["rule_id"],
                "rule_name": r2["name"],
                "status": "COMPLIANT",
                "citation": r2["citation"],
                "finding": f"Final discharge authorization completed in {discharge_hrs} hr(s) — within 3-hr IRDAI mandate.",
            }
        )

    # 3. Reimbursement 15-Day
    r3 = rules_by_id["IRDAI_REIMBURSEMENT_15D"]
    if reimb_days > 15:
        b = RuleBreach(
            rule_id=r3["rule_id"],
            rule_name=r3["name"],
            status="VIOLATED",
            citation=r3["citation"],
            finding=(
                f"Non-cashless claim pending {reimb_days} days from submission (IRDAI limit: 15 days). "
                "Insurer must pay bank rate + 2% interest suo motu from claim intimation."
            ),
        )
        breaches.append(b)
        all_rules_eval.append(b.model_dump())
    else:
        all_rules_eval.append(
            {
                "rule_id": r3["rule_id"],
                "rule_name": r3["name"],
                "status": "COMPLIANT",
                "citation": r3["citation"],
                "finding": f"Claim timeline ({reimb_days} days) is within the 15-day non-cashless settlement window.",
            }
        )

    # 4. Moratorium 60-Month
    r4 = rules_by_id["IRDAI_MORATORIUM_60M"]
    denial_text = claim.get("denial_reason", "").lower()
    is_non_disclosure = any(
        kw in denial_text
        for kw in ["pre-existing", "undisclosed", "non-disclosure", "misrepresentation", "ped"]
    )
    within_original_si = claim["claimed_amount_inr"] <= original_si if original_si else True

    if (
        coverage_months >= 60
        and is_non_disclosure
        and within_original_si
        and not claim.get("fraud_proven", False)
        and not claim.get("is_permanent_exclusion", False)
    ):
        b = RuleBreach(
            rule_id=r4["rule_id"],
            rule_name=r4["name"],
            status="VIOLATED",
            citation=r4["citation"],
            finding=(
                f"{coverage_months} continuous months verified via Drive MCP within the original ₹{original_si:,} sum insured. "
                "Non-disclosure/misrepresentation contestability is barred after 60 months except for established fraud."
            ),
        )
        breaches.append(b)
        all_rules_eval.append(b.model_dump())
    else:
        all_rules_eval.append(
            {
                "rule_id": r4["rule_id"],
                "rule_name": r4["name"],
                "status": "COMPLIANT" if coverage_months < 60 else "NOT_TRIGGERED",
                "citation": r4["citation"],
                "finding": (
                    f"Coverage duration is {coverage_months} months (below 60-month moratorium threshold; "
                    "non-disclosure clause review still applies)."
                    if coverage_months < 60
                    else "Moratorium rule satisfied."
                ),
            }
        )

    # 5. PMC / CRC & Clause Citation
    r5 = rules_by_id["IRDAI_PMC_CRC_REPUDIATION"]
    claim_action = claim.get("claim_action", "").lower()
    missing_pmc = claim_action == "repudiated" and not pmc_attached
    missing_clauses = (
        claim_action in {"repudiated", "rejected", "partially_disallowed"} and not clauses_cited
    )

    if missing_pmc or missing_clauses:
        details = []
        if missing_pmc:
            details.append(
                "Repudiation lacks mandatory approval from the PMC or its three-member CRC sub-group"
            )
        if missing_clauses:
            details.append("Written communication fails to cite specific policy terms and conditions")
        b = RuleBreach(
            rule_id=r5["rule_id"],
            rule_name=r5["name"],
            status="VIOLATED",
            citation=r5["citation"],
            finding="; ".join(details) + ".",
        )
        breaches.append(b)
        all_rules_eval.append(b.model_dump())
    else:
        all_rules_eval.append(
            {
                "rule_id": r5["rule_id"],
                "rule_name": r5["name"],
                "status": "COMPLIANT",
                "citation": r5["citation"],
                "finding": "PMC/CRC repudiation sign-off and specific policy term citations are present.",
            }
        )

    if override_bill_items is not None:
        bill_items = list(override_bill_items)
        claimed_amount = sum(int(i.get("amount_inr", 0)) for i in bill_items) or claim["claimed_amount_inr"]
    else:
        bill_items = list(case.get("hospital_bill_items", []))
        claimed_amount = claim["claimed_amount_inr"]

    if req.extra_bill_desc and req.extra_bill_amount and bill_items:
        bill_items.append(
            {
                "id": len(bill_items) + 1,
                "date": bill_items[0]["date"],
                "description": req.extra_bill_desc.strip(),
                "amount_inr": req.extra_bill_amount,
            }
        )

    duplicates = detect_duplicate_bill_items(bill_items)
    total_dupe_inr = sum(d.amount_inr for d in duplicates)
    amount_lakhs = claimed_amount / 100000
    bill_line_count = len(bill_items)
    bill_total_inr = sum(int(item.get("amount_inr", 0)) for item in bill_items)
    duplicate_count = len(duplicates)

    voice_briefs = {
        "EN": (
            f"Stay calm. We verified {coverage_months} continuous months of coverage in your Drive history for your "
            f"₹{amount_lakhs:.2f} Lakh claim. Your hospital bill has {bill_line_count} line items totaling "
            f"₹{bill_total_inr:,}. We found {len(breaches)} IRDAI 2024 violations and {duplicate_count} possible "
            f"duplicate charges worth ₹{total_dupe_inr:,}. Nothing has been sent yet. Review the draft and tap Approve."
        ),
        "HI": (
            f"घबराएं नहीं। हमने आपकी Google Drive से {coverage_months} महीनों की लगातार पॉलिसी हिस्ट्री जांची है। "
            f"₹{amount_lakhs:.2f} लाख के क्लेम के अस्पताल बिल में {bill_line_count} मदें हैं, कुल ₹{bill_total_inr:,}। "
            f"{len(breaches)} IRDAI 2024 नियमों का उल्लंघन और ₹{total_dupe_inr:,} के {duplicate_count} संभावित डुप्लीकेट "
            f"चार्ज मिले हैं। आपकी अनुमति के बिना कुछ भी नहीं भेजा जाएगा।"
        ),
        "KN": (
            f"ಗಾಬರಿಯಾಗಬೇಡಿ. ನಿಮ್ಮ Google Drive ನಿಂದ {coverage_months} ತಿಂಗಳ ನಿರಂತರ ಪಾಲಿಸಿ ದಾಖಲೆಗಳನ್ನು ಪರಿಶೀಲಿಸಲಾಗಿದೆ. "
            f"₹{amount_lakhs:.2f} ಲಕ್ಷದ ಕ್ಲೈಮ್‌ನ ಆಸ್ಪತ್ರೆ ಬಿಲ್‌ನಲ್ಲಿ {bill_line_count} ಸಾಲುಗಳಿದ್ದು, ಒಟ್ಟು ₹{bill_total_inr:,} ಆಗಿದೆ. "
            f"{len(breaches)} IRDAI 2024 ನಿಯಮ ಉಲ್ಲಂಘನೆಗಳು ಮತ್ತು ₹{total_dupe_inr:,} ಮೌಲ್ಯದ {duplicate_count} ಸಂಭಾವ್ಯ "
            f"ನಕಲಿ ಶುಲ್ಕಗಳು ಕಂಡುಬಂದಿವೆ. ನಿಮ್ಮ ಅನುಮೋದನೆ ಇಲ್ಲದೆ ಏನನ್ನೂ ಕಳುಹಿಸಲಾಗುವುದಿಲ್ಲ."
        ),
    }

    bill_summaries = {
        "EN": f"Bill summary: {bill_line_count} line items totaling ₹{bill_total_inr:,}; {duplicate_count} possible duplicates worth ₹{total_dupe_inr:,}.",
        "HI": f"बिल सारांश: {bill_line_count} मदें, कुल ₹{bill_total_inr:,}; ₹{total_dupe_inr:,} के {duplicate_count} संभावित डुप्लीकेट चार्ज।",
        "KN": f"ಬಿಲ್ ಸಾರಾಂಶ: {bill_line_count} ಸಾಲುಗಳು, ಒಟ್ಟು ₹{bill_total_inr:,}; ₹{total_dupe_inr:,} ಮೌಲ್ಯದ {duplicate_count} ಸಂಭಾವ್ಯ ನಕಲಿ ಶುಲ್ಕಗಳು.",
    }

    report = AuditReport(
        case_id=case["case_id"],
        policyholder_name=case["policyholder"]["name"],
        claimed_amount_inr=claimed_amount,
        continuous_coverage_months=coverage_months,
        breaches=breaches,
        duplicate_charges=duplicates,
        total_duplicate_overcharge_inr=total_dupe_inr,
        hitl_gate_status="LOCKED — Awaiting Explicit 1-Click Human Approval",
        voice_briefs=voice_briefs,
    )

    return {
        "report": report.model_dump(),
        "all_rules": all_rules_eval,
        "bill_items": bill_items,
        "bill_summaries": bill_summaries,
        "bill_source": bill_source,
        "inputs_used": {
            "coverage_months": coverage_months,
            "cashless_hours": cashless_hrs,
            "discharge_hours": discharge_hrs,
            "reimbursement_days": reimb_days,
            "pmc_or_crc_attached": pmc_attached,
            "clauses_cited": clauses_cited,
        },
    }


@app.get("/")
def serve_home():
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="frontend/index.html not found")
    return FileResponse(str(index_path))


@app.get("/api/case/{case_id}")
def get_case_context(case_id: str = "CB-204"):
    case = load_case(case_id)
    ph = case["policyholder"]
    raw_snippet = (
        f"Patient: {ph['name']} | Policy: {ph['policy_number']} | "
        f"Insurer: {ph['insurer']} | Denial Reason: {case['rejection_email'].get('denial_reason', '')}"
    )
    masked_snippet = mask_pii(raw_snippet, ph["name"], ph["policy_number"])

    tools = [
        {
            "name": "drive_policy_fetcher",
            "scope": "drive.readonly",
            "desc": "Fetches policy PDF & multi-year renewal history via live Google Drive OAuth",
        },
        {
            "name": "irdai_rule_auditor",
            "scope": "local.deterministic",
            "desc": "Parses PDF bills (PyMuPDF) & audits IRDAI 2024 rules + RapidFuzz duplicates",
        },
        {
            "name": "gmail_draft_escalator",
            "scope": "gmail.compose (Draft-Only)",
            "desc": "Creates live editable GRO appeal draft in Gmail — zero auto-send",
        },
        {
            "name": "calendar_sla_tracker",
            "scope": "calendar.events",
            "desc": "Schedules live 14-day GRO & statutory SLA reminders on Google Calendar",
        },
    ]

    available_clips = {
        lang: f"/voice_clips/claim_brief_{lang.lower()}.mp3"
        for lang in ("EN", "HI", "KN")
        if (VOICE_DIR / f"claim_brief_{lang.lower()}.mp3").exists()
    }

    return {
        "case": case,
        "pii_preview": {"raw": raw_snippet, "masked": masked_snippet},
        "mcp_server_name": mcp.name,
        "mcp_tools": tools,
        "voice_clips": available_clips,
    }


@app.post("/api/audit")
def run_audit_endpoint(req: AuditRequest):
    return evaluate_audit(req)


@app.post("/api/audit-upload")
async def run_audit_upload_endpoint(
    claim_pdf: UploadFile = File(...),
    policy_pdf: Optional[UploadFile] = File(None),
    case_id: str = Form("CB-204"),
    coverage_months: Optional[int] = Form(None),
    cashless_hours: Optional[float] = Form(None),
    discharge_hours: Optional[float] = Form(None),
    reimbursement_days: Optional[int] = Form(None),
    pmc_or_crc_attached: Optional[bool] = Form(None),
    clauses_cited: Optional[bool] = Form(None),
):
    bill_bytes = await claim_pdf.read()
    if not bill_bytes:
        raise HTTPException(status_code=400, detail="Uploaded claim PDF is empty.")

    try:
        extracted_items = extract_bill_items(bill_bytes)
    except PDFParseError as exc:
        raise HTTPException(status_code=400, detail=f"PDF parse failed: {exc}") from exc

    record_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
    sha256 = hashlib.sha256(bill_bytes).hexdigest()
    bill_path = UPLOADS_DIR / f"{record_id}_bill.pdf"
    bill_path.write_bytes(bill_bytes)

    policy_path: Optional[Path] = None
    policy_filename: Optional[str] = None
    if policy_pdf is not None and policy_pdf.filename:
        policy_bytes = await policy_pdf.read()
        if policy_bytes:
            policy_filename = policy_pdf.filename
            policy_path = UPLOADS_DIR / f"{record_id}_policy.pdf"
            policy_path.write_bytes(policy_bytes)

    req = AuditRequest(
        case_id=case_id,
        coverage_months=coverage_months,
        cashless_hours=cashless_hours,
        discharge_hours=discharge_hours,
        reimbursement_days=reimbursement_days,
        pmc_or_crc_attached=pmc_or_crc_attached,
        clauses_cited=clauses_cited,
    )
    result = evaluate_audit(
        req,
        override_bill_items=extracted_items,
        bill_source=f"Uploaded PDF: {claim_pdf.filename}",
    )

    vault_record = save_vault_record(
        record_id=record_id,
        case_id=case_id,
        bill_filename=claim_pdf.filename or "uploaded_bill.pdf",
        policy_filename=policy_filename,
        sha256=sha256,
        bill_path=bill_path,
        policy_path=policy_path,
        items_extracted=len(extracted_items),
        duplicate_total_inr=result["report"]["total_duplicate_overcharge_inr"],
        breach_count=len(result["report"]["breaches"]),
    )
    result["vault_record"] = vault_record
    return result


@app.get("/api/vault")
def list_vault_records():
    with _get_db() as conn:
        rows = conn.execute(
            """
            SELECT record_id, created_at, case_id, bill_filename, policy_filename,
                   substr(sha256, 1, 16) AS sha256, items_extracted,
                   duplicate_total_inr, breach_count
            FROM audit_vault
            ORDER BY created_at DESC
            LIMIT 20
            """
        ).fetchall()
    return {
        "storage_backend": "Local SQLite + Ephemeral Vault (DPDP 1-Click Purge Ready)",
        "records": [dict(row) for row in rows],
    }


@app.delete("/api/vault/{record_id}")
def dpdp_delete_vault_record(record_id: str):
    with _get_db() as conn:
        row = conn.execute(
            "SELECT bill_path, policy_path FROM audit_vault WHERE record_id = ?",
            (record_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Vault record {record_id} not found.")

        purged_files = []
        for path_str in (row["bill_path"], row["policy_path"]):
            if path_str:
                p = Path(path_str)
                if p.exists():
                    p.unlink()
                    purged_files.append(p.name)

        conn.execute("DELETE FROM audit_vault WHERE record_id = ?", (record_id,))

    return {
        "deleted": True,
        "record_id": record_id,
        "purged_files": purged_files,
        "message": "PDF file(s) wiped from disk and metadata purged from SQLite vault (DPDP compliant).",
    }


@app.get("/api/mcp/drive-sync")
def live_drive_sync(query: str = "Policy"):
    try:
        drive_file = find_and_read_drive_file(query)
        return {
            "status": "LIVE_GOOGLE_DRIVE_SYNCED",
            "tool": "drive_policy_fetcher",
            "scope": "drive.readonly",
            "drive_file": drive_file,
        }
    except Exception as exc:
        return {
            "status": "OFFLINE_FALLBACK",
            "tool": "drive_policy_fetcher",
            "scope": "drive.readonly",
            "error": str(exc),
        }


@app.post("/api/approve")
def approve_hitl_endpoint(req: ApprovalRequest):
    if not req.user_approved:
        return build_gro_draft(req.case_id, user_approved=False)

    is_default = all(
        getattr(req, field) is None
        for field in [
            "coverage_months",
            "cashless_hours",
            "discharge_hours",
            "reimbursement_days",
            "pmc_or_crc_attached",
            "clauses_cited",
            "extra_bill_desc",
            "extra_bill_amount",
        ]
    )
    if is_default:
        draft = build_gro_draft(req.case_id, user_approved=True)
    else:
        eval_data = evaluate_audit(req)
        rep = eval_data["report"]
        case = load_case(req.case_id)
        ph = case["policyholder"]
        breach_lines = "\n".join(
            f"- {b['rule_name']} ({b['citation']}): {b['finding']}" for b in rep["breaches"]
        ) or "- No statutory IRDAI timeline/moratorium breach triggered under current simulation parameters."
        dupe_lines = "\n".join(
            f"- {d['item_1']} / {d['item_2']} on {d['date']}: ₹{d['amount_inr']:,} (match {d['similarity_score']}%)"
            for d in rep["duplicate_charges"]
        ) or "- No duplicate hospital line items flagged."
        body = (
            f"To: Grievance Redressal Officer ({ph['insurer']})\n"
            f"Subject: Grievance Appeal — Policy {ph['policy_number']} | Case #{rep['case_id']}\n\n"
            f"Dear Grievance Redressal Officer,\n\n"
            f"I formally contest the decision on my health insurance claim of ₹{rep['claimed_amount_inr']:,} "
            f"under Policy No. {ph['policy_number']} ({rep['continuous_coverage_months']} months continuous coverage):\n\n"
            f"{breach_lines}\n\n"
            f"Flagged Duplicate Hospital Bill Charges (₹{rep['total_duplicate_overcharge_inr']:,} total):\n"
            f"{dupe_lines}\n\n"
            f"Please provide a reasoned written resolution referencing specific policy terms within 14 days.\n\n"
            f"Regards,\n{ph['name']}\n[Prepared via ClaimBack MCP — Draft Only, Approved by Policyholder]"
        )
        draft = {
            "status": "GMAIL_DRAFT_SAVED",
            "scope": "gmail.compose (Draft-Only — Zero Auto-Send)",
            "to": ph["gro_email"],
            "subject": f"Grievance Appeal — Policy {ph['policy_number']} | Case #{rep['case_id']}",
            "draft_body": body,
        }

    # Live Gmail Draft creation via OAuth (strictly gated behind user_approved=True)
    try:
        draft["live_gmail_draft"] = create_gmail_draft(
            to_email=req.to_email,
            subject=draft["subject"],
            body_text=draft["draft_body"],
        )
    except Exception as exc:
        draft["live_gmail_draft"] = {"mode": "offline_fallback", "error": str(exc)}

    slas = build_sla_reminders(req.case_id)

    # Live Google Calendar 14-day SLA event creation
    ist = timezone(timedelta(hours=5, minutes=30))
    sla_start = (datetime.now(ist) + timedelta(days=14)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )
    sla_end = sla_start + timedelta(minutes=30)
    try:
        slas["live_calendar_event"] = create_claim_sla_event(
            title=f"ClaimBack 14-Day IRDAI Grievance SLA ({req.case_id})",
            description=f"Follow up on GRO grievance appeal for Case {req.case_id} before 30-day Ombudsman eligibility.",
            start_iso=sla_start.isoformat(),
            end_iso=sla_end.isoformat(),
        )
    except Exception as exc:
        slas["live_calendar_event"] = {"mode": "offline_fallback", "error": str(exc)}

    return {"draft": draft, "slas": slas}