from dataclasses import dataclass


@dataclass
class PolicyDecision:
    action: str  # "auto_save" | "require_approval"
    reason: str


class PolicyEngine:
    """Classifies a proposed memory and decides whether it can be auto-saved
    or must wait for explicit Executive / Chief-of-Staff approval."""

    def classify(
        self,
        memory_class: str,
        content: str,
        linked_entities: list,
    ) -> PolicyDecision:
        # Sensitive entity check — always require approval
        for entity in linked_entities:
            if str(entity).startswith("sensitive:"):
                return PolicyDecision("require_approval", "Sensitive entity detected")

        if memory_class == "session":
            return PolicyDecision("auto_save", "Bounded session context")

        if memory_class == "personal":
            if len(content) < 200:
                return PolicyDecision("auto_save", "Low-risk personal fact")
            return PolicyDecision("require_approval", "Detailed personal memory")

        if memory_class == "task":
            return PolicyDecision("auto_save", "Operational task, low-risk")

        if memory_class in ("project", "org", "external_research"):
            return PolicyDecision(
                "require_approval",
                f"{memory_class} memories require explicit approval",
            )

        return PolicyDecision("require_approval", "Default safe fallback")


policy_engine = PolicyEngine()
