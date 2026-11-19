"""Navigation Agent — identifies the required certificate and guides users to the portal.

Two responsibilities with the right tool for each:
  * WHICH certificate → app.validation.service_detection (deterministic keyword match)
    The same message must always map to the same certificate — no ambiguity allowed.
  * APPLY vs QUESTION → LLM intent classifier (structured, one-token response)
    Natural language understanding is exactly what LLMs are built for.

Role prompt: app/prompts/navigation_agent/role.md
Provider:    resolved via AGENT_LLM_OVERRIDES key "navigation", falling back to LLM_PROVIDER
"""

import asyncio

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.agents.base import BaseAgent
from app.agents.state import FormSathiState
from app.core.logging import logger
from app.validation.models import CertificateType, WorkflowStep
from app.validation.service_detection import SERVICE_NAMES, detect_certificate_type

PORTAL_URL = "https://aaplesarkar.mahaonline.gov.in/"

_PORTAL_STEPS_TEMPLATE = (
    "Your {service_name} application is ready. Here's how to submit it on Aaple Sarkar:\n\n"
    "1. Visit: " + PORTAL_URL + "\n"
    "2. Click on 'Revenue Department'\n"
    "3. Select '{service_name}'\n"
    "4. Login or register with your Aadhaar / mobile number\n"
    "5. Fill in the fields using your approved draft\n"
    "6. Upload the documents from your document centre\n"
    "7. Submit and note your application reference number\n\n"
    "⚠️  FormSathi is a preparation assistant, not the official government portal. "
    "Your actual submission happens on Aaple Sarkar."
)

# Intent classifier prompt — expects exactly one word back: APPLY or QUESTION.
_INTENT_SYSTEM = """You classify a citizen's message into one of two intents.

Reply with EXACTLY one word — no punctuation, no explanation:
  APPLY    → the user wants to start or continue a certificate application
  QUESTION → the user is asking a general question about a certificate (eligibility, documents, process, etc.)

Examples:
  "I need an income certificate"          → APPLY
  "income certificate"                    → APPLY
  "mujhe income certificate chahiye"      → APPLY
  "मला जात प्रमाणपत्र हवे आहे"            → APPLY
  "NCL certificate ke liye apply karna"   → APPLY
  "I want to apply for caste certificate" → APPLY
  "what is income certificate?"           → QUESTION
  "how long does it take?"                → QUESTION
  "am i eligible for income certificate?" → QUESTION
  "my income is 18 lakh, am i eligible?"  → QUESTION
  "what documents do I need?"             → QUESTION
  "kya documents chahiye?"                → QUESTION
  "how much does it cost?"                → QUESTION"""


class NavigationAgent(BaseAgent):
    """Handles service discovery, LLM intent classification, and portal navigation."""

    agent_name = "navigation"
    temperature = 0.0   # deterministic — intent classifier needs consistency
    llm_timeout = 10    # fast: expecting a single-word response

    async def _classify_intent(self, message: str) -> str:
        """Ask the LLM: is this APPLY or QUESTION?

        Returns 'APPLY' or 'QUESTION'. Falls back to 'APPLY' on LLM failure
        so we never silently drop a genuine application attempt.
        """
        try:
            response = await asyncio.wait_for(
                self.llm.ainvoke([
                    SystemMessage(content=_INTENT_SYSTEM),
                    HumanMessage(content=message),
                ]),
                timeout=self.llm_timeout,
            )
            # Take only the first word to be safe against multi-word responses
            verdict = str(response.content).strip().upper().split()[0]
            if verdict not in ("APPLY", "QUESTION"):
                logger.warning("[navigation] unexpected intent response %r, defaulting to APPLY", verdict)
                verdict = "APPLY"
        except Exception as exc:
            logger.warning("[navigation] intent classifier unavailable (%s); defaulting to APPLY", exc)
            verdict = "APPLY"

        logger.info("[navigation] intent for %r → %s", message[:80], verdict)
        return verdict

    async def node_identify_service(self, state: FormSathiState) -> dict:
        """Identify the certificate and classify intent.

        Flow:
          1. Cert already known in state → return it unchanged (router decides next step)
          2. Keyword-detect which cert is mentioned
          3. LLM classifies APPLY vs QUESTION
             - APPLY    → set cert_type + SERVICE_IDENTIFIED (workflow starts)
             - QUESTION → LLM answers from official rules, stays at GREETING (no workflow)
          4. No cert detected → LLM asks which one they need
        """
        existing_cert = state.get("certificate_type", CertificateType.UNKNOWN.value)
        if existing_cert and existing_cert != CertificateType.UNKNOWN.value:
            # Already in a workflow — just return current cert so router can proceed
            return {"certificate_type": existing_cert}

        last_message = state["messages"][-1].content if state.get("messages") else ""
        detected = detect_certificate_type(last_message)
        lang = self._lang(state)

        if detected != CertificateType.UNKNOWN:
            service_name = SERVICE_NAMES[detected]
            intent = await self._classify_intent(last_message)

            if intent == "QUESTION":
                # Answer without starting the workflow
                from app.validation.rules import load_rules  # noqa: PLC0415
                rules = load_rules(detected.value)
                elig_descriptions = "; ".join(
                    r["description"] for r in rules.get("eligibility_rules", [])
                )
                rules_context = (
                    f"Certificate: {rules['service_name']}\n"
                    f"Issued by: {rules['designated_officer']}\n"
                    f"Processing time: EXACTLY {rules['time_limit_days']} working days\n"
                    f"Eligibility requirements: {elig_descriptions}\n"
                    f"Portal: {rules['official_portal']}"
                )
                reply = await self._llm_say(
                    task=(
                        f"The user asked a general question about {service_name}. "
                        "Answer it in 2-3 sentences using ONLY the exact facts in the context above — "
                        "do not invent processing times, fees, or procedures not listed. "
                        "End with one short sentence asking if they'd like to start an application."
                    ),
                    context=rules_context,
                    fallback=(
                        f"The {service_name} is issued by the {rules['designated_officer']} "
                        f"and takes {rules['time_limit_days']} working days. "
                        "Would you like to start an application?"
                    ),
                    language=lang,
                )
                # Keep certificate_type as UNKNOWN so the workflow doesn't start
                return {
                    "certificate_type": CertificateType.UNKNOWN.value,
                    "current_step": WorkflowStep.GREETING.value,
                    "messages": [AIMessage(content=reply)],
                }

            # APPLY intent → kick off the workflow
            logger.info("[navigation] starting %s workflow", detected.value)
            scripted = (
                f"I can help you apply for an **{service_name}** from the Maharashtra "
                f"Revenue Department via Aaple Sarkar. Let me check your eligibility first."
            )
            reply = await self._llm_say(
                task=(
                    f"The user wants to apply for a {service_name}. "
                    "Write one welcoming sentence confirming this and saying "
                    "you'll check their eligibility next."
                ),
                fallback=scripted,
                language=lang,
            )
            return {
                "certificate_type": detected.value,
                "current_step": WorkflowStep.SERVICE_IDENTIFIED.value,
                "messages": [AIMessage(content=reply)],
            }

        # No certificate detected — ask which one they need
        logger.info("[navigation] certificate unknown, asking LLM to clarify")
        services_list = ", ".join(SERVICE_NAMES.values())
        reply = await self._llm_say(
            task=(
                "The user's message didn't name a specific certificate. "
                f"Ask ONE short, friendly question to find out which they need: {services_list}."
            ),
            fallback=(
                "I can help you with Income Certificate, Caste Certificate, or "
                "Non-Creamy Layer (NCL) Certificate. Which one do you need?"
            ),
            language=lang,
        )
        return {
            "certificate_type": CertificateType.UNKNOWN.value,
            "current_step": WorkflowStep.GREETING.value,
            "messages": [AIMessage(content=reply)],
        }

    async def node_guide_portal(self, state: FormSathiState) -> dict:
        """Provide step-by-step portal navigation guidance."""
        cert_type = state.get("certificate_type", "")
        service_names = {code.value: name for code, name in SERVICE_NAMES.items()}
        service_name = service_names.get(cert_type, "your certificate")
        scripted = _PORTAL_STEPS_TEMPLATE.format(service_name=service_name)

        reply = await self._llm_say(
            task=(
                f"The {service_name} application draft is ready. "
                "Give the user 4-6 numbered steps to submit it on the Aaple Sarkar portal. "
                "Remind them that FormSathi is NOT the government portal."
            ),
            fallback=scripted,
            language=self._lang(state),
        )
        return {
            "current_step": WorkflowStep.READY_FOR_PORTAL.value,
            "messages": [AIMessage(content=reply)],
        }

    @staticmethod
    def _lang(state: FormSathiState) -> str:
        _LANG_NAMES = {
            "en": "English",
            "hi": "Hindi (Devanagari)",
            "mr": "Marathi (Devanagari)",
        }
        return _LANG_NAMES.get(state.get("language", "en"), "English")
