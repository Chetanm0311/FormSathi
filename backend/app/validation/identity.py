"""Identity validation: does an uploaded document belong to this applicant?

Pure functions over text that OCR has already produced. No I/O, no LLM, no randomness.

Steps:
  CLASSIFY  does the text look like the document type the citizen said it is?
  MATCH     does the name on it belong to the applicant?
  DECIDE    VERIFIED, NEEDS_REVIEW or MISMATCH.

The outcome is deliberately cautious, because OCR is imperfect (blurry photos, Devanagari
text, creased paper):

  * MISMATCH is only returned for personal ID documents (Aadhaar, PAN, Voter ID...) that
    OCR read confidently and where NONE of the applicant's name appears. Those are rejected.
  * Anything doubtful becomes NEEDS_REVIEW: the document is attached, the citizen is told
    why, and the reviewing officer sees the warning. Address and income proofs are never
    rejected on a name difference, since a bill or ration card is often in a parent's or
    spouse's name.
"""

import re
from difflib import SequenceMatcher
from typing import Optional

from pydantic import BaseModel

VERIFIED = "VERIFIED"
NEEDS_REVIEW = "NEEDS_REVIEW"
MISMATCH = "MISMATCH"

# Below this OCR confidence (or with fewer words than this) the text is mostly noise.
MIN_OCR_CONFIDENCE = 0.40
MIN_READABLE_WORDS = 5
# A document is only rejected when OCR was clearly good.
MISMATCH_MIN_CONFIDENCE = 0.80
MISMATCH_MIN_WORDS = 8
# How similar two words must be to count as the same name despite an OCR slip.
_FUZZY_RATIO = 0.84

_WORD = re.compile(r"[a-z]+")
_TITLES = {"shri", "shree", "smt", "sau", "mr", "mrs", "ms", "miss", "dr"}


class DocumentVerdict(BaseModel):
    status: str  # VERIFIED | NEEDS_REVIEW | MISMATCH
    reason: str  # ok | unreadable | name_unclear | name_mismatch | wrong_type
    name_match: str  # full | partial | none | unknown
    type_match: Optional[bool] = None  # None = no signature known for this document type
    ocr_confidence: float = 0.0


# ── Name matching ─────────────────────────────────────────────────────────────


def _name_tokens(name: Optional[str]) -> list[str]:
    tokens = [w for w in _WORD.findall((name or "").lower()) if len(w) >= 2 and w not in _TITLES]
    return list(dict.fromkeys(tokens))  # unique, order kept


def _word_present(token: str, words: set[str]) -> bool:
    if token in words:
        return True
    if len(token) < 4:  # too short to match loosely without false positives
        return False
    return any(
        abs(len(w) - len(token)) <= 2 and SequenceMatcher(None, token, w).ratio() >= _FUZZY_RATIO
        for w in words
    )


def match_name(applicant_name: Optional[str], text: str) -> str:
    """How well the applicant's name appears in the OCR text.

    "full"     all of the name, or all but one part for longer names (documents often drop a
               middle name, so "Ramesh Kumar Patil" matches a card saying "Ramesh Patil")
    "partial"  some parts only, e.g. just the surname (could be a relative)
    "none"     no part of it
    "unknown"  the name can't be compared (empty, or not written in English letters)
    """
    tokens = _name_tokens(applicant_name)
    if not tokens:
        return "unknown"
    words = set(_WORD.findall((text or "").lower()))
    matched = sum(1 for tok in tokens if _word_present(tok, words))
    needed = min(len(tokens), max(2, len(tokens) - 1))
    if matched >= needed:
        return "full"
    return "partial" if matched else "none"


# ── Document type ─────────────────────────────────────────────────────────────

# (pattern on the document type the citizen chose, pattern that should appear in the text)
_TYPE_SIGNATURES = [
    (r"aadhaar|aadhar", r"aadhaar|aadhar|uidai|unique identification|\b\d{4}\s\d{4}\s\d{4}\b"),
    (r"\bpan\b", r"permanent account number|income tax department|\b[a-z]{5}\d{4}[a-z]\b"),
    (r"voter", r"election commission|elector|\bepic\b|voter"),
    (r"passport", r"passport|republic of india|p<ind"),
    (r"driver|driving", r"driving licen[cs]e|motor vehicle|transport|union of india"),
    (r"electricity", r"electricity|mahavitaran|msedcl|\bkwh\b|consumer"),
    (r"ration", r"ration|civil supplies|public distribution|food"),
    (r"mnrega|job card", r"mahatma gandhi|nrega|job card|employment guarantee"),
]

# Personal ID documents: the name on them must be the applicant's own.
_IDENTITY_DOC = re.compile(
    r"aadhaar|aadhar|\bpan\b|passport|voter|driver|driving|mnrega|job card|identity card",
    re.IGNORECASE,
)


def check_document_type(document_type: str, text: str) -> Optional[bool]:
    """True / False if we know what this document type looks like, None if we don't."""
    for type_pattern, text_pattern in _TYPE_SIGNATURES:
        if re.search(type_pattern, document_type, re.IGNORECASE):
            return bool(re.search(text_pattern, text, re.IGNORECASE))
    return None


def is_identity_document(document_type: str) -> bool:
    return bool(_IDENTITY_DOC.search(document_type))


# ── The decision ──────────────────────────────────────────────────────────────


def verify_document(
    document_type: str,
    text: Optional[str],
    confidence: float,
    applicant_name: Optional[str],
) -> DocumentVerdict:
    """Decide what to do with one uploaded document. Pure function: no I/O."""
    text = text or ""
    confidence = round(float(confidence or 0.0), 2)
    words = [w for w in _WORD.findall(text.lower()) if len(w) >= 3]

    if confidence < MIN_OCR_CONFIDENCE or len(words) < MIN_READABLE_WORDS:
        return DocumentVerdict(
            status=NEEDS_REVIEW, reason="unreadable", name_match="unknown", ocr_confidence=confidence
        )

    name_match = match_name(applicant_name, text)
    type_match = check_document_type(document_type, text)
    common = {"name_match": name_match, "type_match": type_match, "ocr_confidence": confidence}

    if (
        name_match == "none"
        and is_identity_document(document_type)
        and confidence >= MISMATCH_MIN_CONFIDENCE
        and len(words) >= MISMATCH_MIN_WORDS
    ):
        return DocumentVerdict(status=MISMATCH, reason="name_mismatch", **common)
    if type_match is False:
        return DocumentVerdict(status=NEEDS_REVIEW, reason="wrong_type", **common)
    if name_match == "full":
        return DocumentVerdict(status=VERIFIED, reason="ok", **common)
    return DocumentVerdict(status=NEEDS_REVIEW, reason="name_unclear", **common)
