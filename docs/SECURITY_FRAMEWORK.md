# Security Framework

This prototype treats **both external API documentation and AI-generated Python code as untrusted inputs**. Security is enforced deterministically across **4 defence-in-depth layers comprising 16 controls**.

---

## 1. The 16 Security Controls (4 Layers)

### Layer 1: Ingestion Hygiene & Least Privilege
| # | Control | Enforcement Location | Detail |
|---|---|---|---|
| 1 | **HTTPS-Only & SSRF Blocking** | `src/doc_processor.py` | Rejects non-HTTPS schemes, `localhost`, `.local`/`.internal`, and private/loopback/link-local IPs via `ipaddress`. |
| 2 | **HTML Script/Style Stripping** | `src/doc_processor.py` | Strips `<script>` and `<style>` blocks prior to analysis. |
| 3 | **Prompt-Injection Neutralization** | `src/doc_processor.py` | Detects phrases (`ignore previous instructions`, `system prompt`, `exfiltrate`, `send api key to`, `override rules`, `subprocess`, `eval(`, `exec(`, `os.system(`), warns the user, and redacts offending lines. |
| 4 | **Untrusted Delimiter Isolation** | `src/spec_extractor.py` | Wraps sanitized docs in `<untrusted_api_documentation>...</untrusted_api_documentation>` and enforces structured JSON output. |
| 5 | **Read-Only Scope & Endpoint Grounding** | `src/spec_extractor.py`, `src/code_generator.py` | Permits only `GET` operations and rejects hallucinated Calendly endpoints (`/users`, `/usage`, `/analytics`, `/billing`, `/seats`, `/licenses`). |

### Layer 2: Static AST Verification Gate (Zero Execution)
| # | Control | Enforcement Location | Detail |
|---|---|---|---|
| 6 | **Python Syntax Verification** | `src/code_validator.py` (`syntax_check`) | Parses every module with `ast.parse()`; blocks with exact module name and line number on error. |
| 7 | **Required 6-Module Completeness** | `src/code_validator.py` (`required_components_check`) | Verifies all 6 canonical modules exist and contain executable Python statements. |
| 8 | **Unsafe Import & Call Blocking** | `src/code_validator.py` (`unsafe_patterns_check`) | Blocks `subprocess`, `sys`, `shutil`, `socket`, `pickle`, `ctypes`, `importlib`, `http.client`, `urllib.request`, `pathlib`, `tempfile`, `eval`, `exec`, `compile`, `open`, `os.system`, `os.popen`, and dunder escapes. |
| 9 | **Read-Only HTTP Enforcement** | `src/code_validator.py` (`read_only_check`) | Blocks `.post()`, `.put()`, `.patch()`, `.delete()`, and mutating `.request(method=...)` verbs. |
| 10 | **Secret Hygiene Scanning** | `src/code_validator.py` (`secret_hygiene_check`) | Regex + AST scan for hardcoded JWTs, Bearer tokens, `AIza...`, `sk-...`, and long literal secret assignments; verifies `auth_setup` uses `os.getenv` / `os.environ.get`. |
| 11 | **Dependency & Import Allowlist** | `src/code_validator.py` (`dependency_allowlist_check`) | Restricts imports and declared dependencies strictly to vetted stdlib modules, `requests`, and sibling bundle modules. |
| 12 | **Endpoint & Exfiltration Domain Check** | `src/code_validator.py` (`endpoint_and_domain_check`) | Ensures every URL hostname belongs to `spec.allowed_domains` and flags undocumented/forbidden API paths. |

### Layer 3: Isolated Mock Sandbox Execution
| # | Control | Enforcement Location | Detail |
|---|---|---|---|
| 13 | **Hard Validation Gate** | `src/sandbox_runner.py` | Refuses to execute unless `validation_report.passed` is `True`. |
| 14 | **Restricted Namespace & Zero Network** | `src/sandbox_runner.py` | Pure-Python `__builtins__` (no `open`, `eval`, `exec`, real `os`, real `requests`), read-only `MockOS`, instant `MockTime`, and in-memory `MockCalendlySession`. |
| 15 | **Log Capture & Secret Redaction Check** | `src/sandbox_runner.py` | Captures all emitted logs in memory and fails the `401` scenario if the raw mock secret ever appears unmasked. |

### Layer 4: Production Governance & Rollback
| # | Control | Enforcement Location | Detail |
|---|---|---|---|
| 16 | **Human Approval, Vault Hashing & Rollback** | `src/deployment_manager.py`, `app.py` | Requires passing static + sandbox gates, non-empty credential input, and dual human confirmation checkboxes; discards raw secret after hashing to `vault://cloudeagle/calendly/<hash>` (`****XXXX`); records immutable `AuditEntry` trail; supports instant rollback. |

---

## 2. Sandbox vs. Production Comparison

| Dimension | Mock Sandbox (`[SIMULATED]`) | Target Production Architecture (Future Pilot) |
|---|---|---|
| **Network Access** | Zero outbound network (`MockCalendlySession` only) | Egress allowlist restricted to `api.calendly.com` / `auth.calendly.com` |
| **Runtime Isolation** | Restricted in-process pure-Python `__builtins__` | Ephemeral container / microVM (e.g., gVisor / Firecracker) |
| **Credentials** | Synthetic `mock_secret_calendly_token_999` via `MockOS` | Enterprise KMS / Secrets Manager (`vault://...`) with OAuth 2.0 PKCE rotation |
| **HTTP Verbs** | Strictly `GET` (sandbox raises `PermissionError` on non-`GET`) | Least-privilege `:read` OAuth scopes + WAF/proxy method enforcement |
| **Data Exposure** | Synthetic fixture users & events | Encrypted tenant data with PII minimization & retention policies |
| **Deployment State** | `Deployed [SIMULATED]` / `Rolled Back [SIMULATED]` | Versioned Kubernetes/worker rollout with automated health rollback |

---

## 3. Three-Tier Fallback Strategy for SaaS Apps Without Vendor Sandboxes
Many long-tail SaaS vendors do not offer free sandbox environments. CloudEagle handles those apps progressively:

1. **Tier 1 — Deterministic Mock / Contract Testing *(Implemented in MVP)*:** Generate a strict Pydantic `APISpecification` from vendor docs/OpenAPI and run all 5 resilience tests (`200`, pagination, `401`, `429`, `500`) against in-memory mock fixtures with zero live traffic.
2. **Tier 2 — Record-and-Replay Schema Validation *(Roadmap)*:** With customer opt-in, capture one anonymized, secret-scrubbed read-only response sample per endpoint and replay it locally inside the sandbox to catch subtle schema drift or nested pagination quirks.
3. **Tier 3 — Restricted Read-Only Canary Probe *(Roadmap)*:** Execute a single low-rate, human-approved `GET` call (e.g., `/users/me`, `count=1`) using a dedicated read-only service token behind an egress proxy before enabling scheduled full-org syncs.
