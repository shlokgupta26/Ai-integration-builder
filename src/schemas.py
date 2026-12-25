"""Unified Pydantic v2 data schemas for the CloudEagle AI-Generated Integration Builder."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class IngestedDocumentation(BaseModel):
    """Normalized documentation input ready for structured AI extraction."""

    app_name: str
    source_mode: Literal["url", "pasted_text", "verified_preset"]
    source_url: Optional[str] = None
    raw_text: str
    sanitized_text: str
    injection_warnings: list[str] = Field(default_factory=list)
    is_verified_fallback: bool = False


class AuthScheme(BaseModel):
    """Supported authentication scheme metadata for an API."""

    type: str
    name: str
    header: str
    prefix: str
    env_var: str
    recommended_for: str


class EndpointSpec(BaseModel):
    """Verified, read-only endpoint metadata extracted from API documentation."""

    id: str
    name: str
    method: str
    path: str
    purpose: str
    required_scopes: list[str] = Field(default_factory=list)
    plan_requirement: str
    paginated: bool
    query_params: list[str] = Field(default_factory=list)
    response_root: str
    key_fields: list[str] = Field(default_factory=list)
    is_proxy_usage: bool = False


class APISpecification(BaseModel):
    """Structured API specification produced by extraction or verified preset loading."""

    app_name: str
    api_version: str
    documentation_url: str
    base_url: str
    allowed_domains: list[str] = Field(default_factory=list)
    auth_methods: list[str] = Field(default_factory=list)
    required_read_scopes: list[str] = Field(default_factory=list)
    optional_enterprise_scopes: list[str] = Field(default_factory=list)
    pagination_type: str
    pagination_params: dict[str, str] = Field(default_factory=dict)
    rate_limit_summary: str
    rate_limit_headers: list[str] = Field(default_factory=list)
    error_codes: dict[str, str] = Field(default_factory=dict)
    endpoints: list[EndpointSpec] = Field(default_factory=list)
    usage_proxy_notes: list[str] = Field(default_factory=list)
    unsupported_capabilities: list[str] = Field(default_factory=list)


class CodeModule(BaseModel):
    """A single generated connector module with plain-English explanation."""

    key: str
    title: str
    plain_english_summary: str
    code: str


class GeneratedIntegrationBundle(BaseModel):
    """Complete 6-module generated Python connector bundle."""

    app_name: str
    model_used: str
    selected_endpoint_ids: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    api_client: CodeModule
    auth_setup: CodeModule
    user_usage_retrieval: CodeModule
    error_handling: CodeModule
    pagination: CodeModule
    logging_module: CodeModule

    def as_ordered_modules(self) -> list[CodeModule]:
        """Return all 6 connector modules in canonical display and execution order."""
        return [
            self.api_client,
            self.auth_setup,
            self.user_usage_retrieval,
            self.error_handling,
            self.pagination,
            self.logging_module,
        ]


# Placeholder contracts for upcoming validator, sandbox, and audit layers.


class ValidationCheck(BaseModel):
    """Result of a single static AST or policy validation check."""

    check_id: str = ""
    name: str
    passed: bool
    severity: Literal["critical", "warning", "info", "error"] = "critical"
    details: str = ""
    module_key: Optional[str] = None


class ValidationReport(BaseModel):
    """Aggregate report from static security validation of generated code."""

    passed: bool
    checks: list[ValidationCheck] = Field(default_factory=list)
    blocked_reasons: list[str] = Field(default_factory=list)


class SandboxTestCaseResult(BaseModel):
    """Outcome of a single isolated mock sandbox test case."""

    test_id: str = ""
    name: str
    scenario: str = ""
    passed: bool
    duration_ms: float = 0.0
    plain_english_result: str = ""
    error_details: Optional[str] = None
    failed_module_hint: Optional[str] = None
    simulated: bool = True
    summary: str = ""
    error: Optional[str] = None


class SandboxReport(BaseModel):
    """Aggregate report from isolated mock sandbox execution."""

    passed: bool
    label: str = "[SIMULATED]"
    is_simulated: bool = True
    results: list[SandboxTestCaseResult] = Field(default_factory=list)
    redacted_logs: list[str] = Field(default_factory=list)
    sample_output_preview: dict[str, Any] = Field(default_factory=dict)
    metrics_preview: dict[str, Any] = Field(default_factory=dict)
    blocked_reason: Optional[str] = None


class AuditEntry(BaseModel):
    """Immutable audit log entry tracking pipeline and simulation actions."""

    timestamp: str
    action: str
    actor: str = "system"
    status: str = "ok"
    label: str = "[SIMULATED]"
    details: str = ""
