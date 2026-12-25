# Test Cases & Verification Results

This document maps automated unit/smoke tests and live browser QA verification across all **12 required test categories**.

---

## 1. Automated Test Suite Summary (`pytest -v`)

Total collected tests across `tests/`: **42**
- **`tests/test_app_smoke.py`** — 1 test (Streamlit `AppTest` startup & Dashboard render)
- **`tests/test_intelligence.py`** — 24 tests (23 offline + 1 optional live Gemini smoke test guarded by `RUN_LIVE_GEMINI_TESTS=1`)
- **`tests/test_security_and_sandbox.py`** — 17 tests (7 AST checks, sandbox gate, 5 sandbox scenarios, deployment & rollback)

Default offline run (`.\.venv\Scripts\pytest.exe -v`): **`41 passed, 1 skipped`** (see latest run below).  
Optional live run (`$env:RUN_LIVE_GEMINI_TESTS="1"; .\.venv\Scripts\pytest.exe tests/test_intelligence.py -v`): **`24 passed`** (verified after adding `_GeminiAPISpecification` to avoid Gemini Developer API `additionalProperties` rejection).

---

## 2. Coverage Matrix Across All 12 Categories

| # | Category | Automated Test(s) / QA Check | Result |
|---|---|---|---|
| 1 | **Valid documentation input** | `test_validate_doc_url_accepts_valid_https`, `test_ingest_documentation_verified_preset`, `test_ingest_documentation_pasted_text`, Browser QA Check 1 & 2 | **PASS** |
| 2 | **Invalid doc input, SSRF & prompt injection** | `test_validate_doc_url_rejects_invalid_and_ssrf_targets` (8 cases: `http://`, `ftp://`, `localhost`, `127.0.0.1`, `[::1]`, `10.0.0.5`, `169.254.169.254`, empty), `test_sanitize_documentation_text_strips_scripts_and_neutralizes_injections`, `test_sanitize_documentation_text_truncates_safely`, `test_ingest_documentation_rejects_unknown_mode`, Browser QA Check 1 | **PASS** |
| 3 | **Missing authentication** | `test_deployment_manager_blocks_failed_gates_and_unconfirmed_deploy` (empty/unconfirmed gates), `secret_hygiene_check` requires `os.getenv` / `os.environ.get` in `auth_setup`, `auth_setup` raises `AuthenticationError` when `CALENDLY_ACCESS_TOKEN` is missing | **PASS** |
| 4 | **Incorrect credentials (`401`)** | `test_reference_bundle_passes_all_5_sandbox_scenarios` (`auth_error_401_handling`: raises `AuthenticationError`, `<= 2` attempts, zero unmasked secret in logs), Browser QA Check 5 & 7 | **PASS** |
| 5 | **Missing / hallucinated API endpoints** | `test_spec_from_verified_calendly`, `test_extract_api_spec_rejects_hallucinated_calendly_endpoint` (`/users`), `test_hallucinated_endpoint_and_exfil_url_fail_endpoint_and_domain_check` (`/billing`), Browser QA Check 4 (`/usage`) | **PASS** |
| 6 | **Invalid / malformed API responses (`500`)** | `test_reference_bundle_passes_all_5_sandbox_scenarios` (`server_error_500_resilience`: requires `2–4` bounded retry attempts and clean `APIRequestError`; reference bundle stops at `3` attempts), Browser QA Check 7 | **PASS** |
| 7 | **Pagination handling & termination** | `test_reference_bundle_passes_all_5_sandbox_scenarios` (`cursor_pagination`: follows `next_page_token` across 2 pages and collects all 3 unique users cleanly), Browser QA Check 5 & 7 | **PASS** |
| 8 | **Rate-limit errors (`429`)** | `test_reference_bundle_passes_all_5_sandbox_scenarios` (`rate_limit_429_backoff`: invokes `sleep_fn` from `Retry-After` and succeeds on retry), Browser QA Check 7 | **PASS** |
| 9 | **Code generation & fallback resilience** | `test_generate_integration_bundle_mocked_cached_and_ordered`, `test_generate_integration_bundle_falls_back_on_429`, `test_regenerate_failed_component_patches_only_target_module`, `test_ingest_documentation_calendly_url_falls_back_on_fetch_error`, `test_ingest_documentation_other_url_raises_on_failure` | **PASS** |
| 10 | **Syntax errors** | `test_syntax_error_fails_syntax_check_with_line_info` (reports module key `pagination` and `line 1`), `test_empty_module_fails_required_components_check` | **PASS** |
| 11 | **Security vulnerabilities** | `test_dangerous_patterns_fail_unsafe_patterns_check` (`subprocess`, `os.system`, `eval`, `open`), `test_mutating_http_call_fails_read_only_check` (`session.delete`, `requests.post`), `test_hardcoded_secret_fails_secret_hygiene_check` (Bearer token, JWT), `test_unapproved_dependency_fails_dependency_allowlist_check` (`evilpkg`), `test_hallucinated_endpoint_and_exfil_url_fail_endpoint_and_domain_check` (`https://evil-attacker.com/steal`), `test_sandbox_refuses_to_run_when_validation_failed` | **PASS** |
| 12 | **End-to-end sandbox, deploy & rollback** | `test_reference_bundle_passes_all_7_static_checks`, `test_reference_bundle_passes_all_5_sandbox_scenarios`, `test_deployment_manager_deploy_masks_secret_and_rolls_back`, `test_app_starts_cleanly_and_renders_dashboard_title`, Browser QA Check 6 & 7 | **PASS** |

---

## 3. Notable QA Discovery: How the Mock Sandbox Caught a Live-AI Retry Bug

During live end-to-end browser QA against `http://localhost:8501`:
1. **Discovery:** Initial live Gemini-generated code (`gemini-3.8-flash`) passed **7/7 static AST checks**, **valid retrieval**, **2-page cursor pagination**, and **`401` secret hygiene**, **but failed `429 Rate Limit Backoff & Retry`** in the Mock Sandbox: `error_handling.py` slept once and raised `RateLimitError`, while `api_client.py`'s `get()` lacked a retry loop. Additionally, single-module repair targeting `error_handling` hung >3 minutes on `gemini-3.8-flash`, and the `500` check previously allowed passing on just `1` attempt.
2. **Hardening Applied:**
   - Strengthened the prompt in `src/code_generator.py` to require `api_client.get()` to wrap `self.session.get(...)` inside `execute_with_backoff(..., max_retries=3, sleep_fn=self.sleep_fn)` and never retry `401`/`403`/`404`.
   - Tightened `server_error_500_resilience` in `src/sandbox_runner.py` to enforce `2 <= attempt_count <= 4` and pointed `attempt_count <= 1` retry hints to `api_client`.
   - Added explicit `types.HttpOptions(timeout=...)` (`120s` full codegen, `60s` single-module repair) and switched `regenerate_failed_component` to try fast `gemini-3.5-flash-lite` first.
   - Fixed a minor redaction regex quirk in the reference `logging_module` so `(Bearer ***REDACTED***)` preserves its closing parenthesis.
3. **Outcome & Transparency:** On re-verification, `gemini-3.8-flash` experienced transient upstream `504 DEADLINE_EXCEEDED` and `503 UNAVAILABLE` responses; our new timeout caught both cleanly and pointed the presenter to **Offline Demo Mode**, which passed **7/7 AST** and **5/5 Sandbox** checks (including `3` bounded attempts on `500` and exact `(Bearer ***REDACTED***)` log redaction). Re-running Screen 3 → Screen 5 in Live Mode once `gemini-3.8-flash` recovers will confirm the updated retry prompt on live output.

---

## 4. Exact Offline `pytest -v` Output

Verified at the end of Tasks A & B via `.\.venv\Scripts\pytest.exe -v` (**`41 passed, 1 skipped`** — see latest command output in chat).
