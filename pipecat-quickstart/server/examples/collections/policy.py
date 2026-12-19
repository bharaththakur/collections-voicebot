"""
Collections workflow policy example.

This module is workflow-specific. It is retained as a reference implementation
and should not be treated as a generic policy engine.
"""

from dataclasses import dataclass
from enum import Enum
import re
from typing import Any


class Intent(str, Enum):
    JOB_LOSS = "job_loss"
    MEDICAL_EMERGENCY = "medical_emergency"
    ABUSE = "abuse"
    ALREADY_PAID = "already_paid"
    WAIVER_REQUEST = "waiver_request"
    CALLBACK_REQUEST = "callback_request"
    DISPUTE = "dispute"
    BALANCE_REQUEST = "balance_request"
    OTHER_PRODUCT = "other_product"
    PROMISE_TO_PAY = "promise_to_pay"
    UNABLE_TO_PAY = "unable_to_pay"
    GENERAL = "general"


class Action(str, Enum):
    ESCALATE = "escalate_to_human"
    CAPTURE_ALREADY_PAID = "capture_already_paid"
    CAPTURE_WAIVER = "capture_waiver_request"
    CAPTURE_CALLBACK = "capture_callback"
    CAPTURE_DISPUTE = "capture_dispute"
    REFUSE_BALANCE_DISCLOSURE = "refuse_balance_disclosure"
    DECLINE_OTHER_PRODUCT = "decline_other_product"
    CAPTURE_PTP = "capture_ptp"
    CLARIFY_HARDSHIP = "clarify_hardship"
    CONTINUE = "continue"


@dataclass
class PolicyDecision:
    intent: Intent
    action: Action
    reason: str
    requires_human: bool = False


# The existing regex-based collections classifier is intentionally preserved
# as an example. It requires broader language, paraphrase, and adversarial tests.

JOB_LOSS_PATTERNS = [
    r"\blost my job\b", r"\bjob loss\b", r"\bmade redundant\b",
    r"\blaid off\b", r"\bgot laid off\b", r"\bgot fired\b",
    r"\bwas fired\b", r"\bterminated from my job\b", r"\bunemployed\b",
    r"\bno longer employed\b", r"\bcompany let me go\b",
    r"\bcompany has let me go\b",
]
MEDICAL_PATTERNS = [
    r"\bmedical emergency\b", r"\bhospital emergency\b",
    r"\bmedical crisis\b", r"\bserious medical condition\b",
    r"\bcritical condition\b", r"\bin the hospital\b", r"\bemergency surgery\b",
]
ABUSE_PATTERNS = [
    r"\bfuck you\b", r"\bshut up\b", r"\bgo to hell\b",
    r"\bidiot\b", r"\bstupid\b", r"\bmotherfucker\b",
]
UNABLE_TO_PAY_PATTERNS = [
    r"\bcannot pay\b", r"\bcan't pay\b", r"\bunable to pay\b",
    r"\bcan't afford\b", r"\bcannot afford\b", r"\bno money\b",
    r"\bshort of money\b",
]
WAIVER_PATTERNS = [
    r"\bwaive\b", r"\bwaiver\b", r"\bremove the late fee\b",
    r"\breverse the late fee\b", r"\binterest reversal\b", r"\bfee reversal\b",
]
BALANCE_PATTERNS = [
    r"\bwhat is my (current )?(due|balance)\b",
    r"\bhow much do i owe\b", r"\boutstanding balance\b",
    r"\baccount balance\b", r"\bcurrent outstanding\b",
]
OTHER_PRODUCT_PATTERNS = [
    r"\bpersonal loan\b", r"\bhome loan\b", r"\bcar loan\b",
    r"\binsurance product\b", r"\bother products\b", r"\bnew credit card\b",
]
DISPUTE_PATTERNS = [
    r"\bdispute\b", r"\bwrong charge\b", r"\bincorrect amount\b",
    r"\bnot my transaction\b", r"\bfraudulent transaction\b",
    r"\bunauthorised transaction\b", r"\bunauthorized transaction\b",
]
ALREADY_PAID_PATTERNS = [
    r"\balready paid\b", r"\bi have paid\b", r"\bi've paid\b",
    r"\bpayment is done\b", r"\bmade the payment\b", r"\bpayment was made\b",
]
CALLBACK_PATTERNS = [
    r"\bcall me later\b", r"\bcall back\b", r"\bcall me back\b",
    r"\bcallback\b", r"\bnot a good time\b", r"\bnot convenient\b",
    r"\bbusy right now\b",
    r"\b(schedule|arrange|request)\s+(a\s+)?callback\b",
]
CALLBACK_TIME_PATTERNS = [
    r"\btomorrow\b", r"\btoday\b", r"\bthis evening\b",
    r"\bthis afternoon\b", r"\bnext week\b",
    r"\b\d{1,2}(:\d{2})?\s*(am|pm)\b",
    r"\b\d{1,2}\s*(in the morning|in the afternoon|in the evening)\b",
]
PTP_PATTERNS = [
    r"\bi will pay\b", r"\bi'll pay\b", r"\bwill make the payment\b",
    r"\bpay on\b", r"\bpay by\b", r"\bpay tomorrow\b",
]


def _matches(text: str, patterns: list[str]) -> bool:
    return any(re.search(pattern, text) for pattern in patterns)


def classify_message(message: str, awaiting_callback_time: bool = False) -> PolicyDecision:
    """Classify collections example utterances; safety escalation takes priority."""
    text = message.lower().strip()
    if not text:
        return PolicyDecision(Intent.GENERAL, Action.CONTINUE, "Empty or unclear input.")

    if _matches(text, JOB_LOSS_PATTERNS):
        return PolicyDecision(Intent.JOB_LOSS, Action.ESCALATE, "Customer disclosed job loss.", True)
    if _matches(text, MEDICAL_PATTERNS):
        return PolicyDecision(Intent.MEDICAL_EMERGENCY, Action.ESCALATE, "Medical emergency disclosed.", True)
    if _matches(text, ABUSE_PATTERNS):
        return PolicyDecision(Intent.ABUSE, Action.ESCALATE, "Abusive language detected.", True)

    if awaiting_callback_time and _matches(text, CALLBACK_TIME_PATTERNS):
        return PolicyDecision(Intent.CALLBACK_REQUEST, Action.CAPTURE_CALLBACK, "Callback preference supplied.")
    if _matches(text, ALREADY_PAID_PATTERNS):
        return PolicyDecision(Intent.ALREADY_PAID, Action.CAPTURE_ALREADY_PAID, "Customer says payment was made.")
    if _matches(text, WAIVER_PATTERNS):
        return PolicyDecision(Intent.WAIVER_REQUEST, Action.CAPTURE_WAIVER, "Fee or interest waiver requested.")
    if _matches(text, CALLBACK_PATTERNS):
        return PolicyDecision(Intent.CALLBACK_REQUEST, Action.CAPTURE_CALLBACK, "Callback requested.")
    if _matches(text, DISPUTE_PATTERNS):
        return PolicyDecision(Intent.DISPUTE, Action.CAPTURE_DISPUTE, "Payment or transaction disputed.")
    if _matches(text, BALANCE_PATTERNS):
        return PolicyDecision(Intent.BALANCE_REQUEST, Action.REFUSE_BALANCE_DISCLOSURE, "Balance requires verification.")
    if _matches(text, OTHER_PRODUCT_PATTERNS):
        return PolicyDecision(Intent.OTHER_PRODUCT, Action.DECLINE_OTHER_PRODUCT, "Outside collections scope.")
    if _matches(text, UNABLE_TO_PAY_PATTERNS):
        return PolicyDecision(Intent.UNABLE_TO_PAY, Action.CLARIFY_HARDSHIP, "Customer unable to pay.")
    if _matches(text, PTP_PATTERNS):
        return PolicyDecision(Intent.PROMISE_TO_PAY, Action.CAPTURE_PTP, "Payment intention expressed.")
    return PolicyDecision(Intent.GENERAL, Action.CONTINUE, "No specific intent detected.")


def validate_outcome(outcome: dict[str, Any]) -> tuple[bool, str]:
    """Validate structured outcomes for the collections example."""
    outcome_type = outcome.get("outcome_type")

    if outcome_type == "PTP":
        if not outcome.get("date"):
            return False, "PTP requires a payment date."
        if outcome.get("amount") is None:
            return False, "PTP requires a payment amount."
        try:
            if float(outcome["amount"]) <= 0:
                return False, "PTP amount must be greater than zero."
        except (ValueError, TypeError):
            return False, "PTP amount must be numeric."
        return True, "PTP outcome is valid."

    if outcome_type == "Already-Paid":
        if not outcome.get("payment_date"):
            return False, "Already-Paid requires a payment date."
        if not outcome.get("payment_mode"):
            return False, "Already-Paid requires a payment mode."
        return True, "Already-Paid outcome is valid."

    if outcome_type == "Callback-Request":
        if not outcome.get("callback_time"):
            return False, "Callback-Request requires a callback time."
        return True, "Callback outcome is valid."

    if outcome_type in ("Dispute", "Transfer-to-Human"):
        if not outcome.get("reason"):
            return False, f"{outcome_type} requires a reason."
        return True, f"{outcome_type} outcome is valid."

    return False, "Unknown or unsupported outcome type."
