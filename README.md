# CloudEagle AI-Generated Integration Builder

> **MBA Product Management Prototype — Calendly API v2 MVP**  
> An AI-assisted, security-gated SaaS integration builder that turns official API documentation into a validated, read-only 6-module Python connector inside a clean 6-screen enterprise Streamlit interface.

> **Simulation Notice:** All sandbox HTTP executions and production deployment/rollback states in this prototype are explicitly labelled **`[SIMULATED]`**. No live Calendly accounts are modified and no live production deployments are performed.

---

## Live Links & Demo Assets
- **Interactive Figma Prototype (6 Clickable Screens):** https://www.figma.com/proto/yFsLNTbOgovA9obwqdxt5T/CloudEagle-AI-Integration-Builder?node-id=2-17&starting-point-node-id=2%3A17&scaling=scale-down-width
- **8-Slide Presentation Deck (Google Slides):** https://docs.google.com/presentation/d/1sdLRVpe9QO6Zizu7NY2PV5qzlcQhMGRehCyCFB4OSM8/edit
- **Demo Screenshots:** [`docs/screenshots/`](docs/screenshots/) (`screen1_dashboard.png`, `screen3_ai_analysis.png`, `screen5_pass_ast_and_sandbox.png`, `screen5_blocked_unsafe_injection.png`, `screen6_deployed_audit_log.png`)

---

## Key Capabilities
- **6-Screen Enterprise Workflow:** Integration Dashboard → Connect Application → AI Doc Analysis → Generated Code → Sandbox & Security → Approve & Deploy.
- **Grounded, Read-Only API Extraction:** Uses structured JSON outputs (Pydantic schemas via `google-genai`) and explicitly excludes undocumented Calendly endpoints (`/users`, `/usage`, `/analytics`, `/billing`, `/seats`, `/licenses`).
- **Deterministic 7-Check AST Security Gate:** Blocks syntax errors, missing modules, unsafe imports/calls, mutating HTTP methods, hardcoded secrets, unapproved dependencies, and external exfiltration domains before any code can run.
- **Zero-Network Mock Sandbox:** Executes validated bundles inside a restricted pure-Python namespace against an in-memory `MockCalendlySession` across 5 deterministic scenarios (happy path, cursor pagination, `401` redaction, `429` retry/backoff, and `500` bounded retries).
- **Human Approval & Governance:** Requires passing static + sandbox gates, masked credential entry (immediately converted to a non-reversible `vault://cloudeagle/calendly/<hash>` reference), explicit dual confirmation, rollback controls, and an immutable timestamped audit log.

---

## Live Gemini Mode vs. Offline Demo Mode

Toggle **Live Gemini API Mode** in the left sidebar at any time:

| Mode | Extraction | Code Generation | Repair / Regen | Best For |
|---|---|---|---|---|
| **Live Gemini Mode (ON)** | `GEMINI_EXTRACTION_MODEL` (`gemini-3.5-flash-lite`) via `google-genai` structured output | `GEMINI_CODEGEN_MODEL` (`gemini-3.8-flash`) with automatic fallback on `429` / `RESOURCE_EXHAUSTED` and `120s` timeout | Fast `GEMINI_EXTRACTION_MODEL` first with `60s` timeout | Real-time AI extraction and custom documentation testing |
| **Offline Demo Mode (OFF)** | Deterministic `spec_from_verified_calendly()` from `specs/calendly_v2_spec.json` | Verified 6-module `build_reference_calendly_bundle()` | Verified reference restore | Reliable, zero-latency executive presentations or restricted Wi-Fi |

---

## Quick Start

```powershell
# 1. Clone and enter the repository
git clone <your-repo-url>
cd ai-integration-builder

# 2. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY to your Google AI Studio API key
```

Configured environment keys in [`.env.example`](.env.example):
```env
GEMINI_API_KEY=your_google_ai_studio_api_key_here
GEMINI_EXTRACTION_MODEL=gemini-3.5-flash-lite
GEMINI_CODEGEN_MODEL=gemini-3.8-flash
```

```powershell
# 5. Verify Gemini API connectivity
python check_gemini.py

# 6. Run the automated test suite (41 offline tests; 1 optional live test)
pytest -v

# Optional: include the live Gemini spec-extraction smoke test (all 42 tests)
$env:RUN_LIVE_GEMINI_TESTS="1"; pytest -v

# 7. Launch the 6-screen Streamlit UI
streamlit run app.py
```

Open **http://localhost:8501** in your browser.

---

## Project Structure

```text
ai-integration-builder/
├── .streamlit/
│   └── config.toml                 # CloudEagle light enterprise Streamlit theme
├── docs/
│   ├── PRD.md                      # Product Requirements Document
│   ├── ARCHITECTURE.md             # Modular architecture, Mermaid diagram & model rationale
│   ├── SECURITY_FRAMEWORK.md       # 16 controls across 4 layers & 3-tier sandbox fallback
│   └── TEST_CASES_AND_RESULTS.md   # 12 test categories, pytest results & QA findings
├── specs/
│   └── calendly_v2_spec.json       # Verified Calendly API v2 specification & forbidden paths
├── src/
│   ├── __init__.py
│   ├── schemas.py                  # Unified Pydantic v2 contracts across all layers
│   ├── doc_processor.py            # SSRF URL validator & prompt-injection sanitizer
│   ├── spec_extractor.py           # Structured Gemini extraction + SHA-256 caching
│   ├── code_generator.py           # 6-module connector generator, fallback & component repair
│   ├── code_validator.py           # Deterministic 7-check AST security & accuracy gate
│   ├── sandbox_runner.py           # Zero-network mock HTTP sandbox & reference bundle
│   └── deployment_manager.py       # Approval gate, vault references, rollback & audit log
├── tests/
│   ├── __init__.py
│   ├── test_app_smoke.py           # Streamlit AppTest startup smoke test
│   ├── test_intelligence.py        # Layer 1 ingestion, extraction & codegen unit tests
│   └── test_security_and_sandbox.py# Layer 2/3 AST gate, sandbox & deployment unit tests
├── .env.example                    # Environment variable template (never commit .env)
├── .gitignore
├── app.py                          # 6-screen Enterprise Streamlit UI
├── check_gemini.py                 # Standalone Gemini API connectivity & JSON output check
├── PROJECT_RULES.md                # Mandatory engineering & security guardrails
├── requirements.txt                # Clean minimal dependency list
└── README.md
```

---

## Engineering Guardrails
All modules follow [`PROJECT_RULES.md`](PROJECT_RULES.md):
- Never hardcode secrets; always load credentials via environment variables (`python-dotenv`).
- Never execute raw AI-generated code directly on the host OS.
- MVP connectors are strictly read-only (`GET` only).
- Never invent undocumented Calendly endpoints.
- Enforce structured JSON outputs via Pydantic schemas and `google-genai`.
- Label every simulated sandbox and deployment output as **`[SIMULATED]`**.
