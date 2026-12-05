from abc import ABC, abstractmethod
from typing import Any, Dict


class LLMUnavailableError(RuntimeError):
    """Raised when the configured LLM provider is missing credentials or unreachable."""


class LLMProvider(ABC):
    """Abstract interface for FraudShield LLM reasoning providers."""

    @abstractmethod
    async def analyze_json(self, system_prompt: str, user_payload: str) -> Dict[str, Any]:
        """Run structured JSON analysis and return parsed dictionary."""
