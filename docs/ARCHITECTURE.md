# Technical Architecture

The CloudEagle AI-Generated Integration Builder separates **untrusted AI generation** from **deterministic security validation**, **isolated sandbox execution**, and **human-governed deployment**.

---

## 1. Zero-Trust Pipeline Flowchart

```mermaid
flowchart LR
    subgraph L0["Input Layer"]
        U["User Input (URL / Paste / Preset)"]
    end

    subgraph L1["Layer 1: Untrusted AI Intelligence"]
        DP["doc_processor.py<br/>(SSRF + Injection Filter)"]
        SE["spec_extractor.py<br/>(Gemini Structured JSON)"]
        CG["code_generator.py<br/>(6-Module Bundle Gen)"]
    end

    subgraph ZT["Zero-Trust Security Boundary"]
        CV["code_validator.py<br/>(7-Check AST Gate)"]
        SB["sandbox_runner.py<br/>(Zero-Network Mock Sandbox)"]
    end

    subgraph L3["Layer 3: Governance & UI"]
        DM["deployment_manager.py<br/>(Human Gate + Vault Ref + Audit)"]
        DEPLOY["Deployed [SIMULATED]<br/>/ Rolled Back [SIMULATED]"]
    end

    U --> DP --> SE --> CG
    CG -->|"Untrusted Text/JSON Only"| CV
    CV -->|"PASS (7/7 Critical)"| SB
    CV -->|"FAIL (Blocked)"| CG
    SB -->|"PASS (5/5 Scenarios)"| DM
    SB -->|"FAIL (Hinted Repair)"| CG
    DM -->|"Explicit Human Sign-Off"| DEPLOY
```

---

## 2. Core Components (8 Modules)

| # | Module | Responsibility | Key Safeguards / Interfaces |
|---|---|---|---|
| 1 | [`src/schemas.py`](../src/schemas.py) | Unified Pydantic v2 contracts (`IngestedDocumentation`, `APISpecification`, `GeneratedIntegrationBundle`, `ValidationReport`, `SandboxReport`, `AuditEntry`). | Strong typing shared across UI, AI, validator, sandbox, and tests. |
| 2 | [`src/doc_processor.py`](../src/doc_processor.py) | Safe documentation ingestion across `url`, `pasted_text`, and `verified_preset`. | HTTPS-only SSRF validation (`ipaddress`), `<script>`/`<style>` stripping, prompt-injection redaction, `25,000` char cap, Calendly `llms.txt` fallback. |
| 3 | [`src/spec_extractor.py`](../src/spec_extractor.py) | AI API blueprint extraction via `google-genai` structured output (`_GeminiAPISpecification` wire schema avoiding `additionalProperties`, mapped back to `APISpecification`). | Wraps docs in `<untrusted_api_documentation>` delimiters; SHA-256 cache (`.cache/spec_*.json`); rejects non-`GET` & forbidden Calendly paths; provides offline `spec_from_verified_calendly()`. |
| 4 | [`src/code_generator.py`](../src/code_generator.py) | Generates the 6-module connector (`api_client`, `auth_setup`, `user_usage_retrieval`, `error_handling`, `pagination`, `logging_module`) and handles targeted single-module repair. | Explicit retry-loop contract (`execute_with_backoff`), strict import allowlist prompt, `.cache/code_*.json`, `120s`/`60s` timeouts, automatic `429`/`RESOURCE_EXHAUSTED` fallback. |
| 5 | [`src/code_validator.py`](../src/code_validator.py) | Pure static AST + regex verification gate (no AI calls, no `exec()`). | Runs 7 critical checks: syntax, required components, unsafe patterns, read-only `GET`, secret hygiene, dependency/import allowlist, endpoint & allowed domain check. |
| 6 | [`src/sandbox_runner.py`](../src/sandbox_runner.py) | Zero-network in-memory mock sandbox plus verified offline `build_reference_calendly_bundle()`. | Hard gate on `validation_report.passed`, restricted `__builtins__`, `_safe_import`, `MockOS`, instant `MockTime`, `MockCalendlySession` (5 modes), log capture & secret-leak check. |
| 7 | [`src/deployment_manager.py`](../src/deployment_manager.py) | Enforces approval gates, vault-reference hashing, simulated deployment, rollback, and immutable audit log. | Blocks deploy unless validation + sandbox + human confirmation pass; converts raw credentials into `vault://cloudeagle/calendly/<hash>` and `****XXXX`; never logs raw secrets. |
| 8 | [`app.py`](../app.py) | 6-screen Enterprise Streamlit UI themed via `.streamlit/config.toml`. | Persistent sidebar, prerequisite locks, 5-step wizard stepper, Live vs. Offline mode toggle, in-memory `.zip` export, Demo Security Gate toggle, and dynamic dashboard status. |

---

## 3. Generated Connector Contract (6 Modules)
Every generated bundle exposes a predictable modular architecture:
1. **`api_client.py`** — `CalendlyAPIClient(base_url, session=None, sleep_fn=None)` wrapping `GET` requests in `execute_with_backoff(...)`.
2. **`auth_setup.py`** — Reads `CALENDLY_ACCESS_TOKEN` exclusively from `os.getenv`, builds Bearer headers, and provides `mask_token()`.
3. **`user_usage_retrieval.py`** — `fetch_users_and_usage(client)` orchestrates `/users/me` → `/organization_memberships` → `/scheduled_events` → `/event_types` (gracefully handling `403` on Enterprise `/activity_log_entries`).
4. **`error_handling.py`** — Typed exceptions (`AuthenticationError`, `PermissionDeniedError`, `RateLimitError`, `APIRequestError`), HTTP status mapping, and bounded `execute_with_backoff(...)` respecting `Retry-After` / `X-RateLimit-Reset`.
5. **`pagination.py`** — Cursor loop following `pagination.next_page_token` via `page_token` with a defensive `max_pages=50` guard.
6. **`logging_module.py`** — Structured logging with `SecretRedactingFilter` masking `Bearer ...` tokens and raw secrets as `***REDACTED***`.

---

## 4. AI Model Selection Rationale

Configuration is loaded dynamically from `.env` (via `python-dotenv`), matching [`.env.example`](../.env.example):

| Workload | Env Variable | Default Model | Rationale |
|---|---|---|---|
| **Structured Spec Extraction** | `GEMINI_EXTRACTION_MODEL` | `gemini-3.5-flash-lite` | Fast, low-latency, cost-efficient structured JSON parsing where grounding constraints and Pydantic validation keep output tightly bounded. |
| **6-Module Code Generation** | `GEMINI_CODEGEN_MODEL` | `gemini-3.8-flash` | Higher reasoning capacity for coherent multi-module Python code synthesis adhering to strict AST/security contracts; automatically falls back to `GEMINI_EXTRACTION_MODEL` on `429` / `RESOURCE_EXHAUSTED`. |
| **Single-Module Repair** | `GEMINI_EXTRACTION_MODEL` *(first)* | `gemini-3.5-flash-lite` | Prioritizes rapid turnaround (`60s` timeout) when fixing a single targeted module after AST or sandbox feedback, falling back to `GEMINI_CODEGEN_MODEL` if needed. |

> **Compatibility Note:** Legacy `gemini-2.5-flash` and `gemini-2.5-pro` IDs returned `404 NOT_FOUND` for new Google AI Studio accounts during setup, so defaults were updated to the verified working `3.5-flash-lite` and `3.8-flash` models. Because Gemini Developer API structured output rejects JSON Schema `additionalProperties`, `spec_extractor.py` uses an internal `_KeyValuePair` wire schema and maps back cleanly to `APISpecification`'s `dict[str, str]` fields.
