from __future__ import annotations

from typing import Any, Dict, Iterable, Tuple

from simpleeval import SimpleEval, InvalidExpression, NameNotDefined

from .config import CriteriaConfig, RuleConfig
from .models import ConnectionRequest, Decision


def _normalize_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def contains_any(haystack: Any, needles: Iterable[str]) -> bool:
    haystack_norm = _normalize_text(haystack).lower()
    return any(term.lower() in haystack_norm for term in needles)


def contains_all(haystack: Any, needles: Iterable[str]) -> bool:
    haystack_norm = _normalize_text(haystack).lower()
    return all(term.lower() in haystack_norm for term in needles)


class CriteriaEngine:
    """Evaluate connection requests against configured rules."""

    def __init__(self, config: CriteriaConfig) -> None:
        self.config = config

    def evaluate(self, request: ConnectionRequest) -> Decision:
        profile_dict = request.to_dict()
        base_context: Dict[str, Any] = {
            "profile": profile_dict,
            "parameters": self.config.parameters,
            "contains_any": contains_any,
            "contains_all": contains_all,
            "len": len,
            "min": min,
            "max": max,
        }

        for rule in self.config.rules:
            if self._rule_matches(rule, base_context):
                return Decision(
                    action=rule.action,
                    rule_name=rule.name,
                    rule_description=rule.description,
                    metadata=rule.metadata,
                )

        return Decision(action=self.config.default_action)

    def _rule_matches(self, rule: RuleConfig, base_context: Dict[str, Any]) -> bool:
        evaluator = SimpleEval()
        evaluator.names = dict(base_context)
        try:
            result = evaluator.eval(rule.when)
        except (InvalidExpression, NameNotDefined) as exc:
            msg = f"Failed evaluating rule '{rule.name}': {exc}"
            raise ValueError(msg) from exc
        except Exception as exc:  # pragma: no cover - defensive safety
            msg = f"Unexpected error evaluating rule '{rule.name}': {exc}"
            raise RuntimeError(msg) from exc

        return bool(result)

    def explain(self, request: ConnectionRequest) -> Tuple[Decision, Dict[str, Any]]:
        """Return the decision plus evaluation context for debugging."""

        profile_dict = request.to_dict()
        base_context: Dict[str, Any] = {
            "profile": profile_dict,
            "parameters": self.config.parameters,
            "contains_any": contains_any,
            "contains_all": contains_all,
        }

        decision = self.evaluate(request)
        return decision, base_context
