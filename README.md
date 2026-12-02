<!-- WHACKIEST-README:START -->
# DietCode-ClaimBack-MCP

> **Detected Project Profile:** **Fintech / InsurTech** | **AI / NLP** | **Developer Tool / MCP Server** | **Web Application**

## What This Project Does

Indian health insurance policyholders routinely face unfair claim rejections, duplicate charges on itemized hospital bills, opaque policy exclusions, and missed IRDAI statutory deadlines. Generic LLMs hallucinate financial/regulatory calculations and expose sensitive patient PII.

ClaimBack MCP solves this with a privacy-first, deterministic Model Context Protocol (MCP) assistant that parses digital hospital bills, verifies continuous coverage via read-only Google Drive OAuth, audits claims against IRDAI 2024 rules, redacts PII locally before generating multilingual audio briefs (English, Hindi, Kannada), stores audit records locally with 1-click DPDP erasure, and gates Gmail grievance drafts and Calendar SLA reminders behind strict Human-in-the-Loop (HITL) approval.

## Verified Technology Stack

`fastapi` · `fastmcp` · `google-api-python-client` · `google-auth-httplib2` · `google-auth-oauthlib` · `presidio-analyzer` · `presidio-anonymizer` · `pydantic` · `pymupdf` · `python-dotenv` · `python-multipart` · `rapidfuzz` · `reportlab` · `spacy`

## Financial & Regulatory Workflow
- **Deterministic Auditing:** Executes verifiable rule and duplicate-charge checks in code rather than relying on LLM arithmetic.
- **Compliance & Data Protection:** Separates sensitive financial/medical records from external calls, applies local PII redaction, and enforces explicit Human-in-the-Loop (HITL) approval before any outbound escalation.
- **Auditability & Erasure:** Maintains traceable audit records with instant deletion support for user data control.

## AI, NLP & Privacy Pipeline
- **Detected Intelligence & Matching Libraries:** `presidio-analyzer`, `presidio-anonymizer`, `rapidfuzz`, `spacy`
- **Privacy Boundary:** Personal identifiers are scrubbed locally prior to external voice or language API invocations.
- **Validation Strategy:** Combines deterministic rule verification with automated unit test checks (`tests/`).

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
Open `http://127.0.0.1:8000` in your browser.

### Discovered API Endpoints
- `DELETE /api/vault/{record_id}`
- `GET /`
- `GET /api/bill-xray/download`
- `GET /api/case/{case_id}`
- `GET /api/mcp/drive-sync`
- `GET /api/metrics/live`
- `GET /api/rejection-decoder/presets`
- `GET /api/vault`
- `GET /observability`
- `POST /api/approve`

### Guided Insurance Chat
The browser includes a guided, local-only helper for common claim delays, rejections, policy terms, bill questions, and escalation routes. Preset buttons show answers with citations to the bundled IRDAI 2024 rules; “Other” matches typed English questions against that same curated guidance. Chat messages are not sent to an AI provider or saved to the server. It does not read policy PDFs or provide legal advice.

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

## Recent Engineering Activity

- `Merge pull request #33 from armit26/feat/rejection-decoder`
- `feat: add deterministic insurer rejection decoder and auto-rebuttal`
- `Merge pull request #32 from armit26/bot/update-readme`
- `scribble: update personalized README [skip ci]`
- `Merge pull request #31 from armit26/feat/evidence-pack-pdf`
- `checkpoint: add tests for EvidencePackRequest, download_evidence_pack_endpoint in api.py, index.html (+2 more)`
- `Merge pull request #30 from armit26/bot/update-readme`
- `scribble: update personalized README [skip ci]`
<!-- WHACKIEST-README:END -->

---

## Preserved Project Notes

# ClaimBack MCP

An MCP-powered, deterministic health insurance claims auditor and human-approved appeal assistant for Indian families.

[![Track](https://img.shields.io/badge/Track%201-Make%20MCP%20Matter-1A1E66?style=flat-square)](https://github.com/armit26/DietCode-ClaimBack-MCP)
[![Finale](https://img.shields.io/badge/wHACKiest%202026-Top%2068%20Finalist%20(S11)-15803D?style=flat-square)](https://whackiest-2026.vercel.app/Offline-Finale-shortlisted)
[![Stack](https://img.shields.io/badge/Stack-FastMCP%20%7C%20FastAPI%20%7C%20PyMuPDF%20%7C%20ElevenLabs-374151?style=flat-square)](https://github.com/armit26/DietCode-ClaimBack-MCP)
[![Tests](https://img.shields.io/badge/Tests-46%20Passed-15803D?style=flat-square)](https://github.com/armit26/DietCode-ClaimBack-MCP)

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

## How ClaimBack MCP Works

ClaimBack MCP connects a family's everyday apps via **Model Context Protocol (MCP)** using strict least-privilege read-only and draft-only OAuth scopes. Instead of letting an LLM guess arithmetic or invent legal citations, ClaimBack parses hospital bills and policy schedule PDFs locally with `PyMuPDF`, masks sensitive PII on-device, and evaluates every rupee and deadline against **deterministic Python rules** codified from IRDAI's May and September 2024 Master Circulars.

### Registered FastMCP Tools (`mcp_server/server.py`)

1. **`drive_policy_fetcher`** (`drive.readonly`) — Syncs hospital bill and policy schedule PDFs live from Google Drive to extract line items, policy terms, and continuous renewal history.
2. **`irdai_rule_auditor`** (`local.deterministic`) — Audits the claim against 5 codified IRDAI 2024 rules and runs `RapidFuzz` token-sort matching to flag duplicate hospital bill line items with zero LLM involvement.
3. **`gmail_draft_escalator`** (`gmail.compose`, draft-only) — Prepares an editable Grievance Redressal Officer (GRO) appeal draft populated with the exact uploaded or Drive bill figures. Hard-blocked (`BLOCKED_BY_HITL_GATE`) until explicit human approval—zero autonomous sending.
4. **`calendar_sla_tracker`** (`calendar.events`) — Schedules statutory escalation clocks on Google Calendar: 3-hour hospital discharge cap, 14-day insurer grievance resolution deadline, and 30-day Insurance Ombudsman eligibility.

### IRDAI 2024 Rules Verified (`rules/irdai_2024_rules.json`)

| Rule ID | Mandate | Regulatory Reference |
| :--- | :--- | :--- |
| `IRDAI_CASHLESS_1HR` | Initial cashless decision within **1 hour** of request | Sep 2024 Circular, Sec I, Part B, V.3(i), 1(i) |
| `IRDAI_DISCHARGE_3HR` | Final discharge authorization within **3 hours** (extra stay cost borne by insurer from shareholders' funds) | Sep 2024 Circular, Sec I, Part B, V.3(i), 2(i)–(ii) |
| `IRDAI_REIMBURSEMENT_15D` | Non-cashless settlement within **15 days** of submission; delays attract **bank rate + 2% interest** paid *suo motu* from intimation | Sep 2024 Circular, Sec I, Part B, V.2(ii) & V.3(iii)(6) |
| `IRDAI_MORATORIUM_60M` | After **60 continuous months** (including ported/migrated credits), non-disclosure/misrepresentation contestability is barred except **established fraud** *(applies to initial sum insured; separate 60-mo clock on enhancements; permanent exclusions remain separate)* | IRDAI (Insurance Products) Regs 2024, Sch. III, Para 8 & May 2024 Circular, Ch. I, Para 13 |
| `IRDAI_PMC_CRC_REPUDIATION` | No repudiation without **PMC** or 3-member **CRC** approval; rejections and partial disallowances must cite specific policy clauses in writing | Sep 2024 Circular, Sec I, Part B, V.3(iii) & May 2024 Circular, Ch. I, Para 17 |
| Duplicate Bill Audit | `RapidFuzz` token-sort ratio catches repeated or slightly reworded hospital consumables billed on the same date | Itemized bill verification |

> **Escalation note:** Policyholders can file with the insurer's GRO or directly on IRDAI's *Bima Bharosa* portal anytime (14-day insurer resolution SLA), and approach the Insurance Ombudsman (claims up to ₹50 Lakh) if unresolved after 30 days or resolved unsatisfactorily.

---

## Architecture

```text
[1. CLIENT & OAUTH]              [2. DETERMINISTIC ENGINE]              [3. HITL GATE & VOICE]           [4. SCOPED MCP OUTPUTS]
Tailwind UI (Light / OLED Dark)  FastAPI · FastMCP (Local Python)       ZERO AUTO-SEND                   Google Workspace MCP
┌─────────────────────────┐      ┌────────────────────────────────┐     ┌─────────────────────────┐      ┌─────────────────────────┐
│ • Live Google Drive Sync│HTTPS │ • PyMuPDF Bill & Policy Parsers│Audit│ • Red/Green clause diff │Human │ • Gmail MCP (Draft-Only)│
│ • Upload Bill & Policy  ├─────►│ • Presidio + Regex PII Masking ├────►│ • 1-Click Human Approve │Appr. │   Editable GRO Appeal   │
│ • Live What-If Simulator│+PDFs │ • 5 IRDAI 2024 Python Rules    │Rpt. │ • ElevenLabs Voice      ├─────►│ • Calendar MCP:         │
│ • Offline Fallback Mode │      │ • RapidFuzz Duplicate Detector │     │   Brief (EN · HI · KN)  │      │   3-hr, 14-d & 30-d SLA │
└─────────────────────────┘      └───────────────┬────────────────┘     └────────────┬────────────┘      └────────────┬────────────┘
                                                 │ Store (SHA-256)                   │ Log                            │
                                                 ▼                                   ▼                                ▼
                           ┌──────────────────────────────────────────────────────────────────────────────────────────┴───┐
                           │           LOCAL PRIVACY & AUDIT VAULT (DPDP ACT ALIGNED)                                     │
                           │   Local SQLite Vault (claimback_vault.db) · Git-Ignored Uploads · 1-Click DPDP Delete        │
                           └──────────────────────────────────────────────────────────────────────────────────────────────┘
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

# 1. Run the automated test suite (46 unit tests)
python -m pytest -q

# 2. Start the interactive web app (FastAPI + Drive Sync + Audit UI + What-If simulator)
uvicorn api:app --reload
# Open [http://127.0.0.1:8000](http://127.0.0.1:8000)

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
| **Frontend** | Tailwind CSS (`frontend/index.html`) | Audit dashboard, OLED black dark/light toggle, What-If simulator, and HITL gate UI |
| **MCP Layer** | Python `FastMCP` SDK + Google OAuth 2.0 | Standardized read-only and draft-only tool bridge to Drive, Gmail, and Calendar |
| **Backend** | FastAPI + Uvicorn (`api.py`) | REST bridge, Live Drive-to-Audit sync, PDF upload endpoints, and offline fallback |
| **Document Audit** | `PyMuPDF` (`pdf_parser.py`, `policy_parser.py`) + `RapidFuzz` | Deterministic multi-row hospital bill & policy schedule parsing + fuzzy duplicate detection |
| **Rules Engine** | Pure Python (`mcp_server/auditor.py`) + `rules/irdai_2024_rules.json` | Zero-hallucination IRDAI May & Sep 2024 compliance auditing |
| **Voice Co-Pilot** | ElevenLabs Multilingual v2 + Web Speech fallback | Spoken rights briefs in English, Hindi, and Kannada |
| **Privacy & Vault** | Microsoft Presidio (`privacy_mask.py`) + Local SQLite | Local PII redaction (with spaCy-safe fallback), SHA-256 audit vault, and 1-Click DPDP Delete |
| **Dev Tooling & QA** | `pytest` (46 tests) · `whackiest_tools` · GitHub Actions | Automated unit tests, interactive `whack:` commit hook, and Personalized README bot |

---

## Repository Structure

```text
├── .github/workflows/
│   └── personalized-readme.yml    # Automated Personalized README PR bot
├── assets/
│   └── final-cut.png              # wHACKiest 2026 Offline Finale shortlist
├── frontend/
│   └── index.html                 # Interactive Audit UI, OLED Dark Mode, What-If & HITL Gate
├── mcp_server/
│   ├── __init__.py
│   ├── auditor.py                 # Deterministic 5-rule IRDAI engine + RapidFuzz bill audit
│   ├── pdf_parser.py              # Deterministic PyMuPDF hospital bill line-item parser
│   ├── policy_parser.py           # Deterministic PyMuPDF policy schedule terms parser
│   └── server.py                  # Python FastMCP server exposing 4 scoped tools
├── rules/
│   └── irdai_2024_rules.json      # Codified IRDAI May & Sep 2024 rules + citations
├── sample_data/
│   ├── case_cb_204.json           # Synthetic fallback test case (72-mo moratorium)
│   ├── sample_bill_bengaluru.pdf  # 26-item Bengaluru hospital bill (₹1,73,140 / ₹35,550 dupes)
│   └── sample_policy_cb_204.pdf   # Policy schedule PDF (₹10L Sum Insured, 1% room cap, 10% co-pay)
├── scripts/
│   └── make_sample_bills.py       # Synthetic PDF generator for deterministic testing
├── tests/                         # 46 automated unit tests (auditor, parsers, privacy, API)
├── whackiest_tools/               # Interactive git commit classification hook
├── api.py                         # FastAPI bridge, Drive-to-Audit sync, and SQLite DPDP vault
├── demo_run.py                    # Standalone CLI audit + HITL gate demo
├── google_tools.py                # Google Drive, Gmail Draft, and Calendar OAuth wrappers
├── privacy_mask.py                # Local Presidio + spaCy-safe regex PII redaction
├── requirements.txt
├── .gitignore
└── README.md
```

### Milestones & Roadmap

- [x] **Round 1 & Online Ideathon:** Codified IRDAI 2024 ruleset, 4-tool Python `FastMCP` server, `RapidFuzz` duplicate detector, local PII masking preview, and HITL web prototype
- [x] **Offline Finale Build (Dec 1–2 @ RIT):** Live Google OAuth (`drive.readonly` Drive-to-Audit sync, `gmail.compose` upload-aware GRO drafts, `calendar.events` SLA clocks), deterministic `PyMuPDF` bill & policy schedule parsers, spaCy-safe local PII masking, ElevenLabs EN/HI/KN voice clips, local SQLite DPDP vault with 1-Click Delete, OLED black dark mode, 46 passing unit tests, and `whackiest_tools` + GitHub Actions README automation
- [ ] **Finale Polish:** Dynamic ElevenLabs Voice + real PII-masked "Ask Your Claim" Q&A, 1-click legal-grade Evidence Pack PDF export, and Live MCP Execution Trace & Security Telemetry drawer

---

## Privacy & Disclaimer

- **Human-in-the-Loop (HITL):** Gmail integration is restricted to editable drafts (`gmail.compose`) and hard-gated behind explicit user approval—ClaimBack MCP never sends emails autonomously.
- **DPDP Act Aligned:** Hospital bills and policy PDFs are parsed locally on-device, patient names and policy IDs are masked via `privacy_mask.py`, credentials and uploads stay git-ignored, and the local SQLite audit vault supports instant **1-Click DPDP Delete**.
- **Not Legal Advice:** ClaimBack MCP is a clause-backed claim audit and appeal-drafting assistant, not formal legal counsel. Final escalation decisions stay with the policyholder.

---

**Team Diet Code**