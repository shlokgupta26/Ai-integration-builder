"""Production approval gate, credential vault reference, simulated deployment, and audit log."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from src.schemas import AuditEntry, SandboxReport, ValidationReport

DeploymentStatus = Literal[
    "Draft",
    "Sandbox Verified",
    "Deployed [SIMULATED]",
    "Rolled Back [SIMULATED]",
]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _create_vault_reference(raw_secret: str) -> tuple[str, str]:
    """Convert raw credential into a non-reversible vault URI and masked preview."""
    cleaned = raw_secret.strip()
    short_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:12]
    vault_ref = f"vault://cloudeagle/calendly/{short_hash}"
    masked = "****" if len(cleaned) <= 4 else f"****{cleaned[-4:]}"
    return vault_ref, masked


class DeploymentManager:
    """Manages approval gates, simulated deployments, rollbacks, and audit logging."""

    def __init__(
        self,
        version: str = "v1.0.0",
        auth_mode: str = "bearer_pat",
        sync_schedule: str = "daily",
    ) -> None:
        self.audit_log: list[AuditEntry] = []
        self.status: DeploymentStatus = "Draft"
        self.version: str = version
        self.vault_reference: Optional[str] = None
        self.masked_credential: Optional[str] = None
        self.auth_mode: str = auth_mode
        self.sync_schedule: str = sync_schedule
        self.deployed_at: Optional[str] = None

    def record_event(
        self,
        actor: str,
        action: str,
        status: str,
        details: str,
    ) -> AuditEntry:
        """Append an immutable timestamped AuditEntry (never stores raw secrets)."""
        entry = AuditEntry(
            timestamp=_utc_now_iso(),
            actor=actor.strip() or "system",
            action=action,
            status=status,
            label="[SIMULATED]",
            details=details,
        )
        self.audit_log.append(entry)
        return entry

    def can_deploy(
        self,
        validation_report: Optional[ValidationReport],
        sandbox_report: Optional[SandboxReport],
    ) -> tuple[bool, str]:
        """Allow deployment only when both static security validation and sandbox tests pass."""
        if validation_report is None or not validation_report.passed:
            return False, "Static security validation has not passed."
        if sandbox_report is None or not sandbox_report.passed:
            return False, "Mock sandbox verification has not passed."
        return True, "All static security and sandbox gates passed."

    def approve_and_deploy(
        self,
        validation_report: Optional[ValidationReport],
        sandbox_report: Optional[SandboxReport],
        actor: str,
        raw_credential_input: str,
        auth_mode: str,
        sync_schedule: str,
        human_confirmed: bool,
    ) -> dict[str, Any]:
        """Approve gates, vault-reference the credential, and perform a simulated deployment."""
        allowed, reason = self.can_deploy(validation_report, sandbox_report)
        if not allowed:
            self.record_event(actor, "deploy_blocked", "blocked", reason)
            raise ValueError(f"Deployment blocked: {reason}")

        if not human_confirmed:
            msg = "Explicit human confirmation is required before deployment."
            self.record_event(actor, "deploy_blocked", "blocked", msg)
            raise ValueError(msg)

        if not isinstance(raw_credential_input, str) or not raw_credential_input.strip():
            msg = "Credential input must be non-empty."
            self.record_event(actor, "deploy_blocked", "blocked", msg)
            raise ValueError(msg)

        vault_ref, masked = _create_vault_reference(raw_credential_input)
        del raw_credential_input

        self.vault_reference = vault_ref
        self.masked_credential = masked
        self.auth_mode = auth_mode.strip() or self.auth_mode
        self.sync_schedule = sync_schedule.strip() or self.sync_schedule
        self.deployed_at = _utc_now_iso()
        self.status = "Deployed [SIMULATED]"

        self.record_event(
            actor=actor,
            action="approve_and_deploy",
            status=self.status,
            details=(
                f"Deployed {self.version} with vault reference {vault_ref} "
                f"(credential {masked}), auth_mode={self.auth_mode}, schedule={self.sync_schedule}."
            ),
        )

        return {
            "is_simulated": True,
            "label": "[SIMULATED]",
            "status": self.status,
            "version": self.version,
            "vault_reference": self.vault_reference,
            "masked_credential": self.masked_credential,
            "auth_mode": self.auth_mode,
            "sync_schedule": self.sync_schedule,
            "deployed_at": self.deployed_at,
            "rate_limit_headroom": "499 / 500 RPM",
            "error_rate": "0.0%",
        }

    def rollback_deployment(self, actor: str, reason: str) -> dict[str, Any]:
        """Roll back an active simulated deployment and record the audit trail."""
        if self.status != "Deployed [SIMULATED]":
            msg = f"Rollback is only allowed from 'Deployed [SIMULATED]' state (current: '{self.status}')."
            self.record_event(actor, "rollback_blocked", "blocked", msg)
            raise ValueError(msg)

        clean_reason = reason.strip() or "Manual operator rollback"
        rolled_back_at = _utc_now_iso()
        self.status = "Rolled Back [SIMULATED]"

        self.record_event(
            actor=actor,
            action="rollback_deployment",
            status=self.status,
            details=f"Rolled back {self.version}. Reason: {clean_reason}",
        )

        return {
            "is_simulated": True,
            "label": "[SIMULATED]",
            "status": self.status,
            "version": self.version,
            "vault_reference": self.vault_reference,
            "reason": clean_reason,
            "rolled_back_at": rolled_back_at,
        }
