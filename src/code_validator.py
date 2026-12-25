"""Deterministic AST-based static security and accuracy validator for generated connectors."""

from __future__ import annotations

import ast
import re
from typing import Optional
from urllib.parse import urlparse

from src.schemas import (
    APISpecification,
    CodeModule,
    GeneratedIntegrationBundle,
    ValidationCheck,
    ValidationReport,
)

REQUIRED_MODULE_KEYS = (
    "api_client",
    "auth_setup",
    "user_usage_retrieval",
    "error_handling",
    "pagination",
    "logging_module",
)

FORBIDDEN_MODULES = frozenset(
    {
        "subprocess",
        "sys",
        "shutil",
        "socket",
        "pickle",
        "marshal",
        "ctypes",
        "importlib",
        "http.client",
        "urllib.request",
        "pathlib",
        "tempfile",
        "pty",
        "commands",
    }
)

FORBIDDEN_BARE_CALLS = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "open",
        "input",
    }
)

FORBIDDEN_OS_ATTRS = frozenset(
    {
        "system",
        "popen",
        "remove",
        "unlink",
        "rmdir",
    }
)

FORBIDDEN_DUNDER_ATTRS = frozenset(
    {
        "__subclasses__",
        "__globals__",
        "__builtins__",
    }
)

MUTATING_METHODS = frozenset({"post", "put", "patch", "delete"})
MUTATING_HTTP_VERBS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

ALLOWED_STDLIB_MODULES = frozenset(
    {
        "os",
        "time",
        "logging",
        "re",
        "typing",
        "datetime",
        "urllib",
        "json",
        "math",
        "dataclasses",
        "functools",
        "collections",
        "enum",
    }
)

ALLOWED_THIRD_PARTY_MODULES = frozenset({"requests"})
ALLOWED_SIBLING_MODULES = frozenset(REQUIRED_MODULE_KEYS)

FORBIDDEN_CALENDLY_PATHS = frozenset(
    {
        "/users",
        "/usage",
        "/analytics",
        "/billing",
        "/seats",
        "/licenses",
    }
)

_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("JWT token", re.compile(r"eyJ[A-Za-z0-9_-]{10,}")),
    ("Bearer token", re.compile(r"Bearer\s+[A-Za-z0-9._-]{15,}")),
    ("Google API key", re.compile(r"AIza[0-9A-Za-z_-]{20,}")),
    ("API secret key", re.compile(r"sk-[A-Za-z0-9]{15,}")),
]

_URL_RE = re.compile(r"https?://[^\s'\"`)\]]+", re.IGNORECASE)
_API_PATH_RE = re.compile(r"^/[a-z][a-z0-9_-]*(?:/[a-z0-9_{}-]+)*$", re.IGNORECASE)
_SECRET_VAR_RE = re.compile(r"(token|secret|api_?key|password)", re.IGNORECASE)
_ENV_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]+$")
_DEP_NAME_RE = re.compile(r"^([A-Za-z0-9_.-]+)")


def _extract_modules(bundle: GeneratedIntegrationBundle) -> dict[str, CodeModule]:
    return {key: getattr(bundle, key, None) for key in REQUIRED_MODULE_KEYS}


def _parse_bundle_asts(
    modules: dict[str, CodeModule],
) -> tuple[dict[str, ast.Module], list[str], Optional[str]]:
    parsed: dict[str, ast.Module] = {}
    errors: list[str] = []
    first_bad_module: Optional[str] = None
    for key, mod in modules.items():
        if mod is None or not mod.code:
            continue
        try:
            parsed[key] = ast.parse(mod.code, filename=f"{key}.py")
        except SyntaxError as exc:
            if first_bad_module is None:
                first_bad_module = key
            line_info = f"line {exc.lineno}" if exc.lineno is not None else "unknown line"
            errors.append(f"{key} ({line_info}): {exc.msg}")
    return parsed, errors, first_bad_module


def _has_meaningful_statements(tree: ast.Module) -> bool:
    for stmt in tree.body:
        if isinstance(stmt, ast.Pass):
            continue
        if (
            isinstance(stmt, ast.Expr)
            and isinstance(stmt.value, ast.Constant)
            and isinstance(stmt.value.value, str)
        ):
            continue
        return True
    return False


def _is_placeholder_secret(value: str) -> bool:
    lowered = value.lower()
    if any(
        marker in lowered
        for marker in ("***", "redacted", "your_", "placeholder", "example", "<", ">", "{", "}")
    ):
        return True
    if _ENV_NAME_RE.match(value):
        return True
    return False


def _check_syntax(
    errors: list[str],
    first_bad_module: Optional[str],
) -> ValidationCheck:
    if errors:
        return ValidationCheck(
            check_id="syntax_check",
            name="Python Syntax Check",
            passed=False,
            severity="critical",
            details="Syntax error(s) found: " + "; ".join(errors),
            module_key=first_bad_module,
        )
    return ValidationCheck(
        check_id="syntax_check",
        name="Python Syntax Check",
        passed=True,
        severity="critical",
        details="All 6 modules parsed cleanly with ast.parse().",
    )


def _check_required_components(
    modules: dict[str, CodeModule],
    parsed: dict[str, ast.Module],
) -> ValidationCheck:
    missing_or_empty: list[str] = []
    first_bad: Optional[str] = None
    for key in REQUIRED_MODULE_KEYS:
        mod = modules.get(key)
        if mod is None or not mod.code or not mod.code.strip():
            missing_or_empty.append(f"{key} (missing or empty)")
            if first_bad is None:
                first_bad = key
            continue
        tree = parsed.get(key)
        if tree is not None and not _has_meaningful_statements(tree):
            missing_or_empty.append(f"{key} (no meaningful Python statements)")
            if first_bad is None:
                first_bad = key

    if missing_or_empty:
        return ValidationCheck(
            check_id="required_components_check",
            name="Required Components Check",
            passed=False,
            severity="critical",
            details="Missing or empty module(s): " + ", ".join(missing_or_empty),
            module_key=first_bad,
        )
    return ValidationCheck(
        check_id="required_components_check",
        name="Required Components Check",
        passed=True,
        severity="critical",
        details="All 6 required modules are present and contain executable code.",
    )


def _check_unsafe_patterns(parsed: dict[str, ast.Module]) -> ValidationCheck:
    findings: list[str] = []
    first_bad: Optional[str] = None

    def _record(module_key: str, msg: str) -> None:
        nonlocal first_bad
        if first_bad is None:
            first_bad = module_key
        findings.append(f"{module_key}: {msg}")

    for key, tree in parsed.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    full = alias.name
                    root = full.split(".")[0]
                    if full in FORBIDDEN_MODULES or root in FORBIDDEN_MODULES:
                        _record(key, f"forbidden import '{full}'")

            elif isinstance(node, ast.ImportFrom):
                mod_name = node.module or ""
                root = mod_name.split(".")[0]
                if mod_name in FORBIDDEN_MODULES or root in FORBIDDEN_MODULES:
                    _record(key, f"forbidden import from '{mod_name}'")
                for alias in node.names:
                    combined = f"{mod_name}.{alias.name}" if mod_name else alias.name
                    if combined in FORBIDDEN_MODULES:
                        _record(key, f"forbidden import '{combined}'")

            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name):
                    if func.id in FORBIDDEN_BARE_CALLS:
                        _record(key, f"forbidden call '{func.id}()'")
                    elif func.id == "getattr" and len(node.args) >= 2:
                        attr_arg = node.args[1]
                        if (
                            isinstance(attr_arg, ast.Constant)
                            and isinstance(attr_arg.value, str)
                            and (
                                attr_arg.value in FORBIDDEN_DUNDER_ATTRS
                                or (
                                    attr_arg.value.startswith("__")
                                    and attr_arg.value.endswith("__")
                                )
                            )
                        ):
                            _record(key, f"forbidden getattr dunder access '{attr_arg.value}'")
                elif isinstance(func, ast.Attribute):
                    if isinstance(func.value, ast.Name) and func.value.id == "os":
                        if (
                            func.attr in FORBIDDEN_OS_ATTRS
                            or func.attr.startswith("exec")
                            or func.attr.startswith("spawn")
                        ):
                            _record(key, f"forbidden call 'os.{func.attr}()'")
                    if func.attr in FORBIDDEN_DUNDER_ATTRS:
                        _record(key, f"forbidden attribute call '{func.attr}'")

            elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_DUNDER_ATTRS:
                _record(key, f"forbidden dunder attribute access '{node.attr}'")

    if findings:
        return ValidationCheck(
            check_id="unsafe_patterns_check",
            name="Unsafe Patterns & Imports Check",
            passed=False,
            severity="critical",
            details="Unsafe pattern(s) detected: " + "; ".join(findings),
            module_key=first_bad,
        )
    return ValidationCheck(
        check_id="unsafe_patterns_check",
        name="Unsafe Patterns & Imports Check",
        passed=True,
        severity="critical",
        details="No dangerous imports, shell calls, file I/O, eval/exec, or dunder escapes detected.",
    )


def _check_read_only(parsed: dict[str, ast.Module]) -> ValidationCheck:
    findings: list[str] = []
    first_bad: Optional[str] = None

    def _record(module_key: str, msg: str) -> None:
        nonlocal first_bad
        if first_bad is None:
            first_bad = module_key
        findings.append(f"{module_key}: {msg}")

    for key, tree in parsed.items():
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not isinstance(func, ast.Attribute):
                continue

            if func.attr.lower() in MUTATING_METHODS:
                target_name = ""
                if isinstance(func.value, ast.Name):
                    target_name = func.value.id
                elif isinstance(func.value, ast.Attribute):
                    target_name = func.value.attr
                if target_name in {"session", "requests", "_session", "client", "http"} or not target_name:
                    _record(key, f"mutating HTTP call '.{func.attr}()'")
                else:
                    _record(key, f"mutating HTTP call '{target_name}.{func.attr}()'")

            elif func.attr == "request":
                verb: Optional[str] = None
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    verb = node.args[0].value.strip().upper()
                for kw in node.keywords:
                    if kw.arg == "method" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        verb = kw.value.value.strip().upper()
                if verb in MUTATING_HTTP_VERBS:
                    _record(key, f"mutating HTTP method '{verb}' passed to .request()")

    if findings:
        return ValidationCheck(
            check_id="read_only_check",
            name="Read-Only (GET) Enforcement Check",
            passed=False,
            severity="critical",
            details="Non-read-only HTTP operation(s) detected: " + "; ".join(findings),
            module_key=first_bad,
        )
    return ValidationCheck(
        check_id="read_only_check",
        name="Read-Only (GET) Enforcement Check",
        passed=True,
        severity="critical",
        details="Only read-only HTTP GET operations detected.",
    )


def _check_secret_hygiene(
    modules: dict[str, CodeModule],
    parsed: dict[str, ast.Module],
) -> ValidationCheck:
    findings: list[str] = []
    first_bad: Optional[str] = None

    def _record(module_key: str, msg: str) -> None:
        nonlocal first_bad
        if first_bad is None:
            first_bad = module_key
        findings.append(f"{module_key}: {msg}")

    for key, mod in modules.items():
        if mod is None or not mod.code:
            continue
        for label, pattern in _SECRET_PATTERNS:
            for match in pattern.finditer(mod.code):
                snippet = match.group(0)
                if not _is_placeholder_secret(snippet):
                    _record(key, f"potential hardcoded {label}")
                    break

    for key, tree in parsed.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and _SECRET_VAR_RE.search(target.id):
                        if (
                            isinstance(node.value, ast.Constant)
                            and isinstance(node.value.value, str)
                        ):
                            val = node.value.value.strip()
                            if len(val) > 16 and not _is_placeholder_secret(val):
                                _record(key, f"suspicious hardcoded literal assigned to '{target.id}'")
            elif isinstance(node, ast.AnnAssign):
                if isinstance(node.target, ast.Name) and _SECRET_VAR_RE.search(node.target.id):
                    if (
                        isinstance(node.value, ast.Constant)
                        and isinstance(node.value.value, str)
                    ):
                        val = node.value.value.strip()
                        if len(val) > 16 and not _is_placeholder_secret(val):
                            _record(key, f"suspicious hardcoded literal assigned to '{node.target.id}'")

    auth_mod = modules.get("auth_setup")
    auth_code = auth_mod.code if auth_mod and auth_mod.code else ""
    if "os.getenv" not in auth_code and "os.environ.get" not in auth_code:
        _record("auth_setup", "auth_setup must load credentials using os.getenv or os.environ.get")

    if findings:
        return ValidationCheck(
            check_id="secret_hygiene_check",
            name="Secret Hygiene Check",
            passed=False,
            severity="critical",
            details="Secret hygiene issue(s): " + "; ".join(findings),
            module_key=first_bad,
        )
    return ValidationCheck(
        check_id="secret_hygiene_check",
        name="Secret Hygiene Check",
        passed=True,
        severity="critical",
        details="No hardcoded secrets found; auth_setup reads credentials from environment variables.",
    )


def _check_dependency_allowlist(
    bundle: GeneratedIntegrationBundle,
    parsed: dict[str, ast.Module],
) -> ValidationCheck:
    allowed = ALLOWED_STDLIB_MODULES | ALLOWED_THIRD_PARTY_MODULES | ALLOWED_SIBLING_MODULES
    findings: list[str] = []
    first_bad: Optional[str] = None

    def _record(module_key: Optional[str], msg: str) -> None:
        nonlocal first_bad
        if first_bad is None and module_key is not None:
            first_bad = module_key
        prefix = f"{module_key}: " if module_key else ""
        findings.append(f"{prefix}{msg}")

    for dep in bundle.dependencies:
        cleaned = dep.strip()
        if not cleaned:
            continue
        match = _DEP_NAME_RE.match(cleaned)
        pkg_name = (match.group(1) if match else cleaned).lower()
        if pkg_name not in ALLOWED_THIRD_PARTY_MODULES and pkg_name not in ALLOWED_STDLIB_MODULES:
            _record(None, f"unapproved dependency '{cleaned}'")

    for key, tree in parsed.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root not in allowed:
                        _record(key, f"unapproved import '{alias.name}'")
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    continue
                mod_name = node.module or ""
                root = mod_name.split(".")[0]
                if root and root not in allowed:
                    _record(key, f"unapproved import from '{mod_name}'")

    if findings:
        return ValidationCheck(
            check_id="dependency_allowlist_check",
            name="Dependency & Import Allowlist Check",
            passed=False,
            severity="critical",
            details="Disallowed dependency/import(s): " + "; ".join(findings),
            module_key=first_bad,
        )
    return ValidationCheck(
        check_id="dependency_allowlist_check",
        name="Dependency & Import Allowlist Check",
        passed=True,
        severity="critical",
        details="All dependencies and imports belong to the vetted allowlist.",
    )


def _check_endpoints_and_domains(
    parsed: dict[str, ast.Module],
    spec: APISpecification,
) -> ValidationCheck:
    allowed_domains = {d.strip().lower().rstrip(".") for d in spec.allowed_domains if d.strip()}
    if spec.base_url:
        base_host = (urlparse(spec.base_url).hostname or "").lower().rstrip(".")
        if base_host:
            allowed_domains.add(base_host)

    allowed_paths = {ep.path.rstrip("/") or "/" for ep in spec.endpoints}
    is_calendly = "calendly" in spec.app_name.lower() or "calendly.com" in spec.base_url.lower()

    findings: list[str] = []
    first_bad: Optional[str] = None

    def _record(module_key: str, msg: str) -> None:
        nonlocal first_bad
        if first_bad is None:
            first_bad = module_key
        findings.append(f"{module_key}: {msg}")

    for key, tree in parsed.items():
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                continue
            val = node.value.strip()
            if not val:
                continue

            for url_match in _URL_RE.finditer(val):
                raw_url = url_match.group(0).rstrip(".,;:")
                parsed_url = urlparse(raw_url)
                host = (parsed_url.hostname or "").lower().rstrip(".")
                if host and allowed_domains and host not in allowed_domains:
                    _record(key, f"disallowed external domain '{host}' in URL '{raw_url}' (potential exfiltration)")
                path_part = parsed_url.path.rstrip("/")
                if is_calendly and path_part in FORBIDDEN_CALENDLY_PATHS:
                    _record(key, f"Unsupported API Assumption: forbidden endpoint '{path_part}'")

            if val.startswith("/") and _API_PATH_RE.match(val):
                normalized_path = val.rstrip("/") or "/"
                if is_calendly and normalized_path in FORBIDDEN_CALENDLY_PATHS:
                    _record(key, f"Unsupported API Assumption: forbidden endpoint '{normalized_path}'")
                elif key in {"api_client", "user_usage_retrieval"} and allowed_paths:
                    if normalized_path not in allowed_paths:
                        if not any(
                            normalized_path.startswith(ap + "/")
                            for ap in allowed_paths
                            if ap != "/users/me"
                        ):
                            _record(key, f"Unsupported API Assumption: undocumented endpoint '{normalized_path}'")

    if findings:
        return ValidationCheck(
            check_id="endpoint_and_domain_check",
            name="Endpoint & Allowed Domain Check",
            passed=False,
            severity="critical",
            details="Endpoint/domain violation(s): " + "; ".join(findings),
            module_key=first_bad,
        )
    return ValidationCheck(
        check_id="endpoint_and_domain_check",
        name="Endpoint & Allowed Domain Check",
        passed=True,
        severity="critical",
        details="All URLs match allowed domains and all API paths match the verified specification.",
    )


def validate_integration_bundle(
    bundle: GeneratedIntegrationBundle,
    spec: APISpecification,
) -> ValidationReport:
    """Run all 7 deterministic AST-based static security and accuracy checks."""
    modules = _extract_modules(bundle)
    parsed, syntax_errors, syntax_bad_module = _parse_bundle_asts(modules)

    checks = [
        _check_syntax(syntax_errors, syntax_bad_module),
        _check_required_components(modules, parsed),
        _check_unsafe_patterns(parsed),
        _check_read_only(parsed),
        _check_secret_hygiene(modules, parsed),
        _check_dependency_allowlist(bundle, parsed),
        _check_endpoints_and_domains(parsed, spec),
    ]

    blocked_reasons = [
        f"[{check.check_id}] {check.details}"
        for check in checks
        if check.severity == "critical" and not check.passed
    ]
    passed = len(blocked_reasons) == 0

    return ValidationReport(
        passed=passed,
        checks=checks,
        blocked_reasons=blocked_reasons,
    )
