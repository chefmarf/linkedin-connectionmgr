from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass(slots=True)
class ConnectionRequest:
    """Serializable representation of a pending LinkedIn connection request."""

    profile_id: str
    full_name: str
    profile_url: str
    headline: Optional[str] = None
    location: Optional[str] = None
    company: Optional[str] = None
    note: Optional[str] = None
    message: Optional[str] = None
    invited_at: Optional[datetime] = None
    mutual_connections: Optional[int] = None
    shared_connections: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        if self.invited_at:
            data["invited_at"] = self.invited_at.isoformat()
        return data


@dataclass(slots=True)
class Decision:
    """Outcome of evaluating a connection request against the rule engine."""

    action: str
    rule_name: Optional[str] = None
    rule_description: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def describe(self) -> str:
        if self.rule_name:
            return f"{self.action} (rule: {self.rule_name})"
        return self.action
