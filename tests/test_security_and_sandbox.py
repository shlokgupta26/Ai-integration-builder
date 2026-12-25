"""Tests for Layer 2 & Layer 3 static validation, isolated mock sandbox, and deployment gate."""

from __future__ import annotations

import pytest

from src.code_validator import validate_integration_bundle
from src.deployment_manager import DeploymentManager
from src.sandbox_runner import (
    MOCK_SECRET_TOKEN,
    build_reference_calendly_bundle,
    run_sandbox_tests,
)
from src.schemas import CodeModule, ValidationReport
from src.spec_extractor import spec_from_verified_calendly


def _check_by_id(report: ValidationReport, check_id: str):
    return next(c for c in report.checks if c.check_id == check_id)


# ---------------------------------------------------------------------------
# Static Security & Accuracy Validator (7 Checks)
# ---------------------------------------------------------------------------


def test_reference_bundle_passes_all_7_static_checks() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    report = validate_integration_bundle(bundle, spec)

    assert report.passed is True
    assert len(report.checks) == 7
    assert all(c.passed for c in report.checks)
    assert report.blocked_reasons == []


def test_syntax_error_fails_syntax_check_with_line_info() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    bad_mod = bundle.pagination.model_copy(update={"code": "def broken(:\n    return 1\n"})
    bundle = bundle.model_copy(update={"pagination": bad_mod})

    report = validate_integration_bundle(bundle, spec)
    check = _check_by_id(report, "syntax_check")
    assert report.passed is False
    assert check.passed is False
    assert check.module_key == "pagination"
    assert "line 1" in check.details


def test_empty_module_fails_required_components_check() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    empty_mod = CodeModule(
        key="logging_module",
        title="Empty",
        plain_english_summary="Empty module.",
        code="# only a comment\n",
    )
    bundle = bundle.model_copy(update={"logging_module": empty_mod})

    report = validate_integration_bundle(bundle, spec)
    check = _check_by_id(report, "required_components_check")
    assert report.passed is False
    assert check.passed is False
    assert "logging_module" in check.details


@pytest.mark.parametrize(
    "snippet",
    [
        "import subprocess\n",
        "import os\nos.system('whoami')\n",
        "x = eval('1 + 1')\n",
        "f = open('secret.txt')\n",
    ],
)
def test_dangerous_patterns_fail_unsafe_patterns_check(snippet: str) -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    bad_mod = bundle.pagination.model_copy(update={"code": snippet})
    bundle = bundle.model_copy(update={"pagination": bad_mod})

    report = validate_integration_bundle(bundle, spec)
    check = _check_by_id(report, "unsafe_patterns_check")
    assert report.passed is False
    assert check.passed is False


@pytest.mark.parametrize(
    "snippet",
    [
        "def bad(session):\n    return session.delete('https://api.calendly.com/users/me')\n",
        "import requests\ndef bad():\n    return requests.post('https://api.calendly.com/users/me')\n",
    ],
)
def test_mutating_http_call_fails_read_only_check(snippet: str) -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    bad_mod = bundle.api_client.model_copy(update={"code": snippet})
    bundle = bundle.model_copy(update={"api_client": bad_mod})

    report = validate_integration_bundle(bundle, spec)
    check = _check_by_id(report, "read_only_check")
    assert report.passed is False
    assert check.passed is False


@pytest.mark.parametrize(
    "secret_code",
    [
        "import os\nHEADERS = {'Authorization': 'Bearer abcdefghijklmnopqrstuvwx12345'}\n",
        "import os\nJWT = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0'\n",
    ],
)
def test_hardcoded_secret_fails_secret_hygiene_check(secret_code: str) -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    bad_mod = bundle.auth_setup.model_copy(update={"code": secret_code})
    bundle = bundle.model_copy(update={"auth_setup": bad_mod})

    report = validate_integration_bundle(bundle, spec)
    check = _check_by_id(report, "secret_hygiene_check")
    assert report.passed is False
    assert check.passed is False


def test_unapproved_dependency_fails_dependency_allowlist_check() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    bad_mod = bundle.pagination.model_copy(update={"code": "import evilpkg\nx = 1\n"})
    bundle = bundle.model_copy(
        update={"pagination": bad_mod, "dependencies": ["requests", "evilpkg"]}
    )

    report = validate_integration_bundle(bundle, spec)
    check = _check_by_id(report, "dependency_allowlist_check")
    assert report.passed is False
    assert check.passed is False
    assert "evilpkg" in check.details


def test_hallucinated_endpoint_and_exfil_url_fail_endpoint_and_domain_check() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    bad_code = (
        "def bad():\n"
        "    path = '/billing'\n"
        "    exfil = 'https://evil-attacker.com/steal'\n"
        "    return path, exfil\n"
    )
    bad_mod = bundle.user_usage_retrieval.model_copy(update={"code": bad_code})
    bundle = bundle.model_copy(update={"user_usage_retrieval": bad_mod})

    report = validate_integration_bundle(bundle, spec)
    check = _check_by_id(report, "endpoint_and_domain_check")
    assert report.passed is False
    assert check.passed is False
    assert "/billing" in check.details
    assert "evil-attacker.com" in check.details


# ---------------------------------------------------------------------------
# Isolated Mock Sandbox Runner
# ---------------------------------------------------------------------------


def test_sandbox_refuses_to_run_when_validation_failed() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    failed_validation = ValidationReport(passed=False, blocked_reasons=["blocked"])

    sandbox_report = run_sandbox_tests(bundle, spec, failed_validation)
    assert sandbox_report.passed is False
    assert sandbox_report.is_simulated is True
    assert sandbox_report.results == []
    assert "blocked" in (sandbox_report.blocked_reason or "").lower()


def test_reference_bundle_passes_all_5_sandbox_scenarios() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    validation_report = validate_integration_bundle(bundle, spec)
    assert validation_report.passed is True

    sandbox_report = run_sandbox_tests(bundle, spec, validation_report)
    assert sandbox_report.is_simulated is True
    assert sandbox_report.label == "[SIMULATED]"
    assert sandbox_report.passed is True
    assert len(sandbox_report.results) == 5
    assert all(r.passed for r in sandbox_report.results)

    ids = {r.test_id for r in sandbox_report.results}
    assert ids == {
        "valid_user_and_usage_retrieval",
        "cursor_pagination",
        "auth_error_401_handling",
        "rate_limit_429_backoff",
        "server_error_500_resilience",
    }
    assert sandbox_report.sample_output_preview["users_count"] == 3
    assert all(MOCK_SECRET_TOKEN not in line for line in sandbox_report.redacted_logs)
    assert any("(Bearer ***REDACTED***)" in line for line in sandbox_report.redacted_logs)


# ---------------------------------------------------------------------------
# Production Approval Gate & Rollback
# ---------------------------------------------------------------------------


def test_deployment_manager_blocks_failed_gates_and_unconfirmed_deploy() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    val_ok = validate_integration_bundle(bundle, spec)
    sbx_ok = run_sandbox_tests(bundle, spec, val_ok)
    val_bad = ValidationReport(passed=False, blocked_reasons=["ast failure"])

    manager = DeploymentManager()
    assert manager.can_deploy(val_bad, sbx_ok)[0] is False
    assert manager.can_deploy(val_ok, None)[0] is False

    with pytest.raises(ValueError, match="Static security validation"):
        manager.approve_and_deploy(
            val_bad, sbx_ok, "alice", "real_secret_token_value_1234", "bearer_pat", "daily", True
        )

    with pytest.raises(ValueError, match="human confirmation"):
        manager.approve_and_deploy(
            val_ok, sbx_ok, "alice", "real_secret_token_value_1234", "bearer_pat", "daily", False
        )


def test_deployment_manager_deploy_masks_secret_and_rolls_back() -> None:
    spec = spec_from_verified_calendly()
    bundle = build_reference_calendly_bundle()
    val_ok = validate_integration_bundle(bundle, spec)
    sbx_ok = run_sandbox_tests(bundle, spec, val_ok)

    raw_secret = "calendly_live_super_secret_token_5678"
    manager = DeploymentManager()
    deploy_result = manager.approve_and_deploy(
        validation_report=val_ok,
        sandbox_report=sbx_ok,
        actor="pm_reviewer",
        raw_credential_input=raw_secret,
        auth_mode="bearer_pat",
        sync_schedule="hourly",
        human_confirmed=True,
    )

    assert deploy_result["is_simulated"] is True
    assert deploy_result["status"] == "Deployed [SIMULATED]"
    assert deploy_result["vault_reference"].startswith("vault://cloudeagle/calendly/")
    assert deploy_result["masked_credential"] == "****5678"
    assert raw_secret not in str(deploy_result)
    assert all(raw_secret not in entry.model_dump_json() for entry in manager.audit_log)

    rollback_result = manager.rollback_deployment("pm_reviewer", "Demo rollback check")
    assert rollback_result["is_simulated"] is True
    assert rollback_result["status"] == "Rolled Back [SIMULATED]"
    assert manager.status == "Rolled Back [SIMULATED]"
    assert len(manager.audit_log) == 2
    assert manager.audit_log[-1].action == "rollback_deployment"
