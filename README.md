<!-- WHACKIEST-README:START -->
# DietCode-ClaimBack-MCP

> **Detected Project Profile:** **Fintech / InsurTech** | **AI / NLP** | **Developer Tool / MCP Server** | **Web Application**

## What This Project Does

Indian health insurance policyholders routinely face unfair claim rejections, duplicate charges on itemized hospital bills, opaque policy exclusions, and missed IRDAI statutory deadlines. Generic LLMs hallucinate financial/regulatory calculations and expose sensitive patient PII.

ClaimBack MCP solves this with a privacy-first, deterministic Model Context Protocol (MCP) assistant (0 LLM calls in the audit engine) that parses digital hospital bills and policy schedules via `PyMuPDF`, verifies continuous coverage via read-only Google Drive OAuth, audits claims against IRDAI 2024 rules, highlights duplicate hospital charges directly on the PDF via Red-Pen X-Ray, decodes insurer rejection letters into clause-cited rebuttals, exports 1-click Bima Bharosa Evidence Pack PDFs (with Exhibit A merged), redacts PII locally before multilingual audio briefs (English, Hindi, Kannada), stores audit records locally with 1-click DPDP erasure, tracks live server telemetry at `/observability`, and gates Gmail grievance drafts and Calendar SLA reminders behind strict Human-in-the-Loop (HITL) approval.

## Verified Technology Stack

`fastapi` · `fastmcp` · `google-api-python-client` · `google-auth-httplib2` · `google-auth-oauthlib` · `presidio-analyzer` · `presidio-anonymizer` · `pydantic` · `pymupdf` · `python-dotenv` · `python-multipart` · `rapidfuzz` · `reportlab` · `spacy`

## Financial & Regulatory Workflow
- **Deterministic Auditing:** Executes verifiable IRDAI 2024 rule checks, RapidFuzz duplicate detection, and rejection-letter decoding in pure Python rather than relying on LLM arithmetic.
- **Court- & Portal-Ready Evidence:** Stamps duplicate line items directly onto hospital bill PDFs (Red-Pen X-Ray) and compiles SHA-256 verified Bima Bharosa Evidence Packs with Exhibit A attached.
- **Compliance & Data Protection:** Separates sensitive medical/financial records from external calls, applies local PII redaction, and enforces explicit Human-in-the-Loop (HITL) approval before any outbound escalation.
- **Auditability & Observability:** Maintains traceable SQLite audit records with instant DPDP deletion and real-time FastAPI observability (RPM, error rate, avg + P95 latency, active clients).

## AI, NLP & Privacy Pipeline
- **Detected Intelligence & Matching Libraries:** `presidio-analyzer`, `presidio-anonymizer`, `rapidfuzz`, `spacy`
- **Privacy Boundary:** Personal identifiers are scrubbed locally prior to external voice API invocations.
- **Validation Strategy:** Combines deterministic rule verification with 72 automated unit and API tests (`tests/`).

## MCP Tools & Developer Integrations
Exposed tool endpoints discovered directly from source code:
- `calendar_sla_tracker()`
- `drive_policy_fetcher()`
- `gmail_draft_escalator()`
- `irdai_rule_auditor()`

### Git Commit Classification Hook
```bash
python3 whackiest_tools/install_hooks.py
```

## Web Application & API Usage
```bash
pip install -r requirements.txt
uvicorn api:app --reload
```
Open `http://127.0.0.1:8000` (Main App) and `http://127.0.0.1:8000/observability` (Live Telemetry Dashboard).

### Discovered API Endpoints
- `GET /` · `GET /observability`
- `GET /api/case/{case_id}` · `GET /api/mcp/drive-sync`
- `POST /api/audit` · `POST /api/approve`
- `POST /api/bill-xray/preview` · `GET /api/bill-xray/download`
- `POST /api/evidence-pack/download`
- `GET /api/rejection-decoder/presets` · `POST /api/rejection-decoder`
- `GET /api/metrics/live` · `POST /api/metrics/reset`
- `GET /api/vault` · `DELETE /api/vault/{record_id}`

## Repository Modules
- `.github/workflows/personalized-readme.yml`
- `api.py`
- `demo_run.py`
- `frontend/index.html`
- `frontend/observability.html`
- `google_tools.py`
- `mcp_server/__init__.py`
- `mcp_server/auditor.py`
- `mcp_server/bill_xray.py`
- `mcp_server/evidence_pack.py`
- `mcp_server/observability.py`
- `mcp_server/pdf_parser.py`
- `mcp_server/policy_parser.py`
- `mcp_server/rejection_decoder.py`
- `mcp_server/server.py`
<!-- WHACKIEST-README:END -->

---

## Preserved Project Notes

# ClaimBack MCP

An MCP-powered, deterministic health insurance claims auditor, rejection decoder, and human-approved appeal assistant for Indian families.

[![Track](https://img.shields.io/badge/Track%201-Make%20MCP%20Matter-1A1E66?style=flat-square)](https://github.com/armit26/DietCode-ClaimBack-MCP)
[![Finale](https://img.shields.io/badge/wHACKiest%202026-Top%2068%20Finalist%20(S11)-15803D?style=flat-square)](https://whackiest-2026.vercel.app/Offline-Finale-shortlisted)
[![Stack](https://img.shields.io/badge/Stack-FastMCP%20%7C%20FastAPI%20%7C%20PyMuPDF%20%7C%20RapidFuzz%20%7C%20ElevenLabs-374151?style=flat-square)](https://github.com/armit26/DietCode-ClaimBack-MCP)
[![Tests](https://img.shields.io/badge/Tests-72%20Passed-15803D?style=flat-square)](https://github.com/armit26/DietCode-ClaimBack-MCP)

**Team Diet Code** · Built for **wHACKiest 2026** (Track 1: *Make MCP Matter — Less Magic, More Utility*)

---

## wHACKiest 2026 Offline Finale

**Selected as 1 of the 68 teams** (out of 4,139 participants / ~1,200 teams, and 1 of 25 teams in *Make MCP Matter*) to compete in the 24-hour Offline Finale at **wHACKiest 2026**, Ramaiah Institute of Technology, Bengaluru (Dec 1–2, 2026).

- **Shortlist Slot:** `S11` — Team Diet Code
- **Official Shortlist:** [whackiest-2026.vercel.app/Offline-Finale-shortlisted](https://whackiest-2026.vercel.app/Offline-Finale-shortlisted)

<p align="center">
  <img src="assets/final-cut.png" alt="wHACKiest 2026 Offline Finale Shortlist — Team Diet Code (S11)" width="88%" />
</p>

---

## The Problem

During a medical emergency, families are rarely in a state to cross-check a 40-page policy document against a 12-page hospital bill and a rejection email scattered across Gmail and Drive. Under pressure at the billing desk, most people end up absorbing unfair rejections and duplicate charges out of pocket.

- **58 Crore+** insured Indians filing **3.26 Crore+ health claims/year** *(IRDAI)*
- **2.97 Lakh** grievances logged on IRDAI's *Bima Bharosa* portal in FY26 alone, up from 2.58L in FY25 (~69% claim disputes — *Finance Ministry / IRDAI*)
- **₹2 Crore** fine levied by IRDAI on Star Health in Nov 2026 for unjustified claim rejections and unsupported deductions

Existing alternatives fall short: *Bima Bharosa* is only a filing portal (no bill audit or deadline tracking), third-party claim agents take a **10–15% payout cut**, and generic AI chatbots hallucinate insurance regulations while lacking controlled access to actual family records.

---

## Key Capabilities

1. **Deterministic IRDAI 2024 Rule Audit (0 LLM Calls):** Evaluates every rupee and statutory timeline against verified rules codified in `rules/irdai_2024_rules.json`—zero hallucinated clauses or math.
2. **Visual Bill Red-Pen X-Ray (`mcp_server/bill_xray.py`):** Uses `PyMuPDF` + `RapidFuzz` to locate exact duplicate hospital line items and stamp red bounding boxes, overcharge callouts, and an audit header directly onto the original PDF pages.
3. **Insurer Rejection Decoder & Auto-Rebuttal (`mcp_server/rejection_decoder.py`):** Parses pasted insurer repudiation emails (with 3 instant presets: *Moratorium/PED*, *Room-Rent Cut*, *45-Day Stall*), flags the exact unlawful sentence against `rules/irdai_2024_rules.json`, and injects a clause-cited counter-argument straight into the GRO appeal draft.
4. **1-Click Bima Bharosa Evidence Pack PDF (`mcp_server/evidence_pack.py`):** Generates a downloadable, filing-ready PDF dossier containing a tamper-proof **SHA-256 hash** of the hospital bill, case/policy summary, violated IRDAI mandates, RapidFuzz duplicate table, GRO appeal draft, and the Red-Pen X-Ray annotated bill merged automatically as **Exhibit A**.
5. **Live Application Observability (`/observability`):** Real-time FastAPI telemetry middleware tracking live **RPM**, **error count & rate (%)**, **average + P95 latency**, **active users/devices**, per-endpoint performance bars, live request stream filters, and 1-click **Reset** (dashboard polling strictly excluded from metrics).
6. **Strict HITL Gate & DPDP Privacy Vault:** Scoped Google OAuth (`drive.readonly`, `gmail.compose` draft-only, `calendar.events`), local Presidio + regex PII redaction, ElevenLabs multilingual voice briefs (EN/HI/KN), and a local SQLite vault with **1-Click DPDP Delete**.

---

## How ClaimBack MCP Works

### Registered FastMCP Tools (`mcp_server/server.py`)

1. **`drive_policy_fetcher`** (`drive.readonly`) — Syncs hospital bill and policy schedule PDFs live from Google Drive to extract line items, policy terms, and continuous renewal history.
2. **`irdai_rule_auditor`** (`local.deterministic`) — Audits the claim against 5 codified IRDAI 2024 rules and runs `RapidFuzz` token-sort matching to flag duplicate hospital bill line items with zero LLM involvement.
3. **`gmail_draft_escalator`** (`gmail.compose`, draft-only) — Prepares an editable Grievance Redressal Officer (GRO) appeal draft populated with the exact uploaded or Drive bill figures and decoded rebuttals. Hard-blocked (`BLOCKED_BY_HITL_GATE`) until explicit human approval—zero autonomous sending.
4. **`calendar_sla_tracker`** (`calendar.events`) — Schedules statutory escalation clocks on Google Calendar: 3-hour hospital discharge cap, 14-day insurer grievance resolution deadline, and 30-day Insurance Ombudsman eligibility.

### IRDAI 2024 Rules Verified (`rules/irdai_2024_rules.json`)

| Rule ID | Mandate | Regulatory Reference |
| :--- | :--- | :--- |
| `IRDAI_CASHLESS_1HR` | Initial cashless decision within **1 hour** of request | Sep 2024 Circular, Sec I, Part B, V.3(i), 1(i) |
| `IRDAI_DISCHARGE_3HR` | Final discharge authorization within **3 hours** (extra stay cost borne by insurer from shareholders' funds) | Sep 2024 Circular, Sec I, Part B, V.3(i), 2(i)–(ii) |
| `IRDAI_REIMBURSEMENT_15D` | Non-cashless settlement within **15 days** of submission; delays attract **bank rate + 2% interest** paid *suo motu* from intimation | Sep 2024 Circular, Sec I, Part B, V.2(ii) & V.3(iii)(6) |
| `IRDAI_MORATORIUM_60M` | After **60 continuous months** (including ported/migrated credits), non-disclosure/misrepresentation contestability is barred except **established fraud** *(applies to initial sum insured; separate 60-mo clock on enhancements; permanent exclusions remain separate)* | IRDAI (Insurance Products) Regs 2024, Sch. III, Para 8 & May 2024 Circular, Ch. I, Para 13 |
| `IRDAI_PMC_CRC_REPUDIATION` | No repudiation without **PMC** or 3-member **CRC** approval; rejections and partial disallowances must cite specific policy clauses in writing | Sep 2024 Circular, Sec I, Part B, V.3(iii) & May 2024 Circular, Ch. I, Para 17 |
| Duplicate Bill Audit | `RapidFuzz` token-sort ratio catches repeated or slightly reworded hospital consumables billed on the same date and highlights them directly on the PDF | Itemized bill verification |

> **Escalation note:** Policyholders can file with the insurer's GRO or directly on IRDAI's *Bima Bharosa* portal anytime (14-day insurer resolution SLA), and approach the Insurance Ombudsman (claims up to ₹50 Lakh) if unresolved after 30 days or resolved unsatisfactorily.

---

## Architecture

```text
[1. CLIENT & OAUTH]              [2. DETERMINISTIC ENGINE]              [3. EVIDENCE & HITL GATE]        [4. SCOPED MCP OUTPUTS]
Tailwind UI (Light / OLED Dark)  FastAPI · FastMCP (0 LLM Calls)        ZERO AUTO-SEND                   Google Workspace MCP
┌─────────────────────────┐      ┌────────────────────────────────┐     ┌─────────────────────────┐      ┌─────────────────────────┐
│ • Live Google Drive Sync│HTTPS │ • PyMuPDF Bill & Policy Parsers│Audit│ • Red-Pen Bill X-Ray PDF│Human │ • Gmail MCP (Draft-Only)│
│ • Upload Bill & Policy  ├─────►│ • Presidio + Regex PII Masking ├────►│ • Bima Bharosa Evidence │Appr. │   Editable GRO Appeal   │
│ • Rejection Decoder UI  │+PDFs │ • 5 IRDAI 2024 Python Rules    │Rpt. │   Pack PDF (+Exhibit A) ├─────►│ • Calendar MCP:         │
│ • Live What-If Simulator│      │ • RapidFuzz Duplicate Detector │     │ • ElevenLabs EN/HI/KN   │      │   3-hr, 14-d & 30-d SLA │
└────────────┬────────────┘      └───────────────┬────────────────┘     └────────────┬────────────┘      └────────────┬────────────┘
             │                                   │ Store (SHA-256)                   │ Log                            │
             ▼                                   ▼                                   ▼                                ▼
┌────────────────────────────────────┐  ┌──────────────────────────────────────────────────────────────────────────────────────┐
│ LIVE OBSERVABILITY (/observability)│  │ LOCAL PRIVACY & AUDIT VAULT (DPDP ACT ALIGNED)                                       │
│ RPM · Errors · Avg/P95 · Devices   │  │ Local SQLite Vault (claimback_vault.db) · Git-Ignored Uploads · 1-Click DPDP Delete  │
└────────────────────────────────────┘  └──────────────────────────────────────────────────────────────────────────────────────┘
```

---

## Running Locally

```bash
git clone [https://github.com/armit26/DietCode-ClaimBack-MCP.git](https://github.com/armit26/DietCode-ClaimBack-MCP.git)
cd DietCode-ClaimBack-MCP

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Optional: enable spaCy NER for Microsoft Presidio (automatic regex fallback runs without it)
python -m spacy download en_core_web_sm

# 1. Run the automated test suite (72 unit & API tests)
python -m pytest -q

# 2. Start the interactive web app + live observability dashboard
uvicorn api:app --reload
# Main App:           [http://127.0.0.1:8000](http://127.0.0.1:8000)
# Live Observability: [http://127.0.0.1:8000/observability](http://127.0.0.1:8000/observability)

# 3. Run the standalone CLI audit + HITL approval demo
python demo_run.py

# 4. Run the 4-tool Python FastMCP server
python -m mcp_server.server
```

### Google OAuth & Voice Generation Setup

- **Google Workspace MCP (Optional — graceful offline fallback built in):** Place your Google Cloud OAuth `credentials.json` in the project root to enable live `drive.readonly`, `gmail.compose`, and `calendar.events` calls. Both `credentials.json` and `token.json` are git-ignored.
- **ElevenLabs Multilingual Voice Briefs:** Copy `.env.example` to `.env`, then set `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID`. `.env` is ignored by Git; never commit API keys.

```bash
# Test local PII masking (Presidio + spaCy-safe regex fallback)
python privacy_mask.py

# Verify ElevenLabs key without generating audio
python voice_elevenlabs.py --check-key

# Generate English, Hindi, and Kannada Multilingual v2 clips into voice_clips/
python voice_elevenlabs.py
```

---

## Tech Stack

| Layer | Tools | Role |
| :--- | :--- | :--- |
| **Frontend** | Tailwind CSS (`frontend/index.html`) + Vanilla SVG (`frontend/observability.html`) | Audit workspace, OLED dark/light toggle, Red-Pen X-Ray viewer, Rejection Decoder, and live telemetry UI |
| **MCP Layer** | Python `FastMCP` SDK + Google OAuth 2.0 | Standardized read-only and draft-only tool bridge to Drive, Gmail, and Calendar |
| **Backend** | FastAPI + Uvicorn (`api.py`) | REST bridge, Live Drive-to-Audit sync, PDF endpoints, telemetry middleware, and offline fallback |
| **Document & PDF Engine** | `PyMuPDF` (`pdf_parser.py`, `policy_parser.py`, `bill_xray.py`, `evidence_pack.py`) + `RapidFuzz` | Deterministic hospital bill & policy parsing, Red-Pen PDF highlighting, and SHA-256 Evidence Pack compilation |
| **Rules & Defense** | Pure Python (`auditor.py`, `rejection_decoder.py`) + `rules/irdai_2024_rules.json` | Zero-hallucination IRDAI May & Sep 2024 auditing and clause-cited rejection rebuttal generation |
| **Observability** | `mcp_server/observability.py` + `frontend/observability.html` | Real-time RPM, error rate, avg + P95 latency, active device tracking, stream filters, and 1-click Reset |
| **Voice Co-Pilot** | ElevenLabs Multilingual v2 + Web Speech fallback | Spoken rights briefs in English, Hindi, and Kannada |
| **Privacy & Vault** | Microsoft Presidio (`privacy_mask.py`) + Local SQLite | Local PII redaction (with spaCy-safe fallback), SHA-256 audit vault, and 1-Click DPDP Delete |
| **Dev Tooling & QA** | `pytest` (72 tests) · `whackiest_tools` · GitHub Actions | Automated unit/API tests, interactive `whack:` commit hook, and Personalized README bot |

---

## Repository Structure

```text
├── .github/workflows/
│   └── personalized-readme.yml    # Automated Personalized README PR bot
├── assets/
│   └── final-cut.png              # wHACKiest 2026 Offline Finale shortlist
├── frontend/
│   ├── index.html                 # Interactive Audit UI, X-Ray Viewer, Rejection Decoder & HITL Gate
│   └── observability.html         # Live Application Observability Dashboard (Light / OLED Dark)
├── mcp_server/
│   ├── __init__.py
│   ├── auditor.py                 # Deterministic 5-rule IRDAI engine + RapidFuzz bill audit
│   ├── bill_xray.py               # PyMuPDF Red-Pen visual hospital bill highlighter
│   ├── evidence_pack.py           # SHA-256 Bima Bharosa Evidence Pack PDF builder (+ Exhibit A)
│   ├── observability.py           # Thread-safe live HTTP telemetry engine (RPM, Errors, P95, Devices)
│   ├── pdf_parser.py              # Deterministic PyMuPDF hospital bill line-item parser
│   ├── policy_parser.py           # Deterministic PyMuPDF policy schedule terms parser
│   ├── rejection_decoder.py       # Deterministic insurer rejection parser & auto-rebuttal generator
│   └── server.py                  # Python FastMCP server exposing 4 scoped tools
├── rules/
│   └── irdai_2024_rules.json      # Codified IRDAI May & Sep 2024 rules + citations
├── sample_data/
│   ├── case_cb_204.json           # Synthetic fallback test case (72-mo moratorium)
│   ├── sample_bill_bengaluru.pdf  # 26-item Bengaluru hospital bill (₹1,73,140 / ₹35,550 dupes)
│   └── sample_policy_cb_204.pdf   # Policy schedule PDF (₹10L Sum Insured, 1% room cap, 10% co-pay)
├── scripts/
│   └── make_sample_bills.py       # Synthetic PDF generator for deterministic testing
├── tests/                         # 72 automated unit & API tests across all modules
├── voice_clips/                   # Generated multilingual ElevenLabs audio briefs (EN / HI / KN)
├── whackiest_tools/               # Interactive git commit classification hook
├── api.py                         # FastAPI bridge, Drive sync, telemetry middleware & SQLite vault
├── demo_run.py                    # Standalone CLI audit + HITL gate demo
├── google_tools.py                # Google Drive, Gmail Draft, and Calendar OAuth wrappers
├── privacy_mask.py                # Local Presidio + spaCy-safe regex PII redaction
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Milestones Shipped

- [x] **Round 1 & Online Ideathon:** Codified IRDAI 2024 ruleset, 4-tool Python `FastMCP` server, `RapidFuzz` duplicate detector, local PII masking preview, and HITL web prototype
- [x] **Offline Finale Core Build (Dec 1–2 @ RIT):** Live Google OAuth (`drive.readonly` Drive-to-Audit sync, `gmail.compose` upload-aware GRO drafts, `calendar.events` SLA clocks), deterministic `PyMuPDF` bill & policy schedule parsers, spaCy-safe local PII masking, ElevenLabs EN/HI/KN voice clips, local SQLite DPDP vault with 1-Click Delete, OLED black dark mode, and `whackiest_tools` + GitHub Actions README automation
- [x] **Finale Features:** Visual Hospital Bill **Red-Pen X-Ray**, 1-click SHA-256 **Bima Bharosa Evidence Pack PDF** (with Exhibit A merged), deterministic **Insurer Rejection Decoder & Auto-Rebuttal**, live **`/observability` Telemetry Dashboard** (RPM, Error Rate, Avg + P95 Latency, Active Clients, Reset), and **72 passing automated tests**

---

## Privacy & Disclaimer

- **Human-in-the-Loop (HITL):** Gmail integration is restricted to editable drafts (`gmail.compose`) and hard-gated behind explicit user approval—ClaimBack MCP never sends emails autonomously.
- **DPDP Act Aligned:** Hospital bills and policy PDFs are parsed locally on-device, patient names and policy IDs are masked via `privacy_mask.py`, credentials and uploads stay git-ignored, and the local SQLite audit vault supports instant **1-Click DPDP Delete**.
- **Not Legal Advice:** ClaimBack MCP is a clause-backed claim audit and appeal-drafting assistant, not formal legal counsel. Final escalation decisions stay with the policyholder.

---

**Team Diet Code**

## Team Contributions

ClaimBack MCP was developed collaboratively by Team Diet Code. These credits summarize the work recorded in the repository history; see [contribution.md](./contribution.md) for details and branch-status context.

- **[Armit (@armit26)](https://github.com/armit26):** Project foundation, deterministic IRDAI audit engine, FastMCP/FastAPI and Google integrations, claim workflow UI, vault, evidence and observability features, and developer tooling.
- **[Ayush Singh (@VoidxAyush)](https://github.com/VoidxAyush):** Privacy masking and multilingual voice generation, theme transitions, and security and licensing documentation.
- **[Neha Reddy (@nehareddies)](https://github.com/nehareddies):** Hospital bill and policy PDF parsers, sample data and parser tests, and deterministic rejection decoding with rebuttal support.
- **[Ankit Kumar (@gautam24jun)](https://github.com/gautam24jun):** Frontend controls for the claim audit workflow.

The guided chatbot was proposed in [PR #23](https://github.com/armit26/DietCode-ClaimBack-MCP/pull/23), which is closed without a merge. Refer to the PR or your fork when showcasing that work; it is not part of upstream `main`.
