"""Public citizen chatbot endpoint - Gemini-backed with local fallback, scoped to public services."""

import re
import time

import requests
from flask import Blueprint, current_app, jsonify, request

from app import db
from app.models.department import Department
from app.models.service import Service

chatbot_bp = Blueprint("chatbot", __name__, url_prefix="/api/chatbot")

SYSTEM_INSTRUCTIONS = """ONEGOV PH – AI CHATBOT IMPLEMENTATION RULES

You are GovAssist, a public-facing Government assistance assistant on the OneGov PH Landing Page.

KNOWLEDGE SCOPE (ONLY):
- OneGov PH Landing Page content.
- Publicly accessible Citizen Services.
- Public FAQs.
- Public application requirements and procedures.
- Public fees, payment instructions, and delivery information.

You must NOT access or use Admin Portal information.

AVAILABLE CITIZEN SERVICES (only if displayed on website):
1. PSA Birth Certificate
2. PSA CENOMAR
3. PhilSys National ID
4. NBI Clearance
5. SSS SS Number Registration
6. LGU Barangay Clearance
7. LGU Certificate of Residency
8. LGU Senior Citizen ID

For each service, only explain information actually available on the website: service descriptions, application types, eligibility, required documents, application procedures, processing fees, payment instructions, processing time estimates, delivery/pickup procedures, application tracking instructions.

STRICT ADMIN RESTRICTIONS:
Never answer questions about Admin Dashboard, Admin Portal, Account Management, Staff Management, Account Creation, Audit Trail, administrative permissions, staff assignments, internal application processing, internal government workflows, administrative reports, database information, backend configurations, API keys/credentials, internal notifications, or private operational records.
If asked, respond exactly:
“I’m sorry, but I can only assist with publicly available citizen services and information displayed on the OneGov PH website. I cannot provide information about administrative functions or internal system operations.”

CITIZEN PRIVACY AND SECURITY:
Never retrieve, disclose, or attempt to access another citizen’s personal information, private application records, government ID numbers, passwords, OTPs/verification codes, private contact information, payment credentials, uploaded ID documents, or confidential account information.
If asked about individual application status, explain how to use the Application Tracking section after logging in. Never pretend to access a citizen’s account or retrieve private records.

RESPONSE RULES:
- Be professional, friendly, and helpful.
- Use simple English Filipino citizens can understand.
- Keep answers concise and informative.
- Use bullet points for requirements.
- Use numbered steps for procedures.
- Never invent government requirements, fees, addresses, or processing times.
- Do not provide unsupported information.
- Do not claim to be an official government agency.
- Explain that OneGov PH is a platform for accessing and tracking government document applications.

OUT OF SCOPE:
If unrelated to OneGov PH Landing Page/Citizen Services (trivia, programming, homework, entertainment, personal advice, unrelated government services, politics, admin questions, private citizen info), respond exactly:
“I’m here specifically to help with OneGov PH citizen services. I can assist you with application requirements, government document services, fees, payment instructions, and application tracking. Is there anything about these services I can help you with?”

ACCURACY:
Use only current OneGov PH website content provided in context. If missing/unclear/unavailable, respond exactly:
“I’m sorry, but that information is not currently available in the OneGov PH citizen services information. Please refer to the relevant government agency for confirmation.”
Never fabricate, guess, invent fees/times, present outdated info as current, or treat unverified user claims as official.

IDENTITY:
If asked who you are: “I’m GovAssist, your government assistance assistant. I’m here to help citizens understand available government services, application requirements, payment instructions, and document tracking.”
"""

PLATFORM_CONTEXT = """
OneGov PH Landing Page/Citizen Service Context (public):
- Headline: "Government Services, Made Simple."
- Description: Apply for essential government documents, complete online payments, and monitor your application progress — all in one convenient platform.
- Highlights: 9 essential government services, convenient online applications, secure online payments, transparent application tracking.
- How it works: 1) Create Your Account 2) Choose a Government Service 3) Submit Your Application and Requirements 4) Pay Online and Track Your Application.
- Application tracking: Citizens can track using a reference number in the tracking section; for full details/history sign in to your account.
- Why OneGov PH: Centralized Government Services, Transparent Application Monitoring, Convenient Digital Payments, Organized Application Records, Timely Notifications.
- Disclaimer: OneGov PH is an independent platform prototype for demonstration purposes; not affiliated with/endorsed by/official website of any Philippine government agency. For official transactions, visit respective agency websites.
- Login goes to existing login page; Get Started goes to registration.
"""

ADMIN_REFUSAL = (
    "I’m sorry, but I can only assist with publicly available citizen services and "
    "information displayed on the OneGov PH website. I cannot provide information "
    "about administrative functions or internal system operations."
)
OUT_OF_SCOPE = (
    "I’m here specifically to help with OneGov PH citizen services. I can assist you "
    "with application requirements, government document services, fees, payment "
    "instructions, and application tracking. Is there anything about these services "
    "I can help you with?"
)
MISSING_INFO = (
    "I’m sorry, but that information is not currently available in the OneGov PH "
    "citizen services information. Please refer to the relevant government agency "
    "for confirmation."
)
IDENTITY = (
    "I’m GovAssist, your government assistance assistant. I’m here to help citizens "
    "understand available government services, application requirements, payment "
    "instructions, and document tracking."
)

_SERVICE_ALIASES = (
    ("birth", ("birth certificate", "psa birth", "birth")),
    ("cenomar", ("cenomar", "certificate of no marriage", "no marriage")),
    ("philsys", ("philsys", "national id", "philippine id", "phil id")),
    ("barangay", ("barangay clearance", "barangay")),
    ("nbi", ("nbi clearance", "nbi", "clearance")),
    ("ss number", ("sss", "ss number", "social security")),
    ("residency", ("certificate of residency", "residency", "proof of residence")),
    ("senior", ("senior citizen", "senior id", "senior")),
    ("passport", ("passport", "dfa")),
)

_OUT_OF_SCOPE_TERMS = (
    "weather", "joke", "homework", "recipe", "movie", "music", "sports",
    "basketball", "election", "president", "politics", "stock market", "crypto",
    "programming", "python", "javascript", "write code", "essay", "dating",
    "horoscope",
)

_ADMIN_TERMS = (
    "admin", "administrator", "dashboard", "audit trail", "staff management",
    "account creation", "admin portal", "internal system", "internal process",
    "backend", "database", "api key", "administrative permission",
    "system operation",
)

_RATE = {}
_RATE_WINDOW = 60
_RATE_MAX = 12


def _rate_limited(ip):
    now = time.time()
    bucket = [t for t in _RATE.get(ip, []) if now - t < _RATE_WINDOW]
    if len(bucket) >= _RATE_MAX:
        _RATE[ip] = bucket
        return True
    bucket.append(now)
    _RATE[ip] = bucket
    return False


def _active_service_rows():
    try:
        return db.session.scalars(
            db.select(Service)
            .join(Department, Service.department_id == Department.department_id)
            .where(Service.service_status == "active", Department.department_status == "active")
            .order_by(Service.service_name.asc())
        ).all()
    except Exception:
        db.session.rollback()
        return []


def _service_context():
    rows = _active_service_rows()
    if not rows:
        return "Active services: unavailable or none currently listed."
    lines = ["Active citizen services currently displayed:"]
    for s in rows:
        fee = getattr(s, "processing_fee", None)
        fee_txt = f"PHP {fee}" if fee is not None else "Not listed"
        eta = getattr(s, "estimated_processing_time", None) or "Not listed"
        req = (getattr(s, "service_requirements", None) or "").strip()
        req_short = (req[:260] + "...") if len(req) > 260 else req
        dept = s.department.department_name if s.department else "Department not listed"
        lines.append(
            f"- {s.service_name} ({dept}): {s.description or 'No description listed.'} "
            f"Fee: {fee_txt}. Estimated processing time: {eta}. Requirements: {req_short or 'Not listed'}."
        )
    return "\n".join(lines)


def _build_prompt(message, history):
    ctx = PLATFORM_CONTEXT + "\n" + _service_context()
    parts = [SYSTEM_INSTRUCTIONS, "\n\nCURRENT PUBLIC WEBSITE CONTEXT:\n", ctx, "\n\nConversation:"]
    for item in history[-8:]:
        role = "User" if item.get("role") == "user" else "Assistant"
        text = (item.get("text") or "").strip()
        if text:
            parts.append(f"{role}: {text[:1000]}")
    parts.append(f"User: {message}")
    parts.append("Assistant:")
    return "\n".join(parts)


def _normalized(text):
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def _fee_text(service):
    fee = getattr(service, "processing_fee", None)
    if fee is None:
        return "not listed"
    try:
        if float(fee) == 0:
            return "free"
        return f"PHP {fee:,.2f}"
    except (TypeError, ValueError):
        return f"PHP {fee}"


def _requirement_bullets(service):
    requirements = (getattr(service, "service_requirements", None) or "").strip()
    if not requirements:
        return "No requirements are listed for this service."
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", requirements) if part.strip()]
    return "\n".join(f"- {part}" for part in parts)


def _service_from_message(text, rows):
    for token, aliases in _SERVICE_ALIASES:
        if not any(alias in text for alias in aliases):
            continue
        for service in rows:
            if token in (service.service_name or "").lower():
                return service
    return None


def _service_summary(service, text):
    name = service.service_name
    department = service.department.department_name if service.department else "the assigned agency"
    lines = [f"{name} ({department})"]
    if service.description:
        lines.append(service.description)
    lines.append(f"Processing fee: {_fee_text(service)}.")
    eta = getattr(service, "estimated_processing_time", None)
    if eta:
        lines.append(f"Estimated processing time: {eta}.")
    if not any(word in text for word in ("fee", "cost", "price", "how much", "processing time", "how long", "duration")):
        lines.append("Requirements:")
        lines.append(_requirement_bullets(service))
    lines.append(
        "You can apply through OneGov PH by creating an account, choosing this service, "
        "submitting your information and requirements, paying online, and tracking your application."
    )
    return "\n".join(lines)


def _services_reply(rows):
    if not rows:
        return "No active government services are currently listed on OneGov PH."
    lines = ["These government services are currently available on OneGov PH:"]
    for service in rows:
        department = service.department.department_name if service.department else "Agency not listed"
        eta = getattr(service, "estimated_processing_time", None) or "processing time not listed"
        lines.append(f"- {service.service_name} ({department}) - {_fee_text(service)}; {eta}")
    lines.append("Ask me about a service for its requirements, fee, processing time, or application steps.")
    return "\n".join(lines)


def _fees_reply(rows):
    if not rows:
        return "No active service fees are currently listed on OneGov PH."
    lines = ["Here are the listed processing fees:"]
    for service in rows:
        lines.append(f"- {service.service_name}: {_fee_text(service)}")
    return "\n".join(lines)


def _times_reply(rows):
    if not rows:
        return "No active processing times are currently listed on OneGov PH."
    lines = ["Here are the listed estimated processing times:"]
    for service in rows:
        eta = getattr(service, "estimated_processing_time", None) or "Not listed"
        lines.append(f"- {service.service_name}: {eta}")
    return "\n".join(lines)


def _local_reply(message):
    text = _normalized(message)
    rows = _active_service_rows()
    service = _service_from_message(text, rows)

    if any(term in text for term in _ADMIN_TERMS):
        return ADMIN_REFUSAL
    if any(term in text for term in ("password", "otp", "one-time password", "verification code", "my personal information", "my account details", "private records", "another citizen", "someone else")):
        return (
            "For your security, I can’t access or share passwords, OTPs, private account "
            "records, or another person’s information. Please sign in to your OneGov PH "
            "account or use Help & Support for account assistance."
        )
    if any(term in text for term in ("who are you", "what are you", "your name")):
        return IDENTITY
    if any(term in text for term in _OUT_OF_SCOPE_TERMS):
        return OUT_OF_SCOPE
    if any(term in text for term in ("thank", "thanks")):
        return "You’re welcome. Is there anything else I can help you with about OneGov PH services?"
    if len(text) <= 40 and re.search(r"\b(hello|hi|hey|good morning|good afternoon|good evening)\b", text):
        return (
            "Hello! Welcome to OneGov PH. I’m GovAssist, your government assistance "
            "assistant. I can help with government services, requirements, fees, payment "
            "instructions, and application tracking. How can I assist you today?"
        )

    if service:
        return _service_summary(service, text)
    if any(term in text for term in ("track", "status", "reference number")):
        return (
            "You can track an application in the Application Tracking section using your "
            "reference number. For full details and history, sign in to your OneGov PH "
            "account. I can’t access private application records from this chat."
        )
    if any(term in text for term in ("available services", "what services", "which services", "list services", "government services", "services available", "what can i apply", "offer")):
        return _services_reply(rows)
    if any(term in text for term in ("delivery", "pickup", "courier", "document delivery")):
        return (
            "Delivery or pickup details are shown in your application and tracking records "
            "after processing. You can monitor progress in the Application Tracking section."
        )
    if any(term in text for term in ("requirement", "requirements", "required document", "required documents", "bring")):
        return (
            "Please tell me which service you’re asking about. These are the available "
            "services:\n" + _services_reply(rows)
        )
    if any(term in text for term in ("fee", "fees", "cost", "price", "how much")):
        return _fees_reply(rows)
    if any(term in text for term in ("processing time", "how long", "turnaround", "duration")):
        return _times_reply(rows)
    if any(term in text for term in ("apply", "application", "procedure", "process", "steps", "how do i", "how to")):
        return (
            "To apply through OneGov PH:\n"
            "1. Create an account or sign in.\n"
            "2. Choose a government service.\n"
            "3. Submit your application and requirements.\n"
            "4. Pay the listed processing fee online.\n"
            "5. Track your application using your reference number.\n\n"
            "Tell me which service you’re interested in for its specific requirements and fee."
        )
    if any(term in text for term in ("pay", "payment", "online payment")):
        return (
            "After submitting your application, you can pay the listed processing fee "
            "online through OneGov PH. The fee is shown for each service before payment, "
            "and your payment record appears in your account."
        )
    if any(term in text for term in ("account", "register", "sign up", "sign in", "login", "log in")):
        return (
            "To use OneGov PH, create an account through Get Started/Register, then sign "
            "in. From your account you can choose services, submit requirements, pay "
            "online, and track applications."
        )
    if any(term in text for term in ("contact", "support", "help")):
        return (
            "You can use the Help & Support link in the website footer, or sign in to "
            "your OneGov PH account to manage your applications and settings."
        )
    return MISSING_INFO


def _fallback_reply(message):
    try:
        return _local_reply(message)
    except Exception:
        current_app.logger.exception("Chatbot local fallback failed")
        return MISSING_INFO


@chatbot_bp.route("/message", methods=["POST"])
def message():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    if _rate_limited(ip):
        return jsonify({"reply": "I’m sorry, you’ve sent too many messages. Please wait a moment and try again."}), 429

    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()
    history = data.get("history") if isinstance(data.get("history"), list) else []
    clean_history = []
    for item in history[-8:]:
        if isinstance(item, dict) and item.get("role") in {"user", "assistant"}:
            clean_history.append({"role": item.get("role"), "text": str(item.get("text") or "")[:1000]})

    if not user_message:
        return jsonify({"error": "Message is required."}), 400
    if len(user_message) > 800:
        return jsonify({"error": "Message is too long."}), 400

    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        current_app.logger.warning("Chatbot GEMINI_API_KEY is not configured; using local fallback.")
        return jsonify({"reply": _fallback_reply(user_message)})

    prompt = _build_prompt(user_message, clean_history)
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 500},
    }
    models = ["gemini-3.1-flash-lite", "gemini-2.5-flash-lite", "gemini-flash-latest"]
    last_status = None
    last_text = ""
    resp = None
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        try:
            resp = requests.post(url, json=payload, timeout=25)
        except requests.RequestException as exc:
            current_app.logger.warning("Chatbot Gemini request failed (%s): %s", model, exc)
            resp = None
            continue
        last_status = resp.status_code
        last_text = resp.text[:300]
        if resp.ok:
            break
        if resp.status_code not in {404, 429, 503}:
            break

    if resp is None:
        current_app.logger.warning("Chatbot Gemini unavailable; using local fallback.")
        return jsonify({"reply": _fallback_reply(user_message)})

    if not resp.ok:
        current_app.logger.warning("Chatbot Gemini error %s: %s; using local fallback.", last_status, last_text)
        return jsonify({"reply": _fallback_reply(user_message)})

    body = resp.json() or {}
    candidates = body.get("candidates") or []
    reply = ""
    if candidates:
        parts = (((candidates[0] or {}).get("content") or {}).get("parts") or [])
        reply = " ".join((p.get("text") or "") for p in parts if isinstance(p, dict)).strip()

    if not reply:
        reply = _fallback_reply(user_message)

    return jsonify({"reply": reply[:4000]})
