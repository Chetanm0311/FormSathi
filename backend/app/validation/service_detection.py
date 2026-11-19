"""Which certificate is the citizen asking for? Keyword matching, no LLM.

Deterministic on purpose: the answer decides which rules apply to the applicant, so the
same message must always lead to the same certificate. When nothing matches, the result is
UNKNOWN and the chat asks the citizen to choose.
"""

from app.validation.models import CertificateType

# Order matters: more specific / explicit keywords first.
# "ncl" before "income" prevents "my family income is …" in an NCL message from matching income cert.
_SERVICE_MAP = {
    # NCL — explicit certificate name or abbreviation
    "ncl certificate": CertificateType.NCL_CERT,
    "ncl": CertificateType.NCL_CERT,
    "non creamy layer": CertificateType.NCL_CERT,
    "non-creamy layer": CertificateType.NCL_CERT,
    "non creamy": CertificateType.NCL_CERT,
    "noncreamilier": CertificateType.NCL_CERT,
    "noncremilear": CertificateType.NCL_CERT,
    "noncreamylayer": CertificateType.NCL_CERT,
    "ओबीसी नॉन क्रीमी लेयर": CertificateType.NCL_CERT,
    # Caste — explicit certificate name
    "caste certificate": CertificateType.CASTE_CERT,
    "caste": CertificateType.CASTE_CERT,
    "जात प्रमाणपत्र": CertificateType.CASTE_CERT,
    "जात": CertificateType.CASTE_CERT,
    # Income — must come last so "income" inside an NCL message isn't mis-detected
    "income certificate": CertificateType.INCOME_CERT,
    "income": CertificateType.INCOME_CERT,
    "उत्पन्न प्रमाणपत्र": CertificateType.INCOME_CERT,
    "उत्पन्न": CertificateType.INCOME_CERT,
}

SERVICE_NAMES = {
    CertificateType.INCOME_CERT: "Income Certificate",
    CertificateType.CASTE_CERT: "Caste Certificate",
    CertificateType.NCL_CERT: "Non-Creamy Layer Certificate",
}


def detect_certificate_type(message: str) -> CertificateType:
    """Detect the certificate type from a user message via keyword matching."""
    lower = message.lower().strip()
    for keyword, cert_type in _SERVICE_MAP.items():
        if keyword in lower:
            return cert_type
    return CertificateType.UNKNOWN
