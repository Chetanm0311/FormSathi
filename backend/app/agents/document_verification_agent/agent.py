"""Document verification agent.

When a citizen uploads a document in the chat, this agent runs the pipeline:

  1. READ      OCR the file (PaddleOCR, via DocumentService).      <- agent work
  2. VALIDATE  app.validation.identity decides VERIFIED / NEEDS_REVIEW / MISMATCH.
  3. EXPLAIN   Tell the citizen what happened, in their language.   <- agent work

The decision in step 2 is deterministic and lives in app/validation, not here. The agent
never decides; it feeds the validator and words the result. No LLM is involved, so the
applicant's name never leaves our system.
"""

from string import capwords
from typing import TYPE_CHECKING, Any, Optional

from app.validation.identity import (  # noqa: F401  (re-exported for callers)
    MISMATCH,
    NEEDS_REVIEW,
    VERIFIED,
    DocumentVerdict,
    verify_document,
)

if TYPE_CHECKING:  # only for type hints; keeps this module importable without the app
    from app.models.document import UserDocument

# ── What the citizen is told ──────────────────────────────────────────────────

_MESSAGES = {
    "en": {
        "verified": "✅ I read your {doc} and the name on it matches your application.",
        "unreadable": (
            "⚠️ I couldn't read this {doc} clearly, so I couldn't check the name on it. It's "
            "attached and an officer will check it by hand. A sharp, well-lit photo or the "
            "original PDF works best."
        ),
        "name_unclear": (
            "⚠️ I couldn't clearly find the name “{name}” on this {doc}. It's attached, but "
            "an officer will check it. Please make sure it is your own document."
        ),
        "wrong_type": (
            "⚠️ This doesn't look like a {doc}. It's attached, but an officer will check it. "
            "If you picked the wrong type, remove it and upload it again under the right one."
        ),
        "mismatch": (
            "❌ The name on this {doc} doesn't match “{name}”, so I haven't attached it. "
            "Please upload your own document."
        ),
    },
    "hi": {
        "verified": "✅ मैंने आपका {doc} पढ़ लिया है और उस पर लिखा नाम आपके आवेदन से मेल खाता है।",
        "unreadable": (
            "⚠️ मैं यह {doc} साफ़ नहीं पढ़ पाया, इसलिए इसका नाम जाँच नहीं सका। यह संलग्न है और "
            "अधिकारी इसे हाथ से जाँचेंगे। साफ़ रोशनी में खींची गई तस्वीर या मूल PDF सबसे अच्छा रहता है।"
        ),
        "name_unclear": (
            "⚠️ मुझे इस {doc} पर नाम “{name}” साफ़ नहीं दिखा। यह संलग्न है, लेकिन अधिकारी इसे "
            "जाँचेंगे। कृपया सुनिश्चित करें कि यह आपका ही दस्तावेज़ है।"
        ),
        "wrong_type": (
            "⚠️ यह {doc} जैसा नहीं लगता। यह संलग्न है, लेकिन अधिकारी इसे जाँचेंगे। अगर आपने गलत "
            "प्रकार चुना है तो इसे हटाकर सही प्रकार के साथ दोबारा अपलोड करें।"
        ),
        "mismatch": (
            "❌ इस {doc} पर लिखा नाम “{name}” से मेल नहीं खाता, इसलिए मैंने इसे संलग्न नहीं किया। "
            "कृपया अपना ही दस्तावेज़ अपलोड करें।"
        ),
    },
    "mr": {
        "verified": "✅ मी तुमचे {doc} वाचले आणि त्यावरील नाव तुमच्या अर्जाशी जुळते.",
        "unreadable": (
            "⚠️ मला हे {doc} स्पष्ट वाचता आले नाही, त्यामुळे त्यावरील नाव तपासता आले नाही. ते जोडले "
            "आहे आणि अधिकारी ते हाताने तपासतील. स्पष्ट प्रकाशातील फोटो किंवा मूळ PDF सर्वोत्तम."
        ),
        "name_unclear": (
            "⚠️ या {doc} वर मला “{name}” हे नाव स्पष्ट दिसले नाही. ते जोडले आहे, पण अधिकारी ते "
            "तपासतील. कृपया हे तुमचेच कागदपत्र असल्याची खात्री करा."
        ),
        "wrong_type": (
            "⚠️ हे {doc} सारखे दिसत नाही. ते जोडले आहे, पण अधिकारी ते तपासतील. चुकीचा प्रकार "
            "निवडला असल्यास ते काढून योग्य प्रकारासह पुन्हा अपलोड करा."
        ),
        "mismatch": (
            "❌ या {doc} वरील नाव “{name}” शी जुळत नाही, म्हणून मी ते जोडले नाही. कृपया तुमचेच "
            "कागदपत्र अपलोड करा."
        ),
    },
}


def verdict_message(
    verdict: DocumentVerdict, lang: str, document_type: str, applicant_name: Optional[str]
) -> str:
    """The sentence shown to the citizen in the chat for this verdict."""
    if verdict.status == VERIFIED:
        key = "verified"
    elif verdict.status == MISMATCH:
        key = "mismatch"
    else:
        key = verdict.reason if verdict.reason in ("unreadable", "name_unclear", "wrong_type") else "name_unclear"
    table = _MESSAGES.get(lang) or _MESSAGES["en"]
    return table[key].format(doc=capwords(document_type.lower()), name=(applicant_name or "").strip())


# ── The agent ─────────────────────────────────────────────────────────────────


class DocumentVerificationAgent:
    """Runs the whole pipeline for one stored document."""

    async def run(
        self, doc: "UserDocument", applicant_name: Optional[str]
    ) -> tuple[dict[str, Any], float, DocumentVerdict]:
        """OCR the document and judge it. Never raises: a failure becomes "unreadable".

        Returns (extracted_fields, ocr_confidence, verdict).
        """
        from app.core.logging import logger
        from app.services.document_service import DocumentService

        fields: dict[str, Any] = {}
        confidence = 0.0
        try:
            extraction = await DocumentService().extract(doc)
            fields = extraction.extracted_fields or {}
            confidence = extraction.confidence or 0.0
        except Exception as exc:  # OCR missing or crashed: the document is still accepted
            logger.warning("Verification: OCR step failed for %s: %s", doc.id, exc)

        verdict = verify_document(
            doc.document_type, fields.get("full_text", ""), confidence, applicant_name
        )
        logger.info(
            "Verification: doc=%s type=%s -> %s (%s, name=%s, ocr=%.2f)",
            doc.id,
            doc.document_type,
            verdict.status,
            verdict.reason,
            verdict.name_match,
            confidence,
        )
        return fields, confidence, verdict
