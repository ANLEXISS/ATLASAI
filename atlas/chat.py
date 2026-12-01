"""UI-independent text conversation engine for Atlas."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from .config import Settings
from .fidelity import verify_rewrite
from .llm import LocalModelClient, ModelDecision
from .model_routing import KnowledgeDomain, route_query
from .session_memory import SessionMemory
from .tooling import ToolRegistry
from .user_profile import UserProfile

LOGGER = logging.getLogger(__name__)


def needs_conversation_history(text: str) -> bool:
    """Every non-empty turn may refer to earlier entities without an explicit marker."""
    return bool(text.strip())


@dataclass(frozen=True, slots=True)
class PendingAction:
    user_text: str
    decision: ModelDecision
    tool_name: str
    arguments: dict[str, Any]
    catalog: list[dict[str, Any]]


@dataclass(frozen=True, slots=True)
class ChatResult:
    answer: str
    domain: str
    confidence: float
    reason: str
    memory_messages: int
    confirmation_required: bool = False
    pending_tool: str | None = None
    tool_result: Any | None = None


class ChatEngine:
    """Run one bounded text conversation without desktop or audio dependencies."""

    def __init__(
        self,
        settings: Settings,
        *,
        model: LocalModelClient | None = None,
        tools: ToolRegistry | None = None,
        profile: UserProfile | None = None,
    ) -> None:
        self.settings = settings
        self.profile = profile or UserProfile.load(settings.user_profile_path)
        self.model = model
        if self.model is None and settings.llm_enabled:
            self.model = LocalModelClient(
                settings.llm_base_url,
                settings.llm_model,
                settings.system_prompt_path,
                settings.llm_timeout,
                settings.llm_max_tokens,
                settings.llm_allow_remote,
            )
        if tools is not None:
            self.tools = tools
        else:
            google = None
            if settings.google_enabled:
                from .google_workspace import GoogleWorkspace

                google = GoogleWorkspace(settings.google_credentials_path, settings.google_token_path)
            self.tools = ToolRegistry(google, wikipedia_enabled=settings.wikipedia_enabled)

    def new_memory(self) -> SessionMemory:
        return SessionMemory(
            self.settings.memory_turns,
            self.settings.memory_ttl_seconds,
            self.settings.memory_max_characters,
        )

    def _adapt(self, answer: str, domain: KnowledgeDomain) -> str:
        if (
            self.model is None
            or not self.settings.llm_profile_rendering
            or self.profile == UserProfile()
            or domain is not KnowledgeDomain.GENERAL
            or "```" in answer
        ):
            return answer
        try:
            rewritten = self.model.adapt_response(
                answer,
                self.profile,
                self.settings.llm_profile_model,
            )
            fidelity = verify_rewrite(answer, rewritten)
            if fidelity.accepted:
                return rewritten
            LOGGER.warning("Rejected profile rewrite: %s", fidelity.reason)
        except Exception:
            LOGGER.exception("The profile model could not adapt a web-chat response")
        return answer

    def _summarize_tool(
        self,
        action: PendingAction,
        result: Any,
        memory: SessionMemory,
    ) -> ChatResult:
        if self.model is None:
            raise RuntimeError("The local model is disabled")
        if action.tool_name == "wikipedia_lookup":
            if isinstance(result, dict) and result.get("summary"):
                answer = str(result["summary"]).strip()
                if result.get("url"):
                    answer += f"\n\nSource : {result['url']}"
            else:
                answer = "Je n’ai pas trouvé de source Wikipédia suffisamment précise pour répondre."
            if self.settings.memory_enabled:
                memory.add("assistant", answer)
            return ChatResult(
                answer=answer,
                domain=KnowledgeDomain.GENERAL.value,
                confidence=1.0,
                reason="verified Wikipedia result",
                memory_messages=len(memory),
                tool_result=result,
            )
        try:
            answer = self.model.summarize_tool_result(
                action.user_text,
                action.decision,
                result,
                action.catalog,
                profile=self.profile,
                model=self.settings.llm_model,
            )
        except Exception:
            LOGGER.exception("The model could not summarize a web-chat tool result")
            answer = "L’outil a terminé son travail. Le résultat brut est disponible dans l’interface."
        answer = self._adapt(answer, KnowledgeDomain.GENERAL)
        if self.settings.memory_enabled:
            memory.add("assistant", answer)
        return ChatResult(
            answer=answer,
            domain=KnowledgeDomain.GENERAL.value,
            confidence=1.0,
            reason="tool result",
            memory_messages=len(memory),
            tool_result=result,
        )

    def chat(
        self,
        text: str,
        memory: SessionMemory,
        requested_domain: str = "auto",
    ) -> tuple[ChatResult, PendingAction | None]:
        text = text.strip()
        if not text:
            raise ValueError("Le message ne peut pas être vide")
        if len(text) > 12_000:
            raise ValueError("Le message dépasse la limite de 12000 caractères")
        if requested_domain not in {"auto", "general", "code", "math"}:
            raise ValueError("Le domaine doit être auto, general, code ou math")
        if self.model is None:
            raise RuntimeError("Le modèle local est désactivé")

        routing = route_query(text, self.settings.routing_min_confidence)
        domain = routing.domain
        query = routing.query
        confidence = routing.confidence
        reason = routing.reason
        if requested_domain != "auto":
            domain = KnowledgeDomain(requested_domain)
            query = text
            confidence = 1.0
            reason = "interface override"
        elif self.settings.google_enabled and any(
            word in text.casefold() for word in ("google", "drive", "sheet", "spreadsheet", "contacts")
        ):
            domain = KnowledgeDomain.GENERAL
            confidence = 1.0
            reason = "Google tool request"

        model_name = {
            KnowledgeDomain.GENERAL: self.settings.llm_model,
            KnowledgeDomain.CODE: self.settings.llm_code_model,
            KnowledgeDomain.MATH: self.settings.llm_math_model,
        }[domain]
        catalog = self.tools.catalog() if domain is KnowledgeDomain.GENERAL else []
        history = memory.messages() if self.settings.memory_enabled else None
        decision = self.model.decide(
            query,
            catalog,
            model=model_name,
            profile=self.profile,
            history=history,
            specialty=domain.value,
        )
        if self.settings.memory_enabled:
            memory.add("user", query)

        if decision.kind == "answer":
            answer = self._adapt(decision.message, domain)
            if self.settings.memory_enabled:
                memory.add("assistant", answer)
            return (
                ChatResult(answer, domain.value, confidence, reason, len(memory)),
                None,
            )

        tool = self.tools.get(decision.tool or "")
        arguments = tool.validate(decision.arguments or {})
        action = PendingAction(query, decision, tool.name, arguments, catalog)
        if tool.mutating:
            return (
                ChatResult(
                    answer=decision.message,
                    domain=domain.value,
                    confidence=confidence,
                    reason=reason,
                    memory_messages=len(memory),
                    confirmation_required=True,
                    pending_tool=tool.name,
                ),
                action,
            )

        result = self.tools.execute(tool.name, arguments)
        return self._summarize_tool(action, result, memory), None

    def confirm(
        self,
        action: PendingAction,
        approved: bool,
        memory: SessionMemory,
    ) -> ChatResult:
        if not approved:
            answer = "La modification a été annulée."
            if self.settings.memory_enabled:
                memory.add("assistant", answer)
            return ChatResult(answer, "general", 1.0, "tool declined", len(memory))
        tool = self.tools.get(action.tool_name)
        if not tool.mutating:
            raise ValueError("Cette action ne nécessite pas de confirmation")
        result = self.tools.execute(action.tool_name, action.arguments)
        return self._summarize_tool(action, result, memory)

    @staticmethod
    def serialize_tool_result(result: Any) -> str:
        return json.dumps(result, ensure_ascii=False, default=str)
