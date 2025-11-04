from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator


class RuleConfig(BaseModel):
    """Configuration for a single decision rule."""

    name: str
    action: Literal["accept", "reject", "ignore", "review", "message"]
    when: str
    priority: int = Field(100, ge=0, description="Lower numbers run earlier")
    description: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("when")
    @classmethod
    def validate_when_clause(cls, value: str) -> str:
        if not value.strip():
            msg = "Rule 'when' expression must not be empty"
            raise ValueError(msg)
        return value


class CriteriaConfig(BaseModel):
    """Top-level configuration for the connection request agent."""

    version: int = Field(1, description="Schema version")
    default_action: Literal["accept", "reject", "ignore", "review"] = "review"
    dry_run: bool = Field(
        True,
        description=(
            "When true, do not perform LinkedIn actions—only log what would "
            "happen."
        ),
    )
    parameters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Custom variables accessible inside rule expressions",
    )
    rules: List[RuleConfig] = Field(default_factory=list)
    message_template: Optional[str] = Field(
        default=None,
        description="Optional template to send when action == 'message'",
    )

    @field_validator("rules")
    @classmethod
    def ensure_unique_rule_names(cls, rules: List[RuleConfig]) -> List[RuleConfig]:
        names = set()
        for rule in rules:
            if rule.name in names:
                msg = f"Duplicate rule name detected: {rule.name}"
                raise ValueError(msg)
            names.add(rule.name)
        return sorted(rules, key=lambda item: item.priority)


def load_criteria_config(path: Path | str) -> CriteriaConfig:
    """Load YAML configuration from *path* into a ``CriteriaConfig`` instance."""

    raw_path = Path(path)
    if not raw_path.exists():
        msg = f"Criteria configuration file not found: {raw_path}"
        raise FileNotFoundError(msg)

    with raw_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}

    try:
        return CriteriaConfig.model_validate(data)
    except ValidationError as exc:  # pragma: no cover - structured error output
        header = f"Invalid criteria configuration: {raw_path}"
        raise ValueError(f"{header}\n{exc}") from exc
