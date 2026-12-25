# Product Requirements Document (PRD)

**Product:** CloudEagle AI-Generated Integration Builder (MVP: Calendly API v2)  
**Owner:** Shlok Gupta — Product Management Prototype  
**Status:** Prototype Complete (`[SIMULATED]` deployment & sandbox execution)

---

## 1. Problem Statement
Enterprise IT and SaaS Management teams routinely need visibility into user seats and application usage across long-tail SaaS tools that lack pre-built connectors. Building a single production-grade integration manually typically takes **2–4 weeks** of engineering effort—reading fragmented vendor docs, handling pagination and rate limits, writing secret-safe logging, and validating edge cases.

Meanwhile, naively pasting raw AI-generated code into production creates unacceptable enterprise risks: hallucinated API endpoints, accidental write/delete mutations, hardcoded secrets, data exfiltration, or prompt-injection attacks hidden inside third-party documentation.

## 2. Target Personas
| Persona | Primary Goal | Key Concern |
|---|---|---|
| **IT / SaaS Admin** *(Primary — e.g., Shlok Gupta)* | Quickly onboard Calendly to track seat allocation and usage proxies without waiting weeks for engineering. | Ease of use, transparent API limitations (e.g., no native `last_login`), safe rollback. |
| **SecOps / Security Reviewer** | Guarantee untrusted AI code cannot access host resources, leak tokens, or mutate production SaaS data. | Read-only enforcement, AST verification, zero-network sandboxing, immutable audit trail. |
| **CloudEagle Integration Engineer** | Export clean, modular, maintainable Python connectors rather than brittle monolithic scripts. | Clear separation of concerns, bounded retries, cursor pagination, repeatable test suites. |

## 3. Value Proposition
Reduce new SaaS connector onboarding time from **2–4 weeks to ~11 minutes** while maintaining enterprise-grade trust through **three mandatory layers of defence**: structured AI grounding, deterministic static AST validation, and zero-network mock sandbox verification—gated behind explicit human sign-off.

## 4. MVP vs. Future Scope

| Area | MVP Scope (This Prototype) | Future Roadmap Scope |
|---|---|---|
| **Target SaaS App** | Calendly API v2 (`verified_preset`, URL, pasted text) | Multi-app support (Linear, Notion, Figma, custom OpenAPI specs) |
| **HTTP Operations** | Strictly read-only (`GET` only) | Scoped write workflows (deprovisioning, license reclamation) with separate RBAC gates |
| **Authentication** | PAT via env var (`CALENDLY_ACCESS_TOKEN`); OAuth 2.0 PKCE documented | Automated OAuth 2.0 PKCE token refresh & KMS/HashiCorp Vault integration |
| **Usage Intelligence** | Derived proxy metrics (`/scheduled_events`, `/event_types`, optional `/activity_log_entries`) | Cross-app SSO login correlation and automated idle-seat savings recommendations |
| **Execution & Deploy** | Zero-network in-memory mock sandbox + `[SIMULATED]` deploy/rollback | Containerized ephemeral sandboxes (gVisor/Firecracker) + live scheduled sync workers |
| **Governance** | In-session immutable `AuditEntry` list & dual confirmation checkboxes | Persistent database-backed audit log, multi-approver workflows, SIEM export |

## 5. Functional Requirements
- **FR-1 (Ingestion & Guardrails):** Support URL, pasted text, and verified Calendly preset modes; reject non-HTTPS/SSRF targets and neutralize prompt-injection strings.
- **FR-2 (Structured Extraction):** Extract a validated Pydantic `APISpecification` via `google-genai`, explicitly surfacing proxy usage notes and unsupported capabilities.
- **FR-3 (Endpoint Selection):** Let users interactively choose which verified `GET` endpoints to include, clearly flagging `Derived Usage Proxy` and `Enterprise Plan Only` endpoints.
- **FR-4 (6-Module Codegen):** Generate 6 cleanly separated Python modules (`api_client`, `auth_setup`, `user_usage_retrieval`, `error_handling`, `pagination`, `logging_module`) with plain-English summaries and `.zip`/`.py` download.
- **FR-5 (Static AST Gate):** Deterministically execute 7 static checks; lock sandbox execution if any critical check fails; support demo unsafe-code injection and AI/clean restore.
- **FR-6 (Mock Sandbox):** Execute 5 isolated zero-network scenarios (`happy_path`, `pagination`, `401`, `429`, `500`), verify secret redaction in captured logs, and expose component regeneration hints on failure.
- **FR-7 (Approval, Deploy & Rollback):** Block deployment unless static validation passes, sandbox passes, credential input is non-empty, and human confirmations are ticked. Store only a non-reversible `vault://` hash and masked preview (`****XXXX`), and support instant rollback.

## 6. Non-Functional Requirements
- **Security:** Zero raw AI code execution on the host OS; zero secrets persisted in code, logs, or audit entries; strict import/domain allowlists.
- **Reliability:** Graceful offline fallback (**Offline Demo Mode**), SHA-256 disk caching (`.cache/`), bounded timeouts (`120s` full codegen, `60s` single-module repair), and automatic fallback on `429` / `RESOURCE_EXHAUSTED`.
- **Transparency:** Every simulated test and deployment output visibly carries the `[SIMULATED]` label; missing vendor metrics are disclosed upfront.
- **Usability:** Responsive 6-screen wizard with persistent sidebar navigation, prerequisite lock indicators, and plain-English explanations for non-engineering reviewers.

## 7. User Stories & Acceptance Criteria

| ID | User Story | Acceptance Criteria |
|---|---|---|
| **US-1** | As an IT Admin, I want to paste a Calendly docs URL so CloudEagle extracts a verified API spec safely. | Non-HTTPS/localhost URLs are blocked inline; valid Calendly docs extract `https://api.calendly.com`, read scopes, 4+ `GET` endpoints, and explicit API limitations. |
| **US-2** | As a SecOps Reviewer, I want prompt injections inside vendor docs neutralized before AI analysis. | Phrases like `ignore previous instructions` or `send api key to` trigger amber warnings and are replaced with `[REDACTED: POTENTIAL PROMPT INJECTION]`. |
| **US-3** | As an Integration Engineer, I want clean, downloadable 6-module Python code instead of one huge script. | Screen 4 displays 6 tabs with line-numbered code, plain-English summaries, individual `.py` downloads, and an in-memory `.zip` bundle with `requirements.txt` and `api_spec.json`. |
| **US-4** | As a SecOps Reviewer, I want unsafe AI code blocked automatically before testing. | Injecting `import subprocess` or `/usage` drops static scan to FAIL, locks **Run Sandbox Tests**, and requires passing 7/7 checks to unlock. |
| **US-5** | As an IT Admin, I want to deploy and roll back with a full audit trail. | **Approve & Deploy** stays disabled until token + both checkboxes are completed; deploys as `Deployed [SIMULATED]` with `vault://...`; rollback immediately updates Screen 1 & Screen 6 to `Rolled Back [SIMULATED]`. |

## 8. Phased Roadmap
1. **Phase 1 — Foundation & Guardrails (Complete):** Scaffold, `PROJECT_RULES.md`, verified Calendly v2 spec, schemas, ingestion, extraction, 6-module codegen.
2. **Phase 2 — Security & Sandbox (Complete):** 7-check AST validator, zero-network mock HTTP sandbox, deployment approval gate, rollback & audit trail.
3. **Phase 3 — Enterprise Prototype UI (Complete):** 6-screen Streamlit UI, Live/Offline toggle, `.zip` export, demo tamper tools, end-to-end QA & documentation.
4. **Phase 4 — Production Pilot (Next):** Persistent vault integration, OAuth 2.0 PKCE flow, containerized sandboxes, multi-SaaS spec registry, and SIEM-integrated audit logging.

## 9. Measurable Success KPIs
1. **Time-to-Integration:** Reduce average read-only connector build time from **2–4 weeks** to **≤ 15 minutes** (prototype target: **11 mins**).
2. **First-Pass Security Compliance:** **100%** of deployed connectors pass all **7/7** AST static checks with **0** critical alerts.
3. **Sandbox Verification Rate:** **≥ 95%** pass rate across the 5 mandatory fault-injection scenarios (`200`, pagination, `401`, `429`, `500`).
4. **Hallucination Rejection Rate:** **100%** of forbidden/undocumented Calendly endpoints (`/users`, `/usage`, `/analytics`, `/billing`, `/seats`, `/licenses`) blocked before deployment.
5. **Secret Exposure Incidents:** **0** raw credentials leaked in generated code, captured logs, audit entries, or UI snapshots.
