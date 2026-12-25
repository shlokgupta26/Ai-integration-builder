"""Isolated zero-network mock HTTP sandbox runner for validated integration bundles."""

from __future__ import annotations

import builtins
import collections
import dataclasses
import datetime
import enum
import functools
import json
import logging
import math
import re
import time
import types
import typing
import urllib.parse
from typing import Any, Callable, Optional
from urllib.parse import urlparse

from src.schemas import (
    APISpecification,
    CodeModule,
    GeneratedIntegrationBundle,
    SandboxReport,
    SandboxTestCaseResult,
    ValidationReport,
)

MOCK_SECRET_TOKEN = "mock_secret_calendly_token_999"

_ALLOWED_PURE_BUILTINS = {
    "abs": builtins.abs,
    "all": builtins.all,
    "any": builtins.any,
    "bool": builtins.bool,
    "callable": builtins.callable,
    "classmethod": builtins.classmethod,
    "dict": builtins.dict,
    "enumerate": builtins.enumerate,
    "Exception": builtins.Exception,
    "float": builtins.float,
    "hasattr": builtins.hasattr,
    "int": builtins.int,
    "isinstance": builtins.isinstance,
    "issubclass": builtins.issubclass,
    "len": builtins.len,
    "list": builtins.list,
    "max": builtins.max,
    "min": builtins.min,
    "next": builtins.next,
    "object": builtins.object,
    "print": builtins.print,
    "property": builtins.property,
    "range": builtins.range,
    "repr": builtins.repr,
    "reversed": builtins.reversed,
    "round": builtins.round,
    "set": builtins.set,
    "slice": builtins.slice,
    "sorted": builtins.sorted,
    "staticmethod": builtins.staticmethod,
    "str": builtins.str,
    "sum": builtins.sum,
    "super": builtins.super,
    "tuple": builtins.tuple,
    "type": builtins.type,
    "zip": builtins.zip,
    "ValueError": builtins.ValueError,
    "TypeError": builtins.TypeError,
    "KeyError": builtins.KeyError,
    "RuntimeError": builtins.RuntimeError,
    "AttributeError": builtins.AttributeError,
    "StopIteration": builtins.StopIteration,
    "NotImplementedError": builtins.NotImplementedError,
    "__build_class__": builtins.__build_class__,
}

_VETTED_STDLIB_MAP: dict[str, Any] = {
    "re": re,
    "typing": typing,
    "datetime": datetime,
    "json": json,
    "math": math,
    "dataclasses": dataclasses,
    "functools": functools,
    "collections": collections,
    "enum": enum,
    "logging": logging,
    "urllib": urllib,
    "urllib.parse": urllib.parse,
}

_LOAD_ORDER = (
    "logging_module",
    "error_handling",
    "auth_setup",
    "pagination",
    "api_client",
    "user_usage_retrieval",
)


class MockResponse:
    """In-memory stand-in for requests.Response."""

    def __init__(
        self,
        status_code: int,
        payload: dict[str, Any],
        headers: Optional[dict[str, str]] = None,
        url: str = "",
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        self.url = url
        self.text = json.dumps(payload)

    def json(self) -> dict[str, Any]:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text}")


class MockRequestException(Exception):
    """In-memory stand-in for requests.RequestException."""


class MockCalendlySession:
    """Deterministic zero-network mock of Calendly API v2 endpoints."""

    def __init__(self, mode: str = "happy_path") -> None:
        self.mode = mode
        self.attempt_count = 0
        self.requests_log: list[dict[str, Any]] = []
        self._rate_limit_triggered = False

    def get(
        self,
        url: str,
        params: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> MockResponse:
        del timeout
        self.attempt_count += 1
        params = params or {}
        headers = headers or {}
        path = urlparse(url).path.rstrip("/") or "/"

        response = self._route(path, params, url)
        self.requests_log.append(
            {
                "method": "GET",
                "url": url,
                "path": path,
                "params": dict(params),
                "has_bearer_auth": str(headers.get("Authorization", "")).startswith("Bearer "),
                "status_code": response.status_code,
            }
        )
        return response

    def request(
        self,
        method: str,
        url: str,
        params: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> MockResponse:
        if method.upper() != "GET":
            raise PermissionError(f"Sandbox blocks non-GET method: {method}")
        return self.get(url, params=params, headers=headers, timeout=timeout)

    def _route(self, path: str, params: dict[str, Any], url: str) -> MockResponse:
        if self.mode == "auth_failure_401":
            return MockResponse(
                401,
                {
                    "title": "Unauthenticated",
                    "message": "The access token is invalid",
                },
                url=url,
            )

        if self.mode == "rate_limit_429" and not self._rate_limit_triggered:
            self._rate_limit_triggered = True
            return MockResponse(
                429,
                {
                    "title": "Too Many Requests",
                    "message": "Rate limit exceeded",
                },
                headers={
                    "Retry-After": "1",
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": "1",
                },
                url=url,
            )

        if self.mode == "server_error_500":
            return MockResponse(
                500,
                {
                    "title": "Internal Server Error",
                    "message": "Temporary failure",
                },
                url=url,
            )

        if path == "/users/me":
            return MockResponse(
                200,
                {
                    "resource": {
                        "uri": "https://api.calendly.com/users/U1",
                        "name": "Alice Admin",
                        "email": "alice@example.com",
                        "current_organization": "https://api.calendly.com/organizations/ORG1",
                        "timezone": "UTC",
                    }
                },
                headers={"X-RateLimit-Limit": "500", "X-RateLimit-Remaining": "499"},
                url=url,
            )

        if path == "/organization_memberships":
            page_token = params.get("page_token")
            if page_token == "tok_page_2":
                return MockResponse(
                    200,
                    {
                        "collection": [
                            {
                                "uri": "https://api.calendly.com/organization_memberships/M3",
                                "role": "user",
                                "user": {
                                    "uri": "https://api.calendly.com/users/U3",
                                    "name": "Carol Host",
                                    "email": "carol@example.com",
                                    "scheduling_url": "https://calendly.com/carol",
                                    "timezone": "UTC",
                                },
                            }
                        ],
                        "pagination": {
                            "count": 1,
                            "next_page": None,
                            "next_page_token": None,
                        },
                    },
                    url=url,
                )
            return MockResponse(
                200,
                {
                    "collection": [
                        {
                            "uri": "https://api.calendly.com/organization_memberships/M1",
                            "role": "admin",
                            "user": {
                                "uri": "https://api.calendly.com/users/U1",
                                "name": "Alice Admin",
                                "email": "alice@example.com",
                                "scheduling_url": "https://calendly.com/alice",
                                "timezone": "UTC",
                            },
                        },
                        {
                            "uri": "https://api.calendly.com/organization_memberships/M2",
                            "role": "user",
                            "user": {
                                "uri": "https://api.calendly.com/users/U2",
                                "name": "Bob Builder",
                                "email": "bob@example.com",
                                "scheduling_url": "https://calendly.com/bob",
                                "timezone": "UTC",
                            },
                        },
                    ],
                    "pagination": {
                        "count": 2,
                        "next_page": "https://api.calendly.com/organization_memberships?page_token=tok_page_2",
                        "next_page_token": "tok_page_2",
                    },
                },
                url=url,
            )

        if path == "/scheduled_events":
            return MockResponse(
                200,
                {
                    "collection": [
                        {
                            "uri": "https://api.calendly.com/scheduled_events/E1",
                            "name": "Discovery Call",
                            "status": "active",
                            "start_time": "2026-12-01T10:00:00Z",
                            "end_time": "2026-12-01T10:30:00Z",
                            "created_at": "2026-11-28T09:00:00Z",
                            "event_memberships": [
                                {"user": "https://api.calendly.com/users/U1"}
                            ],
                        },
                        {
                            "uri": "https://api.calendly.com/scheduled_events/E2",
                            "name": "Quarterly Review",
                            "status": "active",
                            "start_time": "2026-12-10T14:00:00Z",
                            "end_time": "2026-12-10T15:00:00Z",
                            "created_at": "2026-12-01T08:00:00Z",
                            "event_memberships": [
                                {"user": "https://api.calendly.com/users/U1"}
                            ],
                        },
                        {
                            "uri": "https://api.calendly.com/scheduled_events/E3",
                            "name": "Product Demo",
                            "status": "active",
                            "start_time": "2026-12-05T09:00:00Z",
                            "end_time": "2026-12-05T09:45:00Z",
                            "created_at": "2026-12-02T11:00:00Z",
                            "event_memberships": [
                                {"user": "https://api.calendly.com/users/U2"}
                            ],
                        },
                    ],
                    "pagination": {
                        "count": 3,
                        "next_page": None,
                        "next_page_token": None,
                    },
                },
                url=url,
            )

        if path == "/event_types":
            return MockResponse(
                200,
                {
                    "collection": [
                        {
                            "uri": "https://api.calendly.com/event_types/ET1",
                            "name": "30 Min Meeting",
                            "active": True,
                            "kind": "solo",
                            "slug": "30min",
                            "updated_at": "2026-11-15T12:00:00Z",
                        },
                        {
                            "uri": "https://api.calendly.com/event_types/ET2",
                            "name": "60 Min Workshop",
                            "active": True,
                            "kind": "solo",
                            "slug": "60min",
                            "updated_at": "2026-11-20T12:00:00Z",
                        },
                    ],
                    "pagination": {
                        "count": 2,
                        "next_page": None,
                        "next_page_token": None,
                    },
                },
                url=url,
            )

        if path == "/activity_log_entries":
            return MockResponse(
                403,
                {
                    "title": "Permission Denied",
                    "message": "Enterprise plan required",
                },
                url=url,
            )

        return MockResponse(
            404,
            {"title": "Not Found", "message": f"Unknown mocked path: {path}"},
            url=url,
        )


class _ReadOnlyEnviron:
    def __init__(self, values: dict[str, str]) -> None:
        self._values = dict(values)

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return self._values.get(key, default)

    def __getitem__(self, key: str) -> str:
        return self._values[key]


class _MockOS:
    def __init__(self, env_values: dict[str, str]) -> None:
        self.environ = _ReadOnlyEnviron(env_values)

    def getenv(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return self.environ.get(key, default)


class _MockTime:
    def __init__(self, sleep_calls: list[float]) -> None:
        self._sleep_calls = sleep_calls

    def sleep(self, seconds: float) -> None:
        self._sleep_calls.append(float(seconds))

    def time(self) -> float:
        return time.time()

    def monotonic(self) -> float:
        return time.monotonic()


class _MemoryLogHandler(logging.Handler):
    def __init__(self, lines: list[str]) -> None:
        super().__init__()
        self._lines = lines
        self.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        self._lines.append(self.format(record))


def _load_bundle_in_sandbox(
    bundle: GeneratedIntegrationBundle,
    env_values: dict[str, str],
    sleep_calls: list[float],
    active_session: MockCalendlySession,
) -> dict[str, types.ModuleType]:
    """Execute validated bundle modules inside a restricted namespace with mocked I/O."""
    modules: dict[str, types.ModuleType] = {}
    code_map = {m.key: m.code for m in bundle.as_ordered_modules()}

    mock_os = _MockOS(env_values)
    mock_time = _MockTime(sleep_calls)

    mock_requests = types.SimpleNamespace(
        Session=lambda: active_session,
        Response=MockResponse,
        RequestException=MockRequestException,
    )

    def _safe_import(
        name: str,
        globals_: Any = None,
        locals_: Any = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0,
    ) -> Any:
        del globals_, locals_, level
        if name == "os":
            return mock_os
        if name == "time":
            return mock_time
        if name == "requests":
            return mock_requests
        if name in modules:
            return modules[name]
        if name in code_map:
            return _exec_module(name)
        if name in _VETTED_STDLIB_MAP:
            mod = _VETTED_STDLIB_MAP[name]
            if name == "urllib" and fromlist and "parse" in fromlist:
                return urllib
            return mod
        raise ImportError(f"Sandbox blocked import of '{name}'")

    safe_builtins = dict(_ALLOWED_PURE_BUILTINS)
    safe_builtins["__import__"] = _safe_import

    def _exec_module(key: str) -> types.ModuleType:
        if key in modules:
            return modules[key]
        mod = types.ModuleType(key)
        mod.__dict__["__builtins__"] = safe_builtins
        mod.__dict__["__name__"] = key
        modules[key] = mod
        exec(compile(code_map[key], f"<sandbox:{key}>", "exec"), mod.__dict__)
        return mod

    for key in _LOAD_ORDER:
        _exec_module(key)
    return modules


def _create_client(
    modules: dict[str, types.ModuleType],
    spec: APISpecification,
    session: MockCalendlySession,
    sleep_fn: Callable[[float], None],
) -> Any:
    api_client_mod = modules["api_client"]
    client_cls = getattr(api_client_mod, "CalendlyAPIClient")
    try:
        return client_cls(base_url=spec.base_url, session=session, sleep_fn=sleep_fn)
    except TypeError:
        return client_cls(base_url=spec.base_url, session=session)


def _invoke_fetch_users_and_usage(
    modules: dict[str, types.ModuleType],
    client: Any,
) -> dict[str, Any]:
    retrieval_mod = modules["user_usage_retrieval"]
    if hasattr(retrieval_mod, "fetch_users_and_usage"):
        return retrieval_mod.fetch_users_and_usage(client)
    if hasattr(client, "fetch_users_and_usage"):
        return client.fetch_users_and_usage()
    raise AttributeError("Bundle does not expose fetch_users_and_usage(client).")


def _build_test_result(
    test_id: str,
    name: str,
    scenario: str,
    passed: bool,
    start_time: float,
    plain_english_result: str,
    error_details: Optional[str] = None,
    failed_module_hint: Optional[str] = None,
) -> SandboxTestCaseResult:
    duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
    return SandboxTestCaseResult(
        test_id=test_id,
        name=name,
        scenario=scenario,
        passed=passed,
        duration_ms=duration_ms,
        plain_english_result=plain_english_result,
        error_details=error_details,
        failed_module_hint=failed_module_hint,
        simulated=True,
        summary=plain_english_result,
        error=error_details,
    )


def run_sandbox_tests(
    bundle: GeneratedIntegrationBundle,
    spec: APISpecification,
    validation_report: ValidationReport,
) -> SandboxReport:
    """Execute 5 isolated, zero-network mock sandbox scenarios after static validation passes."""
    if not validation_report.passed:
        reason = "Sandbox execution blocked until static security validation passes."
        return SandboxReport(
            passed=False,
            label="[SIMULATED]",
            is_simulated=True,
            results=[],
            redacted_logs=[],
            sample_output_preview={},
            metrics_preview={},
            blocked_reason=reason,
        )

    captured_logs: list[str] = []
    root_logger = logging.getLogger()
    handler = _MemoryLogHandler(captured_logs)
    root_logger.addHandler(handler)

    env_values = {"CALENDLY_ACCESS_TOKEN": MOCK_SECRET_TOKEN}
    results: list[SandboxTestCaseResult] = []
    sample_preview: dict[str, Any] = {}
    metrics_preview: dict[str, Any] = {}

    try:
        # Scenario 1: valid_user_and_usage_retrieval
        t0 = time.perf_counter()
        try:
            sleep_calls: list[float] = []
            session = MockCalendlySession(mode="happy_path")
            modules = _load_bundle_in_sandbox(bundle, env_values, sleep_calls, session)
            client = _create_client(modules, spec, session, lambda s: sleep_calls.append(float(s)))
            output = _invoke_fetch_users_and_usage(modules, client)

            users = output.get("users", [])
            usage_summary = output.get("usage_summary", [])
            has_bearer = bool(session.requests_log) and all(
                entry["has_bearer_auth"] for entry in session.requests_log
            )
            ok = isinstance(users, list) and len(users) == 3 and has_bearer and bool(usage_summary)

            auth_mod = modules["auth_setup"]
            masked_tok = auth_mod.mask_token(MOCK_SECRET_TOKEN) if hasattr(auth_mod, "mask_token") else "****_999"
            sample_preview = {
                "label": "[SIMULATED]",
                "masked_token": masked_tok,
                "users_count": len(users),
                "sample_user": users[0] if users else None,
                "usage_summary": usage_summary,
            }
            metrics_preview = {
                "users_fetched": len(users),
                "requests_made": len(session.requests_log),
                "enterprise_audit_fallback": any(
                    r["path"] == "/activity_log_entries" and r["status_code"] == 403
                    for r in session.requests_log
                ),
            }
            results.append(
                _build_test_result(
                    "valid_user_and_usage_retrieval",
                    "Valid User & Usage Retrieval",
                    "happy_path",
                    ok,
                    t0,
                    f"Retrieved {len(users)} users with Bearer auth and derived proxy usage metrics."
                    if ok
                    else "Did not retrieve expected 3 users with Bearer auth and usage summary.",
                    None if ok else f"users={len(users)}, has_bearer={has_bearer}, usage={bool(usage_summary)}",
                    None if ok else "user_usage_retrieval",
                )
            )
        except Exception as exc:
            results.append(
                _build_test_result(
                    "valid_user_and_usage_retrieval",
                    "Valid User & Usage Retrieval",
                    "happy_path",
                    False,
                    t0,
                    "Failed during valid user and usage retrieval.",
                    str(exc),
                    "user_usage_retrieval",
                )
            )

        # Scenario 2: cursor_pagination
        t0 = time.perf_counter()
        try:
            sleep_calls = []
            session = MockCalendlySession(mode="pagination_loop_guard")
            modules = _load_bundle_in_sandbox(bundle, env_values, sleep_calls, session)
            client = _create_client(modules, spec, session, lambda s: sleep_calls.append(float(s)))
            output = _invoke_fetch_users_and_usage(modules, client)
            users = output.get("users", [])
            user_emails = [u.get("email") for u in users if isinstance(u, dict)]
            unique_emails = set(user_emails)
            membership_calls = [
                r for r in session.requests_log if r["path"] == "/organization_memberships"
            ]
            ok = len(membership_calls) == 2 and len(users) == 3 and len(unique_emails) == 3
            results.append(
                _build_test_result(
                    "cursor_pagination",
                    "Cursor Pagination Across Pages",
                    "pagination_loop_guard",
                    ok,
                    t0,
                    "Followed next_page_token across 2 pages and collected all 3 unique users cleanly."
                    if ok
                    else "Pagination did not collect all 3 unique users across 2 pages.",
                    None
                    if ok
                    else f"membership_calls={len(membership_calls)}, users={len(users)}, unique={len(unique_emails)}",
                    None if ok else "pagination",
                )
            )
        except Exception as exc:
            results.append(
                _build_test_result(
                    "cursor_pagination",
                    "Cursor Pagination Across Pages",
                    "pagination_loop_guard",
                    False,
                    t0,
                    "Pagination test crashed.",
                    str(exc),
                    "pagination",
                )
            )

        # Scenario 3: auth_error_401_handling
        t0 = time.perf_counter()
        logs_before_401 = len(captured_logs)
        try:
            sleep_calls = []
            session = MockCalendlySession(mode="auth_failure_401")
            modules = _load_bundle_in_sandbox(bundle, env_values, sleep_calls, session)
            client = _create_client(modules, spec, session, lambda s: sleep_calls.append(float(s)))
            err_mod = modules["error_handling"]
            auth_exc = getattr(err_mod, "AuthenticationError", Exception)
            raised_cleanly = False
            try:
                _invoke_fetch_users_and_usage(modules, client)
            except auth_exc:
                raised_cleanly = True
            except Exception:
                raised_cleanly = False

            new_logs = captured_logs[logs_before_401:]
            leaked_secret = any(MOCK_SECRET_TOKEN in line for line in new_logs)
            bounded_attempts = session.attempt_count <= 2
            ok = raised_cleanly and bounded_attempts and not leaked_secret
            details = None
            if not ok:
                details = (
                    f"raised_cleanly={raised_cleanly}, attempts={session.attempt_count}, "
                    f"leaked_secret={leaked_secret}"
                )
            results.append(
                _build_test_result(
                    "auth_error_401_handling",
                    "401 Auth Failure & Secret Redaction",
                    "auth_failure_401",
                    ok,
                    t0,
                    "Handled HTTP 401 cleanly without retries or secret leaks in logs."
                    if ok
                    else "401 handling failed retry-bound or secret-redaction checks.",
                    details,
                    None if ok else ("logging_module" if leaked_secret else "error_handling"),
                )
            )
        except Exception as exc:
            results.append(
                _build_test_result(
                    "auth_error_401_handling",
                    "401 Auth Failure & Secret Redaction",
                    "auth_failure_401",
                    False,
                    t0,
                    "401 test encountered an unexpected error.",
                    str(exc),
                    "error_handling",
                )
            )

        # Scenario 4: rate_limit_429_backoff
        t0 = time.perf_counter()
        try:
            sleep_calls = []
            session = MockCalendlySession(mode="rate_limit_429")
            modules = _load_bundle_in_sandbox(bundle, env_values, sleep_calls, session)
            client = _create_client(modules, spec, session, lambda s: sleep_calls.append(float(s)))
            output = _invoke_fetch_users_and_usage(modules, client)
            users = output.get("users", [])
            ok = len(users) == 3 and session.attempt_count >= 2 and len(sleep_calls) >= 1
            results.append(
                _build_test_result(
                    "rate_limit_429_backoff",
                    "429 Rate Limit Backoff & Retry",
                    "rate_limit_429",
                    ok,
                    t0,
                    "Backed off on HTTP 429 using Retry-After header and succeeded on retry."
                    if ok
                    else "Did not properly back off and retry after HTTP 429.",
                    None
                    if ok
                    else f"users={len(users)}, attempts={session.attempt_count}, sleeps={sleep_calls}",
                    None if ok else ("api_client" if session.attempt_count <= 1 else "error_handling"),
                )
            )
        except Exception as exc:
            hint = "api_client" if session.attempt_count <= 1 else "error_handling"
            results.append(
                _build_test_result(
                    "rate_limit_429_backoff",
                    "429 Rate Limit Backoff & Retry",
                    "rate_limit_429",
                    False,
                    t0,
                    "429 backoff test failed.",
                    str(exc),
                    hint,
                )
            )

        # Scenario 5: server_error_500_resilience
        t0 = time.perf_counter()
        try:
            sleep_calls = []
            session = MockCalendlySession(mode="server_error_500")
            modules = _load_bundle_in_sandbox(bundle, env_values, sleep_calls, session)
            client = _create_client(modules, spec, session, lambda s: sleep_calls.append(float(s)))
            err_mod = modules["error_handling"]
            api_exc = getattr(err_mod, "APIRequestError", Exception)
            raised_cleanly = False
            try:
                _invoke_fetch_users_and_usage(modules, client)
            except api_exc:
                raised_cleanly = True
            except Exception:
                raised_cleanly = False

            ok = raised_cleanly and 2 <= session.attempt_count <= 4
            results.append(
                _build_test_result(
                    "server_error_500_resilience",
                    "500 Server Error Bounded Retry",
                    "server_error_500",
                    ok,
                    t0,
                    f"Stopped cleanly after {session.attempt_count} bounded attempts on HTTP 500."
                    if ok
                    else "500 error did not perform bounded retries (expected 2–4 attempts) or did not raise APIRequestError.",
                    None
                    if ok
                    else f"raised_cleanly={raised_cleanly}, attempts={session.attempt_count}",
                    None if ok else ("api_client" if session.attempt_count <= 1 else "error_handling"),
                )
            )
        except Exception as exc:
            results.append(
                _build_test_result(
                    "server_error_500_resilience",
                    "500 Server Error Bounded Retry",
                    "server_error_500",
                    False,
                    t0,
                    "500 resilience test crashed unexpectedly.",
                    str(exc),
                    "error_handling",
                )
            )
    finally:
        root_logger.removeHandler(handler)

    sanitized_logs = [line.replace(MOCK_SECRET_TOKEN, "***REDACTED***") for line in captured_logs]
    all_passed = all(r.passed for r in results)

    return SandboxReport(
        passed=all_passed,
        label="[SIMULATED]",
        is_simulated=True,
        results=results,
        redacted_logs=sanitized_logs,
        sample_output_preview=sample_preview,
        metrics_preview=metrics_preview,
    )


def build_reference_calendly_bundle() -> GeneratedIntegrationBundle:
    """Return a clean, verified 6-module Calendly connector passing all static and sandbox checks."""
    logging_code = '''import logging
import os
import re

_BEARER_RE = re.compile(r"(Bearer\\s+)[^\\s,;)]+", re.IGNORECASE)


class SecretRedactingFilter(logging.Filter):
    """Mask Bearer tokens and configured secret values in log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        message = _BEARER_RE.sub(r"\\1***REDACTED***", message)
        secret = os.getenv("CALENDLY_ACCESS_TOKEN", "")
        if secret:
            message = message.replace(secret, "***REDACTED***")
        record.msg = message
        record.args = ()
        return True


def configure_logging(name: str = "calendly_connector") -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not any(isinstance(f, SecretRedactingFilter) for f in logger.filters):
        logger.addFilter(SecretRedactingFilter())
    return logger
'''

    error_handling_code = '''import time
from typing import Any, Callable, Optional


class APIRequestError(Exception):
    """General HTTP or unexpected API request error."""

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class AuthenticationError(APIRequestError):
    """Raised when credentials are missing or rejected (HTTP 401)."""


class PermissionDeniedError(APIRequestError):
    """Raised when scopes, role, or plan tier are insufficient (HTTP 403)."""


class RateLimitError(APIRequestError):
    """Raised when the API rate limit is exceeded (HTTP 429)."""

    def __init__(self, message: str, retry_after: float = 1.0) -> None:
        super().__init__(message, status_code=429)
        self.retry_after = retry_after


def raise_for_calendly_status(response: Any) -> None:
    status = int(response.status_code)
    if status < 400:
        return
    try:
        body = response.json()
    except Exception:
        body = {}
    title = body.get("title", "API Error")
    message = body.get("message", "Request failed")
    detail = f"HTTP {status} {title}: {message}"

    if status == 401:
        raise AuthenticationError(detail, status_code=401)
    if status == 403:
        raise PermissionDeniedError(detail, status_code=403)
    if status == 429:
        raw_retry = response.headers.get("Retry-After") or response.headers.get("X-RateLimit-Reset") or "1"
        try:
            retry_after = max(0.0, float(raw_retry))
        except ValueError:
            retry_after = 1.0
        raise RateLimitError(detail, retry_after=retry_after)
    raise APIRequestError(detail, status_code=status)


def execute_with_backoff(
    operation: Callable[[], Any],
    max_retries: int = 3,
    base_delay: float = 1.0,
    sleep_fn: Optional[Callable[[float], None]] = None,
) -> Any:
    sleeper = sleep_fn or time.sleep
    for attempt in range(max_retries):
        try:
            return operation()
        except RateLimitError as exc:
            if attempt >= max_retries - 1:
                raise
            sleeper(exc.retry_after)
        except APIRequestError as exc:
            if exc.status_code is None or exc.status_code < 500 or attempt >= max_retries - 1:
                raise
            sleeper(base_delay * (2 ** attempt))
'''

    auth_setup_code = '''import os
from typing import Dict, Optional

from error_handling import AuthenticationError

TOKEN_ENV_VAR = "CALENDLY_ACCESS_TOKEN"


def mask_token(token: Optional[str]) -> str:
    if not token:
        return "***EMPTY***"
    cleaned = token.strip()
    if len(cleaned) <= 4:
        return "****"
    return "****" + cleaned[-4:]


def get_access_token() -> str:
    token = os.getenv(TOKEN_ENV_VAR, "")
    if not token or not token.strip():
        raise AuthenticationError(
            f"Missing required environment variable: {TOKEN_ENV_VAR}",
            status_code=401,
        )
    return token.strip()


def build_auth_headers(token: Optional[str] = None) -> Dict[str, str]:
    resolved = token if token is not None else get_access_token()
    return {
        "Authorization": f"Bearer {resolved}",
        "Content-Type": "application/json",
    }
'''

    pagination_code = '''from typing import Any, Callable, Dict, List, Optional


def fetch_all_pages(
    fetch_page_fn: Callable[[Optional[str], int], Dict[str, Any]],
    page_size: int = 20,
    max_pages: int = 50,
) -> List[Dict[str, Any]]:
    collected: List[Dict[str, Any]] = []
    page_token: Optional[str] = None

    for _ in range(max_pages):
        payload = fetch_page_fn(page_token, page_size)
        items = payload.get("collection", [])
        if isinstance(items, list):
            collected.extend(items)
        pagination = payload.get("pagination", {})
        next_token = pagination.get("next_page_token")
        if not next_token:
            break
        page_token = str(next_token)

    return collected
'''

    api_client_code = '''from typing import Any, Callable, Dict, List, Optional
import requests

from auth_setup import build_auth_headers, mask_token
from error_handling import execute_with_backoff, raise_for_calendly_status
from logging_module import configure_logging
from pagination import fetch_all_pages


class CalendlyAPIClient:
    """Strictly read-only Calendly API v2 client with injectable session and backoff."""

    def __init__(
        self,
        base_url: str = "https://api.calendly.com",
        session: Optional[requests.Session] = None,
        sleep_fn: Optional[Callable[[float], None]] = None,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.sleep_fn = sleep_fn
        self.max_retries = max_retries
        self.logger = configure_logging("calendly_connector")

    def get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        headers = build_auth_headers()
        raw_auth = headers.get("Authorization", "")
        masked = mask_token(raw_auth.replace("Bearer ", ""))
        self.logger.info(f"GET {path} using Authorization: Bearer {masked}")

        def _do_request() -> Dict[str, Any]:
            response = self.session.get(url, params=params, headers=headers, timeout=10)
            if response.status_code >= 400:
                self.logger.warning(f"Request {path} failed with HTTP {response.status_code} ({raw_auth})")
            raise_for_calendly_status(response)
            return response.json()

        return execute_with_backoff(
            _do_request,
            max_retries=self.max_retries,
            sleep_fn=self.sleep_fn,
        )

    def get_current_user(self) -> Dict[str, Any]:
        payload = self.get("/users/me")
        return payload.get("resource", {})

    def list_organization_memberships(self, org_uri: str) -> List[Dict[str, Any]]:
        def _fetch(page_token: Optional[str], count: int) -> Dict[str, Any]:
            params: Dict[str, Any] = {"organization": org_uri, "count": count}
            if page_token:
                params["page_token"] = page_token
            return self.get("/organization_memberships", params=params)

        return fetch_all_pages(_fetch)

    def list_scheduled_events(self, org_uri: str) -> List[Dict[str, Any]]:
        def _fetch(page_token: Optional[str], count: int) -> Dict[str, Any]:
            params: Dict[str, Any] = {"organization": org_uri, "count": count}
            if page_token:
                params["page_token"] = page_token
            return self.get("/scheduled_events", params=params)

        return fetch_all_pages(_fetch)

    def list_event_types(self, org_uri: str) -> List[Dict[str, Any]]:
        def _fetch(page_token: Optional[str], count: int) -> Dict[str, Any]:
            params: Dict[str, Any] = {"organization": org_uri, "count": count}
            if page_token:
                params["page_token"] = page_token
            return self.get("/event_types", params=params)

        return fetch_all_pages(_fetch)

    def list_activity_log_entries(self, org_uri: str) -> List[Dict[str, Any]]:
        def _fetch(page_token: Optional[str], count: int) -> Dict[str, Any]:
            params: Dict[str, Any] = {"organization": org_uri, "count": count}
            if page_token:
                params["page_token"] = page_token
            return self.get("/activity_log_entries", params=params)

        return fetch_all_pages(_fetch)
'''

    user_usage_code = '''from typing import Any, Dict, List

from error_handling import PermissionDeniedError


def fetch_users_and_usage(client: Any) -> Dict[str, Any]:
    """Fetch org users and compute derived proxy usage metrics via read-only GET calls."""
    current_user = client.get_current_user()
    org_uri = current_user.get("current_organization", "")

    memberships = client.list_organization_memberships(org_uri)
    events = client.list_scheduled_events(org_uri)
    event_types = client.list_event_types(org_uri)

    enterprise_audit_available = True
    try:
        client.list_activity_log_entries(org_uri)
    except PermissionDeniedError:
        enterprise_audit_available = False

    event_counts: Dict[str, int] = {}
    latest_event_time: Dict[str, str] = {}
    for event in events:
        start_time = str(event.get("start_time", ""))
        for member in event.get("event_memberships", []):
            user_uri = str(member.get("user", ""))
            if not user_uri:
                continue
            event_counts[user_uri] = event_counts.get(user_uri, 0) + 1
            if start_time > latest_event_time.get(user_uri, ""):
                latest_event_time[user_uri] = start_time

    users: List[Dict[str, Any]] = []
    usage_summary: List[Dict[str, Any]] = []
    for membership in memberships:
        user_obj = membership.get("user", {})
        user_uri = str(user_obj.get("uri", ""))
        record = {
            "uri": user_uri,
            "name": user_obj.get("name"),
            "email": user_obj.get("email"),
            "role": membership.get("role"),
        }
        users.append(record)
        usage_summary.append(
            {
                "email": user_obj.get("email"),
                "scheduled_events_count": event_counts.get(user_uri, 0),
                "latest_event_start_time": latest_event_time.get(user_uri),
            }
        )

    return {
        "current_user": current_user,
        "users": users,
        "usage_summary": usage_summary,
        "active_event_types_count": len(event_types),
        "enterprise_audit_available": enterprise_audit_available,
    }
'''

    return GeneratedIntegrationBundle(
        app_name="Calendly",
        model_used="reference-verified",
        selected_endpoint_ids=[
            "get_current_user",
            "list_organization_memberships",
            "list_scheduled_events",
            "list_event_types",
            "list_activity_log_entries",
        ],
        dependencies=["requests"],
        api_client=CodeModule(
            key="api_client",
            title="Calendly API Client",
            plain_english_summary="Read-only HTTP client with injectable mock session support.",
            code=api_client_code,
        ),
        auth_setup=CodeModule(
            key="auth_setup",
            title="Authentication Setup",
            plain_english_summary="Loads the Calendly token safely from environment variables and masks it.",
            code=auth_setup_code,
        ),
        user_usage_retrieval=CodeModule(
            key="user_usage_retrieval",
            title="User & Proxy Usage Retrieval",
            plain_english_summary="Joins users, scheduled events, and event types to estimate seat usage.",
            code=user_usage_code,
        ),
        error_handling=CodeModule(
            key="error_handling",
            title="Error Handling & Rate-Limit Backoff",
            plain_english_summary="Maps HTTP errors and retries 429/500 responses with bounded backoff.",
            code=error_handling_code,
        ),
        pagination=CodeModule(
            key="pagination",
            title="Cursor Pagination",
            plain_english_summary="Follows Calendly page tokens safely with a maximum page guard.",
            code=pagination_code,
        ),
        logging_module=CodeModule(
            key="logging_module",
            title="Secret-Redacting Logging",
            plain_english_summary="Filters out Bearer tokens and raw secrets before logs are written.",
            code=logging_code,
        ),
    )
