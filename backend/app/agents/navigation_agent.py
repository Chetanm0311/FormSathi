"""Navigation Agent — guides users to the official Aaple Sarkar portal.

This agent is invoked when:
- The certificate type is ambiguous and the user needs help choosing
- The application draft is approved and the user needs portal guidance
- The user asks how to track their application
"""

from typing import TYPE_CHECKING, Optional

from langchain_core.messages import AIMessage, SystemMessage

from app.agents.state import CertificateType, FormSathiState, WorkflowStep
from app.core.config import settings

if TYPE_CHECKING:
    from langchain_core.language_models.chat_models import BaseChatModel

_PORTAL_URL = "https://aaplesarkar.mahaonline.gov.in/"

_SYSTEM_PROMPT = """You are FormSathi's Navigation Agent.
Your job is to:
1. Help users identify which government certificate they need (Income, Caste, or NCL).
2. Guide users to the Aaple Sarkar portal when their application draft is ready.
3. Explain official application steps in simple language (English, Hindi, or Marathi).

Rules:
- Never fabricate government procedures.
- Always direct users to the official portal: {portal_url}
- Clearly state that FormSathi is NOT a government portal and only assists with preparation.
- Support English, Hindi (Devanagari), and Marathi queries.
""".format(portal_url=_PORTAL_URL)

_SERVICE_MAP = {
    "income": CertificateType.INCOME_CERT,
    "income certificate": CertificateType.INCOME_CERT,
    "उत्पन्न": CertificateType.INCOME_CERT,
    "उत्पन्न प्रमाणपत्र": CertificateType.INCOME_CERT,
    "caste": CertificateType.CASTE_CERT,
    "caste certificate": CertificateType.CASTE_CERT,
    "जात": CertificateType.CASTE_CERT,
    "जात प्रमाणपत्र": CertificateType.CASTE_CERT,
    "ncl": CertificateType.NCL_CERT,
    "non creamy": CertificateType.NCL_CERT,
    "non creamy layer": CertificateType.NCL_CERT,
    "non-creamy layer": CertificateType.NCL_CERT,
    "noncreamilier": CertificateType.NCL_CERT,
    "noncremilear": CertificateType.NCL_CERT,
    "noncreamylayer": CertificateType.NCL_CERT,
}


def detect_certificate_type(message: str) -> CertificateType:
    """Detect certificate type from user message via keyword matching."""
    lower = message.lower().strip()
    for keyword, cert_type in _SERVICE_MAP.items():
        if keyword in lower:
            return cert_type
    return CertificateType.UNKNOWN


class NavigationAgent:
    """Handles service discovery and portal navigation guidance."""

    def __init__(self) -> None:
        self._llm: Optional["BaseChatModel"] = None

    @property
    def llm(self) -> "BaseChatModel":
        if self._llm is None:
            from app.core.llm import get_llm  # noqa: PLC0415
            self._llm = get_llm(temperature=0.3)
        return self._llm

    async def node_identify_service(self, state: FormSathiState) -> dict:
        """Try to identify the requested certificate from the last user message."""
        last_message = state["messages"][-1].content if state.get("messages") else ""
        detected = detect_certificate_type(last_message)

        if detected != CertificateType.UNKNOWN:
            service_name = {
                CertificateType.INCOME_CERT: "Income Certificate",
                CertificateType.CASTE_CERT: "Caste Certificate",
                CertificateType.NCL_CERT: "Non-Creamy Layer Certificate",
            }[detected]
            reply = (
                f"I can help you apply for an **{service_name}** from the Maharashtra "
                f"Revenue Department via Aaple Sarkar. Let me check your eligibility first."
            )
            return {
                "certificate_type": detected.value,
                "current_step": WorkflowStep.SERVICE_IDENTIFIED.value,
                "messages": [AIMessage(content=reply)],
            }

        # Ambiguous — ask LLM to respond with a clarifying question
        messages = [
            SystemMessage(content=_SYSTEM_PROMPT),
            *state["messages"],
        ]
        response = await self.llm.ainvoke(messages)
        return {
            "certificate_type": CertificateType.UNKNOWN.value,
            "current_step": WorkflowStep.GREETING.value,
            "messages": [AIMessage(content=response.content)],
        }

    async def node_guide_portal(self, state: FormSathiState) -> dict:
        """Provide step-by-step portal navigation guidance."""
        cert_type = state.get("certificate_type", "")
        service_names = {
            CertificateType.INCOME_CERT.value: "Income Certificate",
            CertificateType.CASTE_CERT.value: "Caste Certificate",
            CertificateType.NCL_CERT.value: "Non-Creamy Layer Certificate",
        }
        service_name = service_names.get(cert_type, "your certificate")

        guidance = (
            f"Your {service_name} application is ready. Here's how to submit it on Aaple Sarkar:\n\n"
            f"1. Visit: {_PORTAL_URL}\n"
            "2. Click on 'Revenue Department'\n"
            f"3. Select '{service_name}'\n"
            "4. Login or register with your Aadhaar/mobile number\n"
            "5. Fill in the fields using your approved draft\n"
            "6. Upload the documents from your document centre\n"
            "7. Submit and note your application reference number\n\n"
            "⚠️ FormSathi is a preparation assistant, not the official government portal. "
            "Your actual submission happens on Aaple Sarkar."
        )
        return {
            "current_step": WorkflowStep.READY_FOR_PORTAL.value,
            "messages": [AIMessage(content=guidance)],
        }
