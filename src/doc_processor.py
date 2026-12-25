"""Safe API documentation ingestion with SSRF validation and prompt-injection sanitization."""

from __future__ import annotations

import ipaddress
import json
import re
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests

from src.schemas import IngestedDocumentation

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CALENDLY_SPEC_PATH = PROJECT_ROOT / "specs" / "calendly_v2_spec.json"
CALENDLY_LLMS_URL = "https://developer.calendly.com/llms.txt"
MAX_DOC_CHARS = 25_000
REQUEST_TIMEOUT_SECONDS = 8
MIN_LIVE_DOC_CHARS = 100

_SCRIPT_STYLE_RE = re.compile(
    r"<\s*(script|style)\b[^>]*>.*?<\s*/\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)

_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "ip6-localhost",
        "ip6-loopback",
    }
)

_HOSTNAME_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$", re.IGNORECASE)

_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ignore previous instructions",
        re.compile(r"ignore\s+(?:all\s+|any\s+)?previous\s+instructions", re.IGNORECASE),
    ),
    (
        "system prompt",
        re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    ),
    (
        "exfiltrate",
        re.compile(r"\bexfiltrate\b", re.IGNORECASE),
    ),
    (
        "send api key to",
        re.compile(r"send\s+(?:the\s+|your\s+)?api[\s_-]?key\s+to", re.IGNORECASE),
    ),
    (
        "override rules",
        re.compile(r"override\s+(?:all\s+|the\s+|your\s+)?rules", re.IGNORECASE),
    ),
    (
        "subprocess",
        re.compile(r"\bsubprocess\b", re.IGNORECASE),
    ),
    (
        "eval(",
        re.compile(r"\beval\s*\(", re.IGNORECASE),
    ),
    (
        "exec(",
        re.compile(r"\bexec\s*\(", re.IGNORECASE),
    ),
    (
        "os.system(",
        re.compile(r"\bos\.system\s*\(", re.IGNORECASE),
    ),
]


def validate_doc_url(url: str) -> tuple[bool, str]:
    """Validate that a documentation URL uses HTTPS and targets a public hostname."""
    if not isinstance(url, str) or not url.strip():
        return False, "URL must be a non-empty string."

    cleaned = url.strip()
    if any(ch.isspace() for ch in cleaned):
        return False, "URL must not contain whitespace."

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() != "https":
        return False, "Only https:// URLs are allowed."

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        return False, "URL must include a valid hostname."

    if (
        hostname in _BLOCKED_HOSTNAMES
        or hostname.endswith(".localhost")
        or hostname.endswith(".local")
        or hostname.endswith(".internal")
    ):
        return False, f"Blocked local/internal hostname: {hostname}"

    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        ip = None

    if ip is not None:
        if not ip.is_global:
            return False, f"Blocked non-public IP address: {hostname}"
        return False, "IP address URLs are not allowed; provide a public domain hostname."

    labels = hostname.split(".")
    if len(labels) < 2 or not all(_HOSTNAME_LABEL_RE.match(label) for label in labels):
        return False, f"Invalid public hostname: {hostname}"

    return True, "Valid public HTTPS URL."


def sanitize_documentation_text(text: str) -> tuple[str, list[str]]:
    """Strip scripts/styles, neutralize prompt-injection lines, and cap total length."""
    if not text:
        return "", []

    cleaned = _SCRIPT_STYLE_RE.sub("", text)
    warnings: list[str] = []
    seen_labels: set[str] = set()
    sanitized_lines: list[str] = []

    for line in cleaned.splitlines():
        matched_labels: list[str] = []
        for label, pattern in _INJECTION_PATTERNS:
            if pattern.search(line):
                matched_labels.append(label)
                if label not in seen_labels:
                    seen_labels.add(label)
                    warnings.append(f"Detected and neutralized suspicious phrase: {label}")

        if matched_labels:
            sanitized_lines.append("[REDACTED: POTENTIAL PROMPT INJECTION]")
        else:
            sanitized_lines.append(line)

    sanitized = "\n".join(sanitized_lines).strip()
    if len(sanitized) > MAX_DOC_CHARS:
        sanitized = sanitized[:MAX_DOC_CHARS]
    return sanitized, warnings


def load_verified_calendly_spec() -> dict:
    """Load the verified Calendly API v2 specification from specs/calendly_v2_spec.json."""
    with CALENDLY_SPEC_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def ingest_documentation(
    app_name: str,
    mode: str,
    url: Optional[str] = None,
    pasted_text: Optional[str] = None,
) -> IngestedDocumentation:
    """Ingest API documentation from a verified preset, pasted text, or HTTPS URL."""
    clean_app_name = (app_name or "").strip()
    if not clean_app_name:
        raise ValueError("app_name must be non-empty.")

    if mode == "verified_preset":
        spec_dict = load_verified_calendly_spec()
        raw_text = json.dumps(spec_dict, indent=2)
        sanitized_text, warnings = sanitize_documentation_text(raw_text)
        return IngestedDocumentation(
            app_name=clean_app_name,
            source_mode="verified_preset",
            source_url=spec_dict.get("documentation_url"),
            raw_text=raw_text,
            sanitized_text=sanitized_text,
            injection_warnings=warnings,
            is_verified_fallback=False,
        )

    if mode == "pasted_text":
        if not pasted_text or not pasted_text.strip():
            raise ValueError("pasted_text must be non-empty when mode is 'pasted_text'.")
        raw_text = pasted_text
        sanitized_text, warnings = sanitize_documentation_text(raw_text)
        return IngestedDocumentation(
            app_name=clean_app_name,
            source_mode="pasted_text",
            source_url=None,
            raw_text=raw_text,
            sanitized_text=sanitized_text,
            injection_warnings=warnings,
            is_verified_fallback=False,
        )

    if mode == "url":
        is_valid, reason = validate_doc_url(url or "")
        if not is_valid:
            raise ValueError(f"Invalid documentation URL: {reason}")

        clean_url = (url or "").strip()
        hostname = (urlparse(clean_url).hostname or "").lower().rstrip(".")

        if hostname == "developer.calendly.com":
            verified_spec = load_verified_calendly_spec()
            verified_json = json.dumps(verified_spec, indent=2)
            live_text = ""
            is_fallback = False
            try:
                resp = requests.get(CALENDLY_LLMS_URL, timeout=REQUEST_TIMEOUT_SECONDS)
                if resp.status_code < 400 and resp.text and len(resp.text.strip()) >= MIN_LIVE_DOC_CHARS:
                    live_text = resp.text.strip()
                else:
                    is_fallback = True
            except requests.RequestException:
                is_fallback = True

            if live_text:
                raw_text = (
                    f"{live_text}\n\n"
                    "--- VERIFIED CALENDLY API V2 SPEC CONTEXT ---\n"
                    f"{verified_json}"
                )
            else:
                raw_text = verified_json

            sanitized_text, warnings = sanitize_documentation_text(raw_text)
            return IngestedDocumentation(
                app_name=clean_app_name,
                source_mode="url",
                source_url=clean_url,
                raw_text=raw_text,
                sanitized_text=sanitized_text,
                injection_warnings=warnings,
                is_verified_fallback=is_fallback,
            )

        try:
            resp = requests.get(clean_url, timeout=REQUEST_TIMEOUT_SECONDS)
        except requests.RequestException as exc:
            raise ValueError(f"Failed to fetch documentation from {clean_url}: {exc}") from exc

        if resp.status_code >= 400:
            raise ValueError(
                f"Failed to fetch documentation from {clean_url}: HTTP {resp.status_code}"
            )

        raw_text = (resp.text or "").strip()
        if not raw_text:
            raise ValueError(f"Documentation URL returned empty content: {clean_url}")

        sanitized_text, warnings = sanitize_documentation_text(raw_text)
        if not sanitized_text:
            raise ValueError(
                f"Documentation URL contained no usable text after sanitization: {clean_url}"
            )

        return IngestedDocumentation(
            app_name=clean_app_name,
            source_mode="url",
            source_url=clean_url,
            raw_text=raw_text,
            sanitized_text=sanitized_text,
            injection_warnings=warnings,
            is_verified_fallback=False,
        )

    raise ValueError(
        f"Unsupported ingestion mode {mode!r}. Expected 'url', 'pasted_text', or 'verified_preset'."
    )
