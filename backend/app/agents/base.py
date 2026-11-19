"""BaseAgent — the contract every FormSathi agent must follow.

Design principles (mirrors the SENSEI production pattern):
  * One named role per agent.  The agent's identity lives in a Markdown prompt file
    (`app/prompts/<agent_name>/role.md`) that is loaded once at construction time.
  * LLMs write words, validators make decisions.  `_llm_say()` is the ONLY place an
    agent is allowed to call an LLM.  It must always have a `fallback` — so a downed
    or misconfigured model never breaks the user journey.
  * Agents are stateless callables.  Each `node_*` method reads `FormSathiState`,
    runs a deterministic validator, asks the LLM to explain the result in plain
    language, and returns a partial-state update dict.  Nothing is mutated in-place.
  * Provider switching is config, not code.  `get_llm(agent=self.agent_name)` resolves
    the provider from `AGENT_LLM_OVERRIDES` → global `LLM_PROVIDER` → default (Ollama).

Adding a new agent:
  1. Subclass BaseAgent, set `agent_name` and `temperature`.
  2. Add `app/prompts/<agent_name>/role.md` with a `<role>` block.
  3. Write `node_*` methods that call `_llm_say()` for any natural-language output.
  4. Register the nodes in `orchestrator/graph.py`.
"""

import asyncio
from typing import TYPE_CHECKING, Optional

from app.core.logging import logger

if TYPE_CHECKING:
    from langchain_core.language_models.chat_models import BaseChatModel

# Agents that call the LLM time out after this many seconds.
# Individual subclasses may override with a tighter budget.
_DEFAULT_LLM_TIMEOUT = 25

# LLM replies longer than this are clipped to keep state lean.
_MAX_REPLY_CHARS = 700


class BaseAgent:
    """Shared plumbing for all FormSathi agents.

    Subclasses must set:
        agent_name: str   — matches the key in AGENT_LLM_OVERRIDES and the prompts folder
        temperature: float — higher for more creative replies, lower for factual ones
    """

    agent_name: str = "base"
    temperature: float = 0.2
    llm_timeout: int = _DEFAULT_LLM_TIMEOUT

    def __init__(self) -> None:
        self._llm_instance: Optional["BaseChatModel"] = None
        self._role_prompt: Optional[str] = None

    # ── LLM access (lazy, cached) ──────────────────────────────────────────

    @property
    def llm(self) -> "BaseChatModel":
        """Lazy-loaded chat model. Resolved from AGENT_LLM_OVERRIDES or LLM_PROVIDER."""
        if self._llm_instance is None:
            from app.llm import get_llm  # noqa: PLC0415 — avoid circular import at module load

            self._llm_instance = get_llm(temperature=self.temperature, agent=self.agent_name)
        return self._llm_instance

    # ── Role prompt (lazy, cached) ─────────────────────────────────────────

    @property
    def role_prompt(self) -> str:
        """The agent's identity, loaded once from app/prompts/<agent_name>/role.md."""
        if self._role_prompt is None:
            from app.prompts import PromptError, load_prompt  # noqa: PLC0415

            rel = f"{self.agent_name}/role.md"
            try:
                self._role_prompt = load_prompt(rel)
            except PromptError:
                # Graceful fallback: if the role file is missing the agent still works;
                # it just sends the task context without an explicit identity block.
                logger.warning("BaseAgent: role prompt not found for '%s' (%s)", self.agent_name, rel)
                self._role_prompt = ""
        return self._role_prompt

    # ── The one LLM call every agent must use ─────────────────────────────

    async def _llm_say(
        self,
        task: str,
        context: str = "",
        *,
        fallback: str,
        language: str = "English",
    ) -> str:
        """Ask the LLM to write a short natural-language reply.

        Args:
            task:     What this specific turn needs (1-2 sentences, e.g. "Explain eligibility").
            context:  Anonymised situational context (stage, cert type, collected fields).
                      NEVER include names, addresses, income or ID numbers.
            fallback: Returned as-is if the LLM is unavailable, slow, or misconfigured.
            language: Display language (English / Hindi (Devanagari) / Marathi (Devanagari)).

        Returns:
            A short, clipped reply string — always the fallback if anything goes wrong.
        """
        from langchain_core.messages import HumanMessage, SystemMessage  # noqa: PLC0415

        system_parts = []
        if self.role_prompt:
            system_parts.append(self.role_prompt)
        if context:
            system_parts.append(f"<context>\n{context}\n</context>")
        system_parts.append(f"<language>Reply in {language}. Write 1-3 short sentences.</language>")
        system_parts.append(f"<task>\n{task}\n</task>")

        system_text = "\n\n".join(system_parts)

        try:
            response = await asyncio.wait_for(
                self.llm.ainvoke(
                    [
                        SystemMessage(content=system_text),
                        HumanMessage(content=task),
                    ]
                ),
                timeout=self.llm_timeout,
            )
            raw = str(response.content).strip()
            return self._clip(raw)
        except Exception as exc:
            logger.warning(
                "[%s] LLM unavailable (%s); using scripted fallback",
                self.agent_name,
                exc,
            )
            return fallback

    # ── Helpers ────────────────────────────────────────────────────────────

    @staticmethod
    def _clip(text: str) -> str:
        """Trim oversized LLM replies so state stays compact."""
        if len(text) <= _MAX_REPLY_CHARS:
            return text
        return text[:_MAX_REPLY_CHARS].rsplit(" ", 1)[0] + "…"

    @staticmethod
    def _join(*parts: str) -> str:
        """Join non-empty paragraphs with a blank line."""
        return "\n\n".join(p.strip() for p in parts if p and p.strip())
