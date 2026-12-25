# Project Engineering Rules

These strict engineering rules MUST be followed across all tasks, modules, generated outputs, and tests in this repository (`CloudEagle AI-Generated Integration Builder`).

## 1. Secrets & Configuration
- **Never hardcode API keys, tokens, or secrets** anywhere in source code, specs, tests, logs, or documentation.
- Always load sensitive values and model configuration from environment variables via `python-dotenv` (see `.env.example` for required keys).
- Never commit `.env` or real credentials to version control.

## 2. Sandboxed Handling of AI-Generated Code
- **Never execute raw AI-generated code directly with host OS permissions.**
- All AI-generated integration code MUST pass **Python AST static security validation** before any execution is attempted.
- Validated code may run **only** against isolated, mocked HTTP responses inside the sandbox—never against live production APIs or unrestricted host resources.

## 3. Read-Only MVP Scope
- Enforce **read-only (`GET`) operations only** for all MVP integrations.
- Reject or forbid mutating HTTP methods (`POST`, `PUT`, `PATCH`, `DELETE`) in generated connectors and sandbox execution paths.

## 4. Strict API Specification Grounding (Calendly API v2)
- **Never invent, guess, or assume undocumented Calendly endpoints.**
- Only use endpoints explicitly verified in `specs/calendly_v2_spec.json`.
- Explicitly forbidden / hallucinated Calendly endpoints include (non-exhaustive):
  - `/users` (collection endpoint; only `/users/me` exists)
  - `/usage`
  - `/analytics`
  - `/billing`
  - `/seats`
  - `/licenses`

## 5. Structured AI Outputs
- All AI API specification extractions MUST use **structured JSON output** enforced via **Pydantic schemas** through the `google-genai` SDK.
- Do not rely on unvalidated free-form text parsing for extracted specs or metadata.

## 6. Simulation Transparency
- Clearly label every simulated deployment, connector preview, or mock sandbox execution output with **`[SIMULATED]`**.
- Never present mocked or simulated results as live production data or live deployments.

## 7. Repository Architecture & Testing
- Keep application modules cleanly separated by responsibility inside `src/`.
- Write automated unit tests covering validation, parsing, spec guardrails, and sandbox behavior inside `tests/`.
- Keep API reference specifications under `specs/` and documentation under `docs/`.
