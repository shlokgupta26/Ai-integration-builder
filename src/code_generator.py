"""AI-powered 6-module read-only connector generator using the google-genai SDK."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.schemas import APISpecification, CodeModule, GeneratedIntegrationBundle
from src.spec_extractor import FORBIDDEN_CALENDLY_PATHS

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = PROJECT_ROOT / ".cache"
PLACEHOLDER_KEY = "your_google_ai_studio_api_key_here"
DEFAULT_CODEGEN_MODEL = "gemini-3.8-flash"
DEFAULT_FALLBACK_MODEL = "gemini-3.5-flash-lite"

MODULE_KEYS = (
    "api_client",
    "auth_setup",
    "user_usage_retrieval",
    "error_handling",
    "pagination",
    "logging_module",
)


def _get_codegen_models() -> tuple[str, str]:
    load_dotenv()
    primary = (
        os.getenv("GEMINI_CODEGEN_MODEL", DEFAULT_CODEGEN_MODEL).strip()
        or DEFAULT_CODEGEN_MODEL
    )
    fallback = (
        os.getenv("GEMINI_EXTRACTION_MODEL", DEFAULT_FALLBACK_MODEL).strip()
        or DEFAULT_FALLBACK_MODEL
    )
    return primary, fallback


def _get_gemini_client(client: Optional[Any] = None) -> Any:
    if client is not None:
        return client
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == PLACEHOLDER_KEY:
        raise ValueError(
            "GEMINI_API_KEY is missing or still set to the placeholder value. "
            "Set a valid key in .env before running code generation."
        )
    return genai.Client(api_key=api_key)


def _is_quota_or_rate_limit_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code == 429:
        return True
    msg = str(exc).lower()
    return (
        "429" in msg
        or "resource_exhausted" in msg
        or "quota" in msg
        or "rate limit" in msg
    )


def _cache_path(
    spec: APISpecification,
    selected_endpoint_ids: list[str],
    primary_model: str,
) -> Path:
    payload = json.dumps(
        {
            "spec": spec.model_dump(),
            "selected_endpoint_ids": sorted(selected_endpoint_ids),
            "primary_model": primary_model,
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return CACHE_DIR / f"code_{digest[:16]}.json"


def _resolve_selected_endpoints(
    spec: APISpecification,
    selected_endpoint_ids: Optional[list[str]],
) -> list[str]:
    endpoint_map = {ep.id: ep for ep in spec.endpoints}
    chosen_ids = list(endpoint_map.keys()) if selected_endpoint_ids is None else list(selected_endpoint_ids)
    if not chosen_ids:
        raise ValueError("At least one endpoint must be selected for code generation.")

    is_calendly = "calendly" in spec.app_name.lower() or "calendly.com" in spec.base_url.lower()
    for ep_id in chosen_ids:
        if ep_id not in endpoint_map:
            raise ValueError(f"Selected endpoint ID not found in spec: {ep_id}")
        ep = endpoint_map[ep_id]
        if ep.method.upper() != "GET":
            raise ValueError(f"Only read-only GET endpoints are allowed; got {ep.method} {ep.path}.")
        if is_calendly and (ep.path.rstrip("/") or "/") in FORBIDDEN_CALENDLY_PATHS:
            raise ValueError(f"Forbidden/undocumented Calendly endpoint selected: {ep.path}")

    return chosen_ids


def _build_codegen_prompt(
    spec: APISpecification,
    selected_endpoint_ids: list[str],
    model_label: str,
) -> str:
    selected_endpoints = [
        ep.model_dump() for ep in spec.endpoints if ep.id in set(selected_endpoint_ids)
    ]
    forbidden_list = ", ".join(sorted(FORBIDDEN_CALENDLY_PATHS))
    return (
        "You are a senior Python integration engineer generating a safe, read-only, "
        "6-module SaaS connector bundle.\n"
        f"Application: {spec.app_name} ({spec.api_version})\n"
        f"Base URL: {spec.base_url}\n"
        f"Model label to record in model_used: {model_label}\n"
        f"Selected endpoints (JSON):\n{json.dumps(selected_endpoints, indent=2)}\n\n"
        f"Pagination metadata:\n{json.dumps({'type': spec.pagination_type, 'params': spec.pagination_params}, indent=2)}\n"
        f"Rate limits: {spec.rate_limit_summary}\n"
        f"Rate limit headers: {spec.rate_limit_headers}\n"
        f"Error codes: {json.dumps(spec.error_codes, indent=2)}\n"
        f"Usage proxy notes: {spec.usage_proxy_notes}\n\n"
        "STRICT SECURITY RULES (MUST OBEY):\n"
        "- Generated Python modules MUST ONLY import from Python standard library "
        "(os, time, logging, re, typing, datetime, urllib.parse) and requests.\n"
        "- NEVER import subprocess, sys, shutil, socket, pickle, ctypes, importlib, or builtins.\n"
        "- NEVER call eval, exec, compile, __import__, os.system, os.popen, or open().\n"
        "- NEVER hardcode API keys, tokens, or secrets.\n"
        "- Strictly HTTP GET requests only. NEVER use POST, PUT, PATCH, or DELETE.\n"
        f"- NEVER reference undocumented endpoints: {forbidden_list}.\n\n"
        "REQUIRED 6 MODULES (key must match the field name exactly):\n"
        "1. api_client: Base CalendlyAPIClient class accepting base_url: str = 'https://api.calendly.com', "
        "optional session (requests.Session), and optional sleep_fn so the mock sandbox can intercept calls "
        "and run backoff instantaneously without internet access. Strictly GET requests only. "
        "CRITICAL: api_client.get() MUST wrap self.session.get(...) and status checking inside "
        "execute_with_backoff(..., max_retries=3, sleep_fn=self.sleep_fn) from error_handling so HTTP 429 "
        "and 5xx responses actually retry in a bounded loop instead of failing on the first attempt.\n"
        "2. auth_setup: Reads token ONLY from os.getenv('CALENDLY_ACCESS_TOKEN'), builds Bearer "
        "Authorization headers, raises AuthenticationError if missing, and includes mask_token(token).\n"
        "3. user_usage_retrieval: Define fetch_users_and_usage(client) returning a dict with keys "
        "'users' (list) and 'usage_summary' (list or dict). Call GET /users/me -> GET /organization_memberships -> "
        "GET /scheduled_events (and GET /event_types if selected), joining them to compute per-user "
        "derived usage proxy metrics (scheduled_events_count, latest_event_start_time). "
        "Gracefully handle 403 if Enterprise /activity_log_entries is selected.\n"
        "4. error_handling: Custom exceptions (AuthenticationError, PermissionDeniedError, "
        "RateLimitError, APIRequestError), status-code mapping (400, 401, 403, 404, 429, 500), "
        "and execute_with_backoff(operation, max_retries=3, base_delay=1.0, sleep_fn=None) that retries "
        "ONLY RateLimitError (429, respecting Retry-After / X-RateLimit-Reset headers) and 5xx APIRequestError "
        "with bounded exponential backoff using the injectable sleep_fn. NEVER retry 401, 403, or 404.\n"
        "5. pagination: Cursor pagination helper following pagination.next_page_token via page_token "
        "param until None, with a defensive max_pages guard (default 50).\n"
        "6. logging_module: Structured Python logging setup with a custom logging.Filter that redacts "
        "any 'Bearer ...' token or secret value as '***REDACTED***'.\n\n"
        "Each module must include a concise, non-technical plain_english_summary suitable for an MBA product demo.\n"
        "Include 'requests' in dependencies.\n"
    )


def _generate_with_fallback(
    genai_client: Any,
    prompt: str,
    response_schema: type[Any],
    primary_model: str,
    fallback_model: str,
    temperature: float = 0.1,
    timeout_ms: int = 120_000,
) -> tuple[str, str]:
    """Call primary model and automatically fall back on 429/RESOURCE_EXHAUSTED errors."""
    cfg = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=response_schema,
        temperature=temperature,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )
    try:
        response = genai_client.models.generate_content(
            model=primary_model,
            contents=prompt,
            config=cfg,
        )
        return response.text, primary_model
    except Exception as exc:
        if fallback_model != primary_model and _is_quota_or_rate_limit_error(exc):
            response = genai_client.models.generate_content(
                model=fallback_model,
                contents=prompt,
                config=cfg,
            )
            return response.text, fallback_model
        raise


def generate_integration_bundle(
    spec: APISpecification,
    selected_endpoint_ids: Optional[list[str]] = None,
    use_cache: bool = True,
    client: Optional[Any] = None,
) -> GeneratedIntegrationBundle:
    """Generate a 6-module read-only Python connector bundle from an APISpecification."""
    chosen_ids = _resolve_selected_endpoints(spec, selected_endpoint_ids)
    primary_model, fallback_model = _get_codegen_models()

    cache_file = _cache_path(spec, chosen_ids, primary_model)
    if use_cache and cache_file.exists():
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        return GeneratedIntegrationBundle.model_validate(cached)

    genai_client = _get_gemini_client(client)
    prompt = _build_codegen_prompt(spec, chosen_ids, primary_model)
    raw_json, model_used = _generate_with_fallback(
        genai_client=genai_client,
        prompt=prompt,
        response_schema=GeneratedIntegrationBundle,
        primary_model=primary_model,
        fallback_model=fallback_model,
    )

    bundle = GeneratedIntegrationBundle.model_validate_json(raw_json)
    bundle = bundle.model_copy(
        update={
            "app_name": spec.app_name,
            "model_used": model_used,
            "selected_endpoint_ids": chosen_ids,
        }
    )

    if use_cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")

    return bundle


def regenerate_failed_component(
    spec: APISpecification,
    current_bundle: GeneratedIntegrationBundle,
    failed_module_key: str,
    error_details: str,
    client: Optional[Any] = None,
) -> GeneratedIntegrationBundle:
    """Regenerate a single failing module while keeping the other 5 modules unchanged."""
    if failed_module_key not in MODULE_KEYS:
        raise ValueError(
            f"Unknown module key {failed_module_key!r}. Must be one of: {', '.join(MODULE_KEYS)}."
        )

    existing_module: CodeModule = getattr(current_bundle, failed_module_key)
    primary_model, fallback_model = _get_codegen_models()
    genai_client = _get_gemini_client(client)
    forbidden_list = ", ".join(sorted(FORBIDDEN_CALENDLY_PATHS))

    prompt = (
        f"You are repairing a single failing Python module ({failed_module_key}) "
        f"for the {spec.app_name} ({spec.api_version}) read-only integration.\n\n"
        f"Current module title: {existing_module.title}\n"
        f"Current module code:\n```python\n{existing_module.code}\n```\n\n"
        f"Validation or sandbox error to fix:\n{error_details}\n\n"
        "STRICT SECURITY RULES:\n"
        "- ONLY import from stdlib (os, time, logging, re, typing, datetime, urllib.parse) and requests.\n"
        "- NEVER import subprocess, sys, shutil, socket, pickle, ctypes, importlib, or builtins.\n"
        "- NEVER call eval, exec, compile, __import__, os.system, os.popen, or open().\n"
        "- NEVER hardcode secrets. Use HTTP GET only.\n"
        f"- NEVER reference undocumented endpoints: {forbidden_list}.\n"
        f"- Keep key={failed_module_key!r} and return a corrected CodeModule JSON object.\n"
    )

    # Use the fast extraction model first for single-module repairs to avoid long hangs.
    raw_json, model_used = _generate_with_fallback(
        genai_client=genai_client,
        prompt=prompt,
        response_schema=CodeModule,
        primary_model=fallback_model,
        fallback_model=primary_model,
        timeout_ms=60_000,
    )

    patched = CodeModule.model_validate_json(raw_json).model_copy(
        update={"key": failed_module_key}
    )
    return current_bundle.model_copy(
        update={
            failed_module_key: patched,
            "model_used": model_used,
        }
    )
