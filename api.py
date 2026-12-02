import hashlib
import os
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
from mcp_server.policy_parser import PolicyParseError, extract_policy_metadata
from privacy_mask import safe_mask_text
from mcp_server.server import mcp

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
IS_VERCEL = os.getenv("VERCEL") == "1"
UPLOADS_DIR = (
    Path("/tmp/claimback/uploads") if IS_VERCEL else BASE_DIR / "uploads"
)
VOICE_DIR = BASE_DIR / "voice_clips"
VAULT_DB = UPLOADS_DIR / "claimback_vault.db"
VAULT_STORAGE_BACKEND = (
    "Temporary per-instance SQLite on Vercel (not durable)"
    if IS_VERCEL
    else "Local SQLite + Ephemeral Vault (DPDP 1-Click Purge Ready)"
)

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
DRIVE_SYNC_CACHE: dict = {}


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
        "storage_backend": VAULT_STORAGE_BACKEND,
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
    use_drive_sync: bool = False


class ApprovalRequest(AuditRequest):
    user_approved: bool = False
    to_email: str = "test.dietcode@gmail.com"
    bill_items: Optional[List[dict]] = None
    policy_metadata: Optional[dict] = None
    bill_source: Optional[str] = None


def evaluate_audit(
    req: AuditRequest,
    override_bill_items: Optional[List[dict]] = None,
    bill_source: str = "Sample Case JSON (CB-204)",
    policy_metadata: Optional[dict] = None,
) -> dict:
    rules_data = load_rules()
    rules_by_id = {r["rule_id"]: r for r in rules_data["rules"]}
    case = load_case(req.case_id)

    history = case["drive_policy_history"]
    renewals = history["continuous_renewals"]
    active_years = sum(1 for r in renewals if r.get("status") == "Active")
    default_months = (active_years * 12) + history.get("ported_or_migrated_months", 0)

    coverage_months = req.coverage_months if req.coverage_months is not None else default_months
    original_si = (
        policy_metadata.get("sum_insured_inr")
        if policy_metadata and policy_metadata.get("sum_insured_inr")
        else history.get("initial_sum_insured_inr", 0)
    )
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

    voice_briefs = {
        "EN": (
            f"Stay calm. We verified {coverage_months} continuous months of coverage in your Drive history for your "
            f"₹{amount_lakhs:.2f} Lakh claim. We found {len(breaches)} IRDAI 2024 violations and ₹{total_dupe_inr:,} "
            f"in duplicate hospital bill charges. Nothing has been sent yet. Review the draft and tap Approve."
        ),
        "HI": (
            f"घबराएं नहीं। हमने आपकी Google Drive से {coverage_months} महीनों की लगातार पॉलिसी हिस्ट्री जांची है। "
            f"₹{amount_lakhs:.2f} लाख के क्लेम में {len(breaches)} IRDAI 2024 नियमों का उल्लंघन तथा ₹{total_dupe_inr:,} "
            f"के डुप्लीकेट बिल चार्ज मिले हैं। आपकी अनुमति के बिना कोई ईमेल नहीं भेजा जाएगा।"
        ),
        "KN": (
            f"ಗಾಬರಿಯಾಗಬೇಡಿ. ನಿಮ್ಮ Google Drive ನಿಂದ {coverage_months} ತಿಂಗಳ ನಿರಂತರ ಪಾಲಿಸಿ ದಾಖಲೆಗಳನ್ನು ಪರಿಶೀಲಿಸಲಾಗಿದೆ. "
            f"₹{amount_lakhs:.2f} ಲಕ್ಷದ ಕ್ಲೈಮ್‌ನಲ್ಲಿ {len(breaches)} IRDAI 2024 ನಿಯಮ ಉಲ್ಲಂಘನೆಗಳು ಹಾಗೂ ₹{total_dupe_inr:,} "
            f"ನಕಲಿ ಆಸ್ಪತ್ರೆ ಬಿಲ್ ಶುಲ್ಕಗಳು ಪತ್ತೆಯಾಗಿವೆ. ನಿಮ್ಮ ಅನುಮೋದನೆ ಇಲ್ಲದೆ ಯಾವುದೇ ಇಮೇಲ್ ಕಳುಹಿಸಲಾಗುವುದಿಲ್ಲ."
        ),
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
        "bill_source": bill_source,
        "policy_metadata": policy_metadata,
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
    try:
        masked_snippet = safe_mask_text(raw_snippet, ph["name"], ph["policy_number"])
    except Exception:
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
    if req.use_drive_sync and DRIVE_SYNC_CACHE.get("bill_items"):
        result = evaluate_audit(
            req,
            override_bill_items=DRIVE_SYNC_CACHE["bill_items"],
            bill_source=f"Google Drive MCP: {DRIVE_SYNC_CACHE['bill_filename']}",
            policy_metadata=DRIVE_SYNC_CACHE.get("policy_metadata"),
        )
        result["policy_parse_warning"] = DRIVE_SYNC_CACHE.get("policy_parse_warning")
        return result
    if req.use_drive_sync and DRIVE_SYNC_CACHE.get("policy_metadata"):
        result = evaluate_audit(
            req,
            policy_metadata=DRIVE_SYNC_CACHE.get("policy_metadata"),
        )
        result["policy_parse_warning"] = DRIVE_SYNC_CACHE.get("policy_parse_warning")
        return result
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
    policy_metadata: Optional[dict] = None
    policy_parse_warning: Optional[str] = None
    if policy_pdf is not None and policy_pdf.filename:
        policy_bytes = await policy_pdf.read()
        if policy_bytes:
            policy_filename = policy_pdf.filename
            policy_path = UPLOADS_DIR / f"{record_id}_policy.pdf"
            policy_path.write_bytes(policy_bytes)
            try:
                policy_metadata = extract_policy_metadata(policy_bytes)
            except PolicyParseError as exc:
                policy_parse_warning = str(exc)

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
        policy_metadata=policy_metadata,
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
    result["policy_metadata"] = policy_metadata
    result["policy_parse_warning"] = policy_parse_warning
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
        "storage_backend": VAULT_STORAGE_BACKEND,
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
        "message": (
            "Record removed from this function instance's temporary storage; "
            "Vercel may route future requests elsewhere or clear this data."
            if IS_VERCEL
            else "PDF file(s) wiped from disk and metadata purged from SQLite vault (DPDP compliant)."
        ),
    }


def _download_drive_file_bytes(service, file_id: str) -> bytes:
    import io
    from googleapiclient.http import MediaIoBaseDownload

    buf = io.BytesIO()
    request = service.files().get_media(fileId=file_id)
    downloader = MediaIoBaseDownload(buf, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return buf.getvalue()


def _sync_latest_drive_pdfs() -> dict:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    token_path = BASE_DIR / "token.json"
    if not token_path.exists():
        raise FileNotFoundError("token.json not found for Google Drive OAuth.")

    creds = Credentials.from_authorized_user_file(str(token_path))
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    service = build("drive", "v3", credentials=creds)
    resp = (
        service.files()
        .list(
            q="mimeType='application/pdf' and trashed=false",
            orderBy="modifiedTime desc",
            pageSize=20,
            fields="files(id, name, modifiedTime)",
        )
        .execute()
    )
    files = resp.get("files", [])

    bill_file = next(
        (f for f in files if any(k in f["name"].lower() for k in ("bill", "invoice", "hospital", "claim"))),
        None,
    )
    policy_file = next(
        (
            f
            for f in files
            if (not bill_file or f["id"] != bill_file["id"])
            and any(k in f["name"].lower() for k in ("policy", "schedule", "insurance"))
        ),
        None,
    )
    if not bill_file:
        bill_file = next((f for f in files if not policy_file or f["id"] != policy_file["id"]), None)

    DRIVE_SYNC_CACHE.clear()
    bill_summary = None
    policy_summary = None

    if bill_file:
        bill_bytes = _download_drive_file_bytes(service, bill_file["id"])
        bill_items = extract_bill_items(bill_bytes)
        DRIVE_SYNC_CACHE["bill_filename"] = bill_file["name"]
        DRIVE_SYNC_CACHE["bill_file_id"] = bill_file["id"]
        DRIVE_SYNC_CACHE["bill_items"] = bill_items
        bill_summary = {
            "found": True,
            "name": bill_file["name"],
            "file_id": bill_file["id"],
            "items_extracted": len(bill_items),
            "bytes": len(bill_bytes),
        }

    if policy_file:
        policy_bytes = _download_drive_file_bytes(service, policy_file["id"])
        DRIVE_SYNC_CACHE["policy_filename"] = policy_file["name"]
        DRIVE_SYNC_CACHE["policy_file_id"] = policy_file["id"]
        try:
            meta = extract_policy_metadata(policy_bytes)
            DRIVE_SYNC_CACHE["policy_metadata"] = meta
            DRIVE_SYNC_CACHE["policy_parse_warning"] = None
        except PolicyParseError as exc:
            meta = None
            DRIVE_SYNC_CACHE["policy_metadata"] = None
            DRIVE_SYNC_CACHE["policy_parse_warning"] = str(exc)
        policy_summary = {
            "found": True,
            "name": policy_file["name"],
            "file_id": policy_file["id"],
            "parsed": meta is not None,
            "bytes": len(policy_bytes),
        }

    primary = policy_summary or bill_summary
    if not primary:
        return {"found": False, "bill_file": None, "policy_file": None}

    parts = []
    if bill_summary:
        parts.append(f"Bill: {bill_summary['name']} ({bill_summary['items_extracted']} items)")
    if policy_summary:
        parts.append(f"Policy: {policy_summary['name']}")

    return {
        "found": True,
        "name": " + ".join(parts),
        "file_id": primary["file_id"],
        "preview": "Synced live from Google Drive · click Run Audit",
        "bill_file": bill_summary,
        "policy_file": policy_summary,
    }


@app.get("/api/mcp/drive-sync")
def live_drive_sync(query: str = "Policy"):
    try:
        synced = _sync_latest_drive_pdfs()
        if not synced.get("found"):
            synced = find_and_read_drive_file(query)
        return {
            "status": "LIVE_GOOGLE_DRIVE_SYNCED",
            "tool": "drive_policy_fetcher",
            "scope": "drive.readonly",
            "drive_file": synced,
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
            "bill_items",
            "policy_metadata",
        ]
    )
    if is_default:
        draft = build_gro_draft(req.case_id, user_approved=True)
    else:
        eval_data = evaluate_audit(
            req,
            override_bill_items=req.bill_items,
            bill_source=req.bill_source or "Sample Case JSON (CB-204)",
            policy_metadata=req.policy_metadata,
        )
        rep = eval_data["report"]
        case = load_case(req.case_id)
        ph = case["policyholder"]
        policy_no = (req.policy_metadata or {}).get("policy_number") or ph["policy_number"]
        breach_lines = "\n".join(
            f"- {b['rule_name']} ({b['citation']}): {b['finding']}" for b in rep["breaches"]
        ) or "- No statutory IRDAI timeline/moratorium breach triggered under current simulation parameters."
        dupe_lines = "\n".join(
            f"- {d['item_1']} / {d['item_2']} on {d['date']}: ₹{d['amount_inr']:,} (match {d['similarity_score']}%)"
            for d in rep["duplicate_charges"]
        ) or "- No duplicate hospital line items flagged."
        body = (
            f"To: Grievance Redressal Officer ({ph['insurer']})\n"
            f"Subject: Grievance Appeal — Policy {policy_no} | Case #{rep['case_id']}\n\n"
            f"Dear Grievance Redressal Officer,\n\n"
            f"I formally contest the decision on my health insurance claim of ₹{rep['claimed_amount_inr']:,} "
            f"under Policy No. {policy_no} ({rep['continuous_coverage_months']} months continuous coverage):\n\n"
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
            "subject": f"Grievance Appeal — Policy {policy_no} | Case #{rep['case_id']}",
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


# --- Feature: Visual Hospital Bill "Red-Pen X-Ray" (PyMuPDF Auto-Highlighter) ---
import re as _xray_re
from fastapi.responses import Response as _XrayResponse
from pydantic import Field as _XrayField
from mcp_server.bill_xray import annotate_bill_pdf as _annotate_bill_pdf


class BillXRayRequest(BaseModel):
    record_id: Optional[str] = None
    duplicate_charges: list = _XrayField(default_factory=list)
    total_duplicate_overcharge_inr: Optional[float] = None


def _resolve_bill_pdf_path(record_id: Optional[str] = None) -> tuple[Path, str]:
    """Resolve either the uploaded vault PDF for record_id or the Bengaluru sample bill."""
    if record_id:
        safe_id = _xray_re.sub(r"[^A-Za-z0-9_-]", "", str(record_id))
        if safe_id:
            uploaded = UPLOADS_DIR / f"{safe_id}_bill.pdf"
            if uploaded.exists():
                return uploaded, safe_id

    sample_pdf = BASE_DIR / "sample_data" / "sample_bill_bengaluru.pdf"
    if sample_pdf.exists():
        return sample_pdf, "CB-204"

    raise HTTPException(status_code=404, detail="Hospital bill PDF not found for Red-Pen X-Ray.")


def _serialize_dup_item(d) -> dict:
    if isinstance(d, dict):
        return d
    if hasattr(d, "model_dump"):
        return d.model_dump()
    if hasattr(d, "dict"):
        return d.dict()
    return {
        "description": getattr(d, "description", None) or getattr(d, "item", "") or "",
        "amount_inr": getattr(d, "amount_inr", 0) or 0,
        "similarity": getattr(d, "similarity", None) or getattr(d, "similarity_score", None),
    }


def _extract_dupes_from_pdf(pdf_path: Path) -> list[dict]:
    """Call extract_bill_items whether it accepts raw PDF bytes or a file path."""
    raw_bytes = pdf_path.read_bytes()
    parsed = None
    for arg in (raw_bytes, str(pdf_path), pdf_path):
        try:
            parsed = extract_bill_items(arg)
            if parsed:
                break
        except Exception:
            continue
    if parsed is None:
        return []
    if isinstance(parsed, tuple):
        items = parsed[0]
    elif isinstance(parsed, dict):
        items = parsed.get("items") or parsed.get("line_items") or parsed.get("bill_items") or []
    else:
        items = parsed
    detected = detect_duplicate_bill_items(items)
    return [_serialize_dup_item(d) for d in (detected or [])]


def _run_bill_xray(
    record_id: Optional[str] = None,
    duplicate_charges: Optional[list] = None,
    total_overcharge_inr: Optional[float] = None,
    dpi: int = 145,
) -> tuple[dict, Path, str]:
    pdf_path, label = _resolve_bill_pdf_path(record_id)
    dupes = [_serialize_dup_item(d) for d in (duplicate_charges or [])]

    if not dupes:
        dupes = _extract_dupes_from_pdf(pdf_path)
        if total_overcharge_inr is None and dupes:
            total_overcharge_inr = sum(float(d.get("amount_inr") or 0) for d in dupes)

    result = _annotate_bill_pdf_with_fallback(pdf_path, dupes, total_overcharge_inr, dpi)
    return result, pdf_path, label


def _annotate_bill_pdf_with_fallback(
    pdf_path: Path,
    dupes: list[dict],
    total_overcharge_inr: Optional[float],
    dpi: int,
) -> dict:
    result = _annotate_bill_pdf(
        pdf_path,
        dupes,
        total_overcharge_inr=total_overcharge_inr,
        dpi=dpi,
    )
    if dupes and result["highlighted_count"] == 0:
        pdf_dupes = _extract_dupes_from_pdf(pdf_path)
        if pdf_dupes:
            pdf_total = sum(float(d.get("amount_inr") or 0) for d in pdf_dupes)
            result = _annotate_bill_pdf(
                pdf_path,
                pdf_dupes,
                total_overcharge_inr=pdf_total,
                dpi=dpi,
            )
    return result


@app.post("/api/bill-xray/preview")
def bill_xray_preview_endpoint(req: BillXRayRequest):
    result, pdf_path, label = _run_bill_xray(
        record_id=req.record_id,
        duplicate_charges=req.duplicate_charges,
        total_overcharge_inr=req.total_duplicate_overcharge_inr,
        dpi=145,
    )
    qs = f"?record_id={label}" if req.record_id and label != "CB-204" else ""
    return {
        "source_pdf": pdf_path.name,
        "label": label,
        "pages_count": result["pages_count"],
        "highlighted_count": result["highlighted_count"],
        "total_overcharge_inr": result["total_overcharge_inr"],
        "latency_ms": result["latency_ms"],
        "matches": result["matches"],
        "page_images_base64": result["page_images_base64"],
        "download_url": f"/api/bill-xray/download{qs}",
    }


@app.get("/api/bill-xray/download")
def bill_xray_download_endpoint(record_id: Optional[str] = None):
    result, _, label = _run_bill_xray(record_id=record_id, dpi=72)
    filename = f"ClaimBack_RedPen_XRay_{label}.pdf"
    return _XrayResponse(
        content=result["pdf_bytes"],
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --- Brownie Challenge 3: Live Application Observability Middleware & Dashboard ---
import time as _obs_time
import uuid as _obs_uuid
from fastapi import Request as _ObsRequest
from mcp_server.observability import (
    make_fallback_device_id as _obs_fallback_device_id,
    observability_store as _obs_store,
)


@app.middleware("http")
async def observability_telemetry_middleware(request: _ObsRequest, call_next):
    path = request.url.path
    if not _obs_store.should_track(path):
        return await call_next(request)

    t0 = _obs_time.perf_counter()
    ua = request.headers.get("user-agent", "")
    client_ip = request.client.host if request.client else "local"
    existing_cookie = request.cookies.get("cb_device_id")
    set_cookie_id = None

    if existing_cookie:
        device_id = existing_cookie
    elif path == "/":
        device_id = _obs_uuid.uuid4().hex[:10]
        set_cookie_id = device_id
    else:
        device_id = _obs_fallback_device_id(client_ip, ua)

    try:
        response = await call_next(request)
    except Exception:
        latency_ms = (_obs_time.perf_counter() - t0) * 1000.0
        _obs_store.record(
            method=request.method,
            path=path,
            status_code=500,
            latency_ms=latency_ms,
            device_id=device_id,
            user_agent=ua,
        )
        raise

    latency_ms = (_obs_time.perf_counter() - t0) * 1000.0
    _obs_store.record(
        method=request.method,
        path=path,
        status_code=response.status_code,
        latency_ms=latency_ms,
        device_id=device_id,
        user_agent=ua,
    )
    if set_cookie_id:
        response.set_cookie(
            key="cb_device_id",
            value=set_cookie_id,
            max_age=86400,
            samesite="lax",
            httponly=True,
        )
    return response


@app.get("/api/metrics/live")
def get_live_observability_metrics():
    return _obs_store.snapshot()


@app.post("/api/metrics/reset")
def reset_observability_metrics():
    return _obs_store.reset()


@app.get("/observability")
def serve_observability_dashboard():
    obs_path = FRONTEND_DIR / "observability.html"
    if not obs_path.exists():
        raise HTTPException(status_code=404, detail="Observability dashboard not found.")
    return FileResponse(str(obs_path))

# --- Feature: 1-Click Legal-Grade Bima Bharosa Evidence Pack PDF (with Exhibit A X-Ray) ---
from fastapi.responses import Response as _EvResponse
from pydantic import Field as _EvField
from mcp_server.evidence_pack import build_evidence_pack_pdf as _build_evidence_pack_pdf


class EvidencePackRequest(BaseModel):
    record_id: Optional[str] = None
    case_id: str = "CB-204"
    policyholder_name: Optional[str] = None
    policy_number: Optional[str] = None
    insurer: Optional[str] = None
    claimed_amount_inr: Optional[float] = None
    continuous_coverage_months: Optional[int] = None
    breaches: list = _EvField(default_factory=list)
    duplicate_charges: list = _EvField(default_factory=list)
    total_duplicate_overcharge_inr: Optional[float] = None
    gro_draft_text: Optional[str] = None


@app.post("/api/evidence-pack/download")
def download_evidence_pack_endpoint(req: EvidencePackRequest):
    case_data = load_case(req.case_id or "CB-204")
    ph = case_data.get("policyholder") or {}

    breaches = req.breaches
    dupes = req.duplicate_charges
    total_dupe = req.total_duplicate_overcharge_inr
    gro_text = req.gro_draft_text

    if not breaches and not dupes:
        eval_res = evaluate_audit(AuditRequest())
        rep = eval_res.get("report") or {}
        breaches = rep.get("breaches") or []
        dupes = rep.get("duplicate_charges") or []
        if total_dupe is None:
            total_dupe = rep.get("total_duplicate_overcharge_inr") or 0

    if total_dupe is None:
        total_dupe = sum(float((d or {}).get("amount_inr") or 0) for d in dupes if isinstance(d, dict))

    if not gro_text:
        try:
            draft_obj = build_gro_draft(case_data, breaches, dupes)
            gro_text = draft_obj.get("draft_body") if isinstance(draft_obj, dict) else str(draft_obj)
        except Exception:
            nl = chr(10)
            gro_text = (
                f"Dear Grievance Redressal Officer,{nl}{nl}"
                f"Please review claim {req.case_id or 'CB-204'} under IRDAI 2024 Master Circular mandates "
                f"and remove flagged duplicate hospital charges totaling Rs. {int(round(float(total_dupe or 0))):,}.{nl}{nl}"
                f"Regards,{nl}{req.policyholder_name or ph.get('name') or 'Policyholder'}"
            )

    xray_res, bill_path, label = _run_bill_xray(
        record_id=req.record_id,
        duplicate_charges=dupes,
        total_overcharge_inr=total_dupe,
        dpi=72,
    )

    summary = {
        "case_id": req.case_id or label or "CB-204",
        "policyholder_name": req.policyholder_name or ph.get("name") or "Policyholder",
        "policy_number": req.policy_number or ph.get("policy_number") or "SH-IND-2020-88412",
        "insurer": req.insurer or ph.get("insurer") or "Sample Health Insurance Co.",
        "claimed_amount_inr": req.claimed_amount_inr or ph.get("claim_amount_inr") or 173140,
        "continuous_coverage_months": req.continuous_coverage_months or ph.get("continuous_coverage_months") or 72,
    }

    pack = _build_evidence_pack_pdf(
        case_summary=summary,
        breaches=breaches,
        duplicate_charges=dupes,
        total_duplicate_overcharge_inr=float(total_dupe or 0),
        gro_draft_text=gro_text,
        bill_pdf_path=bill_path,
        xray_pdf_bytes=xray_res.get("pdf_bytes"),
    )

    filename = f"ClaimBack_Evidence_Pack_{summary['case_id']}.pdf"
    return _EvResponse(
        content=pack["pdf_bytes"],
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-ClaimBack-Bill-SHA256": pack["bill_sha256"],
            "X-ClaimBack-Total-Pages": str(pack["total_pages"]),
        },
    )


# ---------------------------------------------------------------------------
# Insurer Rejection Decoder & Auto-Rebuttal (deterministic, no LLM calls)
# ---------------------------------------------------------------------------
from pydantic import Field as _RDField

from mcp_server.rejection_decoder import (
    MAX_LETTER_CHARS as _RD_MAX_CHARS,
    PRESETS as _RD_PRESETS,
    decode_rejection as _rd_decode,
)


class RejectionDecoderRequest(BaseModel):
    rejection_text: str = _RDField(..., min_length=1, max_length=_RD_MAX_CHARS)
    continuous_coverage_months: Optional[int] = _RDField(default=None, ge=0, le=1200)
    duplicate_overcharge_inr: Optional[float] = _RDField(default=None, ge=0)


@app.post("/api/rejection-decoder")
def rejection_decoder_endpoint(req: RejectionDecoderRequest):
    try:
        return _rd_decode(
            req.rejection_text,
            continuous_coverage_months=req.continuous_coverage_months,
            duplicate_overcharge_inr=req.duplicate_overcharge_inr,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/rejection-decoder/presets")
def rejection_decoder_presets_endpoint():
    return {"presets": _RD_PRESETS}
