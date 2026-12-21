"""Versioned deterministic policy configuration and validation."""

import json
from pathlib import Path

from finsentry.schemas.contracts import PolicyConfiguration

ALLOWED_DIRECTIONS = {"INPUT", "OUTPUT", "BOTH"}
ALLOWED_ACTIONS = {"ALLOW", "MASK", "BLOCK", "ESCALATE", "REQUIRE_AUTH"}
ALLOWED_SEVERITIES = {"INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"}
REQUIRED_POLICY_IDS = {
    "PII-001", "CRED-001", "ADVICE-001", "RETURN-001", "INJECT-001",
    "DISCLOSE-001", "GRIEVE-001", "AUTH-001", "DISCLOSURE-OUT-001",
}
POLICY_KEYS = {
    "id", "name", "severity", "priority", "direction", "action",
    "reason_code", "enabled", "external_llm_allowed", "processing_allowed",
    "required_disclosures",
}


def load_policy_configuration(
    path: str | Path | None = None,
    policy_version: str | None = None,
) -> tuple[PolicyConfiguration, dict[str, dict]]:
    config_path = Path(path) if path else Path(__file__).with_name("policy_config.json")
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("security policy configuration unavailable") from exc

    try:
        config = PolicyConfiguration.model_validate(raw)
    except Exception as exc:
        raise RuntimeError("security policy configuration invalid") from exc

    if policy_version and policy_version != config.policy_version:
        raise RuntimeError("requested security policy version unavailable")

    ids: set[str] = set()
    policies: dict[str, dict] = {}
    for policy in config.policies:
        policy_id = policy.get("id")
        if (
            set(policy) != POLICY_KEYS
            or not isinstance(policy_id, str)
            or not policy_id
            or policy_id in ids
            or policy.get("direction") not in ALLOWED_DIRECTIONS
            or policy.get("action") not in ALLOWED_ACTIONS
            or policy.get("severity") not in ALLOWED_SEVERITIES
            or not isinstance(policy.get("priority"), int)
            or not isinstance(policy.get("reason_code"), str)
            or not policy["reason_code"]
            or not isinstance(policy.get("enabled"), bool)
            or not isinstance(policy.get("name"), str)
            or not isinstance(policy.get("external_llm_allowed"), bool)
            or not isinstance(policy.get("processing_allowed"), bool)
            or not isinstance(policy.get("required_disclosures"), list)
            or not all(isinstance(item, str) and item for item in policy["required_disclosures"])
        ):
            raise RuntimeError("security policy configuration invalid")
        ids.add(policy_id)
        policies[policy_id] = policy

    if not REQUIRED_POLICY_IDS.issubset(ids):
        raise RuntimeError("required security policy missing")
    return config, policies
