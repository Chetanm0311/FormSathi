"""Building blocks for the guided chat flow.

This module has NO dependency on the LLM, the database or the agents, so it is
cheap to unit test. It contains:

  * which details each certificate needs, and in what order to ask for them
  * parsers that turn a free-text answer into a clean value (or None if unreadable)
  * the user-facing copy in English, Hindi and Marathi

Why parsers instead of asking the LLM to extract fields? The application is later
submitted, so each stored value must be predictable and checkable. A small
deterministic parser either understands an answer or says so, and the chat then
re-asks — it never silently stores a hallucinated value.
"""

import re
from dataclasses import dataclass
from typing import Any, Callable, Optional

LANGS = ("en", "hi", "mr")
DEFAULT_LANG = "en"


def normalize_lang(code: Optional[str]) -> str:
    return code if code in LANGS else DEFAULT_LANG


# ── Text helpers ──────────────────────────────────────────────────────────────

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

# Matched as a prefix, followed by whitespace / punctuation / end. (We avoid \b because
# Devanagari words often end in a vowel sign, which regex does not treat as a word char.)
_QUESTION_START = re.compile(
    r"^\s*(?:what|why|how|when|where|which|who|whom|can you|could you|"
    r"kya|kaise|kyun|kyon|kab|kahan|kay|kasa|kase|kuthe|kadhi|kon|"
    r"क्या|कैसे|क्यों|कब|कहाँ|कहां|कौन|काय|कसे|कसा|कुठे|कधी|कोण)(?=[\s?.,!]|$)",
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[\s,.;:!?()\"'/\\-]+", text.lower()) if t]


def looks_like_question(text: str) -> bool:
    """True if the user is asking something rather than answering the question put to them."""
    return "?" in text or "？" in text or bool(_QUESTION_START.match(text))


def _titlecase(text: str) -> str:
    # Only touch plain-ASCII text; Devanagari has no letter case.
    return text.title() if text.isascii() else text


def _inr(amount: float) -> str:
    """Format a rupee amount with Indian digit grouping: 450000 -> ₹4,50,000."""
    s = str(int(round(amount)))
    if len(s) <= 3:
        return f"₹{s}"
    head, tail = s[:-3], s[-3:]
    head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
    return f"₹{head},{tail}"


# ── Parsers: text -> value, or None when the answer can't be understood ───────

_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
    # Union territories
    "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir",
    "Ladakh", "Lakshadweep", "Puducherry",
]
_STATE_ALIASES = {
    "orissa": "Odisha",
    "new delhi": "Delhi",
    "pondicherry": "Puducherry",
    "महाराष्ट्र": "Maharashtra",
    "गुजरात": "Gujarat",
    "कर्नाटक": "Karnataka",
    "मध्य प्रदेश": "Madhya Pradesh",
    "उत्तर प्रदेश": "Uttar Pradesh",
    "राजस्थान": "Rajasthan",
    "दिल्ली": "Delhi",
    "गोवा": "Goa",
    "तेलंगाना": "Telangana",
    "आंध्र प्रदेश": "Andhra Pradesh",
    "पंजाब": "Punjab",
    "हरियाणा": "Haryana",
    "बिहार": "Bihar",
}
# Longest names first so "Madhya Pradesh" is tried before any shorter overlap.
_STATE_LOOKUP = sorted(
    [(s.lower(), s) for s in _STATES] + list(_STATE_ALIASES.items()),
    key=lambda pair: -len(pair[0]),
)


def parse_state(text: str) -> Optional[str]:
    s = _clean(text).lower()
    if looks_like_question(s):
        return None
    if s == "mh":
        return "Maharashtra"
    for name, canonical in _STATE_LOOKUP:
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", s):
            return canonical
    return None


_NOT_TEXT = re.compile(r"[\d@#$%^&*()=+\[\]{}<>|\\/;:!_]")


def parse_district(text: str) -> Optional[str]:
    s = _clean(text)
    s = re.sub(r"\b(?:district|dist\.?)\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"(?:जिल्हा|जिला)", "", s)
    s = _clean(s).strip(",.- ")
    if looks_like_question(s) or not (2 <= len(s) <= 60) or _NOT_TEXT.search(s):
        return None
    return _titlecase(s)


def parse_name(text: str) -> Optional[str]:
    s = _clean(text)
    s = re.sub(
        r"^(?:my name is|name is|i am|i'm|this is|mera naam|मेरा नाम|माझं नाव|माझे नाव)\s+",
        "",
        s,
        flags=re.IGNORECASE,
    )
    if looks_like_question(s) or not (2 <= len(s) <= 100) or _NOT_TEXT.search(s):
        return None
    return _titlecase(s)


def parse_address(text: str) -> Optional[str]:
    s = _clean(text)
    if looks_like_question(s) or not (8 <= len(s) <= 500):
        return None
    return s


def parse_caste_name(text: str) -> Optional[str]:
    s = _clean(text)
    if looks_like_question(s) or not (2 <= len(s) <= 80) or _NOT_TEXT.search(s):
        return None
    return _titlecase(s)


_CATEGORY_TOKENS = {"SC", "ST", "OBC", "VJNT", "SBC", "SEBC", "NT"}
_CATEGORY_PHRASES = [
    ("scheduled caste", "SC"),
    ("scheduled tribe", "ST"),
    ("other backward", "OBC"),
    ("special backward", "SBC"),
    ("vimukta", "VJNT"),
    ("nomadic", "NT"),
]


def parse_caste_category(text: str) -> Optional[str]:
    if looks_like_question(text):
        return None
    letters = re.findall(r"[A-Za-z]+", text.upper())
    found = [t for t in letters if t in _CATEGORY_TOKENS or t == "VJ"]
    if found:
        # "VJ/NT" and "VJ" both mean the VJNT group in Maharashtra's category list.
        if "VJ" in found or "VJNT" in found:
            return "VJNT"
        return found[0]
    lowered = text.lower()
    for phrase, category in _CATEGORY_PHRASES:
        if phrase in lowered:
            return category
    return None


_YES = {
    "yes", "y", "yeah", "yep", "yup", "sure", "haan", "han", "haa", "ha", "hai",
    "hoy", "ho", "हो", "होय", "हां", "हाँ", "हा", "है", "आहे",
}
_NO = {"no", "n", "nope", "nahi", "nahin", "nai", "na", "नाही", "नहीं", "नही", "नको"}
_NEGATED_HAVE = re.compile(
    r"(?:don't|dont|do not|doesn't|does not|not)\s+have|haven't|have not|without"
)


def parse_yes_no(text: str) -> Optional[bool]:
    s = _clean(text).lower()
    if looks_like_question(s):
        return None
    if _NEGATED_HAVE.search(s):
        return False
    toks = _tokens(s)
    has_yes = any(t in _YES for t in toks)
    has_no = any(t in _NO for t in toks)
    if has_yes and not has_no:
        return True
    if has_no and not has_yes:
        return False
    if re.search(r"\b(?:have|has|available|got)\b", s):
        return True
    return None


def parse_income(text: str) -> Optional[float]:
    """Understand '5 lakh', '4.5 lakhs', '₹4,50,000', '450000', '५ लाख' (in rupees per year)."""
    s = _clean(text).translate(_DEVANAGARI_DIGITS).lower()
    if looks_like_question(s):
        return None
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)", s)
    if not m:
        return None
    try:
        number = float(m.group(1).replace(",", ""))
    except ValueError:
        return None

    after = s[m.end():m.end() + 20]
    unit = 1
    if re.match(r"\s*(?:lakhs?|lacs?|लाख)", after):
        unit = 100_000
    elif re.match(r"\s*(?:crores?|cr\b|कोटी|करोड़|करोड)", after):
        unit = 10_000_000
    elif re.match(r"\s*(?:thousand|k\b|हजार|हज़ार)", after):
        unit = 1_000

    amount = number * unit
    # A bare small number ("5") could mean 5 lakh or ₹5 — ask again rather than guess.
    if unit == 1 and amount < 10_000:
        return None
    if amount > 10_000_000_000:
        return None
    return float(amount)


# ── Field definitions ─────────────────────────────────────────────────────────
# Keys match the attribute names of agents.state.UserProfile so a collected profile
# can be passed straight to the certificate agents.


@dataclass(frozen=True)
class FieldSpec:
    key: str
    parse: Callable[[str], Any]


FIELD_SPECS: dict[str, FieldSpec] = {
    "state": FieldSpec("state", parse_state),
    "district": FieldSpec("district", parse_district),
    "name": FieldSpec("name", parse_name),
    "address": FieldSpec("address", parse_address),
    "caste_category": FieldSpec("caste_category", parse_caste_category),
    "caste_name": FieldSpec("caste_name", parse_caste_name),
    "has_caste_certificate": FieldSpec("has_caste_certificate", parse_yes_no),
    "annual_family_income": FieldSpec("annual_family_income", parse_income),
}

# Everything needed to fill that certificate's application, in the order we ask.
FIELD_ORDER: dict[str, list[str]] = {
    "INCOME_CERT": ["state", "district", "name", "address"],
    "CASTE_CERT": ["state", "caste_category", "caste_name", "district", "name", "address"],
    "NCL_CERT": [
        "state", "has_caste_certificate", "annual_family_income",
        "caste_category", "caste_name", "district", "name", "address",
    ],
}

# The subset the deterministic eligibility rules need. We ask these first so someone
# who can't qualify finds out before typing their whole address.
ELIGIBILITY_FIELDS: dict[str, list[str]] = {
    "INCOME_CERT": ["state", "district"],
    "CASTE_CERT": ["state", "caste_category", "caste_name"],
    "NCL_CERT": ["state", "has_caste_certificate", "annual_family_income"],
}


def format_value(key: str, value: Any, lang: str) -> str:
    if key == "annual_family_income":
        return _inr(float(value))
    if key == "has_caste_certificate":
        return t("yes" if value else "no", lang)
    return str(value)


# ── Copy (English / हिंदी / मराठी) ─────────────────────────────────────────────
# Button names are quoted in English in every language because the UI buttons are English.

MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "choose_certificate": "Which certificate would you like to apply for — Income Certificate, Caste Certificate or Non-Creamy Layer (NCL) Certificate?",
        "q_state": "Which state do you live in?",
        "q_district": "Which district do you live in?",
        "q_name": "What is the applicant's full name, exactly as it appears on your documents?",
        "q_address": "What is your full residential address?",
        "q_caste_category": "Which caste category do you belong to — SC, ST, OBC, VJNT, SBC or NT?",
        "q_caste_name": "What is your caste name (for example, Kunbi)?",
        "q_has_caste_certificate": "Do you already have a caste certificate? (yes / no)",
        "q_annual_family_income": "What is your total annual family income? (for example, 5 lakh or 450000)",
        "hint_state": "I couldn't recognise that as an Indian state.",
        "hint_district": "I couldn't read the district name.",
        "hint_name": "I couldn't read that as a name.",
        "hint_address": "That address looks too short — please include house or building, area and city.",
        "hint_caste_category": "I couldn't match that to a category (SC, ST, OBC, VJNT, SBC, NT).",
        "hint_caste_name": "I couldn't read the caste name.",
        "hint_has_caste_certificate": "Please answer yes or no.",
        "hint_annual_family_income": "I couldn't read the amount — please give it in rupees or lakh, for example 5 lakh or 450000.",
        "label_state": "State",
        "label_district": "District",
        "label_name": "Applicant name",
        "label_address": "Address",
        "label_caste_category": "Caste category",
        "label_caste_name": "Caste",
        "label_has_caste_certificate": "Has caste certificate",
        "label_annual_family_income": "Annual family income",
        "yes": "Yes",
        "no": "No",
        "ack": "Got it.",
        "intro_fallback": "The {service} is issued by the {officer}, usually within {days} working days.",
        "eligible_ok": "Good news — based on your answers you appear to be eligible for the {service}.",
        "not_eligible": "Based on your answers you may not be eligible for the {service}: {reasons}\n\nIf one of your answers was wrong, use “New conversation” (↻) at the top to start again.",
        "not_eligible_followup": "Based on your earlier answers this application can't continue. Use “New conversation” (↻) at the top if you'd like to try again.",
        "docs_prompt": "Now please attach your documents with the paperclip (📎) button below — PDF, JPG or PNG, up to {mb} MB each. Still needed:\n{items}",
        "doc_received": "Received your {doc_type} ({filename}).",
        "doc_removed": "Removed {doc_type}.",
        "review_prompt": "Everything is ready. Please check the summary below and press “Submit application” when you're happy with it.",
        "submitted": "Your application has been submitted to the simulated government portal. Reference number: {ref}. This is a demo — a real application must still be filed on the official Aaple Sarkar portal.",
        "already_submitted": "This application is already submitted (reference {ref}). Use “New conversation” (↻) at the top to apply for another certificate.",
        "upload_need_cert": "Please tell me which certificate you need before attaching documents.",
    },
    "hi": {
        "choose_certificate": "आप किस प्रमाणपत्र के लिए आवेदन करना चाहते हैं — आय प्रमाणपत्र, जाति प्रमाणपत्र या नॉन-क्रीमी लेयर (NCL) प्रमाणपत्र?",
        "q_state": "आप किस राज्य में रहते हैं?",
        "q_district": "आप किस जिले में रहते हैं?",
        "q_name": "आवेदक का पूरा नाम क्या है (जैसा आपके दस्तावेज़ों में लिखा है)?",
        "q_address": "आपका पूरा आवासीय पता क्या है?",
        "q_caste_category": "आप किस जाति श्रेणी में आते हैं — SC, ST, OBC, VJNT, SBC या NT?",
        "q_caste_name": "आपकी जाति का नाम क्या है (जैसे कुणबी)?",
        "q_has_caste_certificate": "क्या आपके पास पहले से जाति प्रमाणपत्र है? (हाँ / नहीं)",
        "q_annual_family_income": "आपके परिवार की कुल वार्षिक आय कितनी है? (जैसे 5 लाख या 450000)",
        "hint_state": "मैं इसे भारतीय राज्य के रूप में नहीं पहचान सका।",
        "hint_district": "मैं जिले का नाम नहीं पढ़ सका।",
        "hint_name": "मैं इसे नाम के रूप में नहीं पढ़ सका।",
        "hint_address": "यह पता बहुत छोटा लगता है — कृपया मकान/इमारत, क्षेत्र और शहर लिखें।",
        "hint_caste_category": "मैं इसे किसी श्रेणी (SC, ST, OBC, VJNT, SBC, NT) से मिला नहीं सका।",
        "hint_caste_name": "मैं जाति का नाम नहीं पढ़ सका।",
        "hint_has_caste_certificate": "कृपया हाँ या नहीं में उत्तर दें।",
        "hint_annual_family_income": "मैं राशि नहीं पढ़ सका — कृपया रुपये या लाख में लिखें, जैसे 5 लाख या 450000।",
        "label_state": "राज्य",
        "label_district": "जिला",
        "label_name": "आवेदक का नाम",
        "label_address": "पता",
        "label_caste_category": "जाति श्रेणी",
        "label_caste_name": "जाति",
        "label_has_caste_certificate": "जाति प्रमाणपत्र है",
        "label_annual_family_income": "वार्षिक पारिवारिक आय",
        "yes": "हाँ",
        "no": "नहीं",
        "ack": "ठीक है।",
        "intro_fallback": "{service} {officer} द्वारा जारी किया जाता है, आमतौर पर {days} कार्य दिवसों में।",
        "eligible_ok": "अच्छी खबर — आपके उत्तरों के अनुसार आप {service} के लिए पात्र प्रतीत होते हैं।",
        "not_eligible": "आपके उत्तरों के अनुसार आप {service} के लिए पात्र नहीं हो सकते: {reasons}\n\nयदि कोई उत्तर गलत था, तो ऊपर “New conversation” (↻) से दोबारा शुरू करें।",
        "not_eligible_followup": "आपके पिछले उत्तरों के आधार पर यह आवेदन आगे नहीं बढ़ सकता। फिर से प्रयास करने के लिए ऊपर “New conversation” (↻) दबाएँ।",
        "docs_prompt": "अब कृपया नीचे पेपरक्लिप (📎) बटन से अपने दस्तावेज़ जोड़ें — PDF, JPG या PNG, प्रत्येक अधिकतम {mb} MB। अभी ज़रूरत है:\n{items}",
        "doc_received": "आपका {doc_type} ({filename}) प्राप्त हुआ।",
        "doc_removed": "{doc_type} हटा दिया गया।",
        "review_prompt": "सब तैयार है। कृपया नीचे सारांश जाँचें और संतुष्ट होने पर “Submit application” दबाएँ।",
        "submitted": "आपका आवेदन सिम्युलेटेड सरकारी पोर्टल पर जमा हो गया है। संदर्भ क्रमांक: {ref}। यह केवल डेमो है — वास्तविक आवेदन आपको आधिकारिक आपले सरकार पोर्टल पर ही करना होगा।",
        "already_submitted": "यह आवेदन पहले ही जमा हो चुका है (संदर्भ {ref})। दूसरे प्रमाणपत्र के लिए ऊपर “New conversation” (↻) दबाएँ।",
        "upload_need_cert": "दस्तावेज़ जोड़ने से पहले कृपया बताएँ कि आपको कौन-सा प्रमाणपत्र चाहिए।",
    },
    "mr": {
        "choose_certificate": "तुम्हाला कोणत्या प्रमाणपत्रासाठी अर्ज करायचा आहे — उत्पन्न प्रमाणपत्र, जात प्रमाणपत्र की नॉन-क्रीमी लेयर (NCL) प्रमाणपत्र?",
        "q_state": "तुम्ही कोणत्या राज्यात राहता?",
        "q_district": "तुम्ही कोणत्या जिल्ह्यात राहता?",
        "q_name": "अर्जदाराचे पूर्ण नाव काय आहे (कागदपत्रांवर आहे तसे)?",
        "q_address": "तुमचा संपूर्ण निवासी पत्ता काय आहे?",
        "q_caste_category": "तुमचा जात प्रवर्ग कोणता — SC, ST, OBC, VJNT, SBC की NT?",
        "q_caste_name": "तुमच्या जातीचे नाव काय आहे (उदा. कुणबी)?",
        "q_has_caste_certificate": "तुमच्याकडे आधीपासून जात प्रमाणपत्र आहे का? (होय / नाही)",
        "q_annual_family_income": "तुमच्या कुटुंबाचे एकूण वार्षिक उत्पन्न किती आहे? (उदा. 5 लाख किंवा 450000)",
        "hint_state": "हे भारतातील राज्य म्हणून ओळखता आले नाही.",
        "hint_district": "जिल्ह्याचे नाव वाचता आले नाही.",
        "hint_name": "हे नाव म्हणून वाचता आले नाही.",
        "hint_address": "हा पत्ता खूपच छोटा वाटतो — कृपया घर/इमारत, परिसर आणि शहर लिहा.",
        "hint_caste_category": "हे कोणत्याही प्रवर्गाशी (SC, ST, OBC, VJNT, SBC, NT) जुळवता आले नाही.",
        "hint_caste_name": "जातीचे नाव वाचता आले नाही.",
        "hint_has_caste_certificate": "कृपया होय किंवा नाही असे उत्तर द्या.",
        "hint_annual_family_income": "रक्कम वाचता आली नाही — कृपया रुपये किंवा लाखांत लिहा, उदा. 5 लाख किंवा 450000.",
        "label_state": "राज्य",
        "label_district": "जिल्हा",
        "label_name": "अर्जदाराचे नाव",
        "label_address": "पत्ता",
        "label_caste_category": "जात प्रवर्ग",
        "label_caste_name": "जात",
        "label_has_caste_certificate": "जात प्रमाणपत्र आहे",
        "label_annual_family_income": "वार्षिक कौटुंबिक उत्पन्न",
        "yes": "होय",
        "no": "नाही",
        "ack": "ठीक आहे.",
        "intro_fallback": "{service} {officer} यांच्याकडून दिले जाते, साधारणपणे {days} कार्यदिवसांत.",
        "eligible_ok": "छान बातमी — तुमच्या उत्तरांनुसार तुम्ही {service} साठी पात्र दिसता.",
        "not_eligible": "तुमच्या उत्तरांनुसार तुम्ही {service} साठी पात्र नसू शकता: {reasons}\n\nजर एखादे उत्तर चुकले असेल तर वर “New conversation” (↻) वापरून पुन्हा सुरू करा.",
        "not_eligible_followup": "तुमच्या आधीच्या उत्तरांनुसार हा अर्ज पुढे जाऊ शकत नाही. पुन्हा प्रयत्न करण्यासाठी वर “New conversation” (↻) दाबा.",
        "docs_prompt": "आता कृपया खालील पेपरक्लिप (📎) बटणाने तुमची कागदपत्रे जोडा — PDF, JPG किंवा PNG, प्रत्येकी कमाल {mb} MB. अजून हवे आहे:\n{items}",
        "doc_received": "तुमचे {doc_type} ({filename}) मिळाले.",
        "doc_removed": "{doc_type} काढून टाकले.",
        "review_prompt": "सर्व तयार आहे. कृपया खालील सारांश तपासा आणि समाधान झाल्यावर “Submit application” दाबा.",
        "submitted": "तुमचा अर्ज सिम्युलेटेड सरकारी पोर्टलवर सादर झाला आहे. संदर्भ क्रमांक: {ref}. हे फक्त डेमो आहे — प्रत्यक्ष अर्ज अधिकृत आपले सरकार पोर्टलवरच करावा लागेल.",
        "already_submitted": "हा अर्ज आधीच सादर झाला आहे (संदर्भ {ref}). दुसऱ्या प्रमाणपत्रासाठी वर “New conversation” (↻) दाबा.",
        "upload_need_cert": "कागदपत्रे जोडण्यापूर्वी कृपया तुम्हाला कोणते प्रमाणपत्र हवे आहे ते सांगा.",
    },
}


def t(key: str, lang: str = DEFAULT_LANG, **kwargs: Any) -> str:
    """Look up a message in the user's language, falling back to English."""
    table = MESSAGES.get(lang) or MESSAGES[DEFAULT_LANG]
    text = table.get(key) or MESSAGES[DEFAULT_LANG][key]
    return text.format(**kwargs) if kwargs else text
