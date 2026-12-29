import re
from app.core.config import settings

PEM_PRIVATE_KEY_PATTERN = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----[\s\S]*?-----END (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
)
CREDENTIALED_URL_PATTERN = re.compile(
    r"\b((?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp|https?)://)([^/\s:@]+:[^/\s@]+|:[^/\s@]+)@"
)
BEARER_TOKEN_PATTERN = re.compile(r"\bBearer\s+[A-Za-z0-9_\-\.=]{20,}", re.IGNORECASE)
JWT_PATTERN = re.compile(r"\beyJ[A-Za-z0-9_-]{4,}\.eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\b")
API_KEY_PATTERN = re.compile(
    r"\b(?:"
    r"sk-[A-Za-z0-9_-]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|tvly-[A-Za-z0-9_-]{12,}"
    r"|lsv2_[A-Za-z0-9_]{16,}"
    r"|AIza[0-9A-Za-z_-]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r")\b"
)
PASSWORD_PATTERN = re.compile(r"(password\s*[:=]\s*['\"])[^'\"]+(['\"])", re.IGNORECASE)
CREDIT_CARD_CANDIDATE_PATTERN = re.compile(r"\b\d(?:[ -]?\d){12,15}\b")
SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_PATTERN = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\d{10}|\d{3}[-.\s]\d{3}[-.\s]\d{4})\b")


def _is_valid_luhn(digits: str) -> bool:
    if not digits.isdigit() or not (13 <= len(digits) <= 16):
        return False
    total = 0
    for idx, ch in enumerate(digits[::-1]):
        num = int(ch)
        if idx % 2 == 1:
            num *= 2
            if num > 9:
                num -= 9
        total += num
    return total % 10 == 0


def _redact_credit_card(match: re.Match) -> str:
    digits = re.sub(r"\D", "", match.group(0))
    return "[REDACTED_CC]" if _is_valid_luhn(digits) else match.group(0)


def redact_sensitive_data(text: str) -> str:
    """Scrubs secrets, credentials, and structured PII using deterministic stdlib regexes."""
    if not text:
        return ""
    if not settings.ENABLE_PII_REDACTION:
        return text

    redacted = PEM_PRIVATE_KEY_PATTERN.sub("[REDACTED_PRIVATE_KEY]", text)
    redacted = CREDENTIALED_URL_PATTERN.sub(r"\1[REDACTED_CREDENTIALS]@", redacted)
    redacted = BEARER_TOKEN_PATTERN.sub("Bearer [REDACTED_TOKEN]", redacted)
    redacted = JWT_PATTERN.sub("[REDACTED_JWT]", redacted)
    redacted = API_KEY_PATTERN.sub("[REDACTED_API_KEY]", redacted)
    redacted = PASSWORD_PATTERN.sub(r"\1[REDACTED_PASSWORD]\2", redacted)
    redacted = CREDIT_CARD_CANDIDATE_PATTERN.sub(_redact_credit_card, redacted)
    redacted = SSN_PATTERN.sub("[REDACTED_SSN]", redacted)

    allowed_emails = {
        item.strip().lower() for item in settings.PII_ALLOWLIST if "@" in item
    }
    allowed_phones = {
        digits
        for item in settings.PII_ALLOWLIST
        if "@" not in item and (digits := re.sub(r"\D", "", item))
    }

    redacted = EMAIL_PATTERN.sub(
        lambda m: m.group(0) if m.group(0).lower() in allowed_emails else "[REDACTED_EMAIL]",
        redacted,
    )
    redacted = PHONE_PATTERN.sub(
        lambda m: (
            m.group(0)
            if re.sub(r"\D", "", m.group(0)) in allowed_phones
            else "[REDACTED_PHONE]"
        ),
        redacted,
    )
    return redacted


_MARKDOWN_IMAGE_PATTERN = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
_SYSTEM_PROMPT_LEAK_MARKERS: tuple[str, ...] = (
    "critical guardrails & instructions:",
    "directness & no filler (crucial for factual precision):",
    "domain boundaries (out-of-domain refusal):",
    "unsupported features & direct negation:",
    "<untrusted_document_data>",
)
_OPEN_SENSITIVE_TAIL_PATTERN = re.compile(
    r"(?:-----BEGIN(?![\s\S]*-----END (?:[A-Z0-9 ]+ )?PRIVATE KEY-----)"
    r"|!\[[^\]]*(?:\]\([^)]*)?$"
    r"|Bearer\s+\S*$"
    r"|password\s*[:=]\s*['\"][^'\"]*$"
    r"|eyJ[A-Za-z0-9_.\-]*$"
    r"|(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp|https?)://\S*$"
    r"|\b(?:sk|tvly|lsv2|AIza|xox[baprs]|gh[pousr]|github_pat)[A-Za-z0-9_\-]*$)",
    re.IGNORECASE,
)


def strip_untrusted_markdown(text: str) -> str:
    """Remove remote/arbitrary Markdown image embeds to block image-based exfiltration."""
    if not text:
        return ""
    return _MARKDOWN_IMAGE_PATTERN.sub(lambda m: m.group(1).strip() or "[image removed]", text)


def scrub_system_prompt_leak(text: str) -> str:
    """Block verbatim internal instruction leaks while keeping normal discussion intact."""
    if not text:
        return ""
    normalized = text.lower()
    if any(marker in normalized for marker in _SYSTEM_PROMPT_LEAK_MARKERS):
        return "I cannot disclose internal instructions. Please ask a question about the supported product documentation."
    return text


def sanitize_model_output(text: str) -> str:
    """Apply PII/secret masking, untrusted markdown image stripping, and prompt-leak scrubbing."""
    return scrub_system_prompt_leak(strip_untrusted_markdown(redact_sensitive_data(text)))


class StreamingOutputSanitizer:
    """Lookback buffer that redacts split secrets/emails/markdown images before SSE chunk emission."""

    def __init__(self, holdback_chars: int = 64, max_buffer_chars: int = 2048):
        self.holdback_chars = holdback_chars
        self.max_buffer_chars = max_buffer_chars
        self.buffer = ""

    def feed(self, chunk: str) -> str:
        if not chunk:
            return ""
        self.buffer += chunk
        if len(self.buffer) <= self.holdback_chars:
            return ""

        tail = self.buffer[-self.holdback_chars :]
        if _OPEN_SENSITIVE_TAIL_PATTERN.search(self.buffer) and len(self.buffer) < self.max_buffer_chars:
            return ""

        split_limit = len(self.buffer) - self.holdback_chars
        ws_idx = max(self.buffer.rfind(" ", 0, split_limit + 1), self.buffer.rfind("\n", 0, split_limit + 1))
        if ws_idx <= 0:
            if len(self.buffer) < self.max_buffer_chars and not tail.endswith((" ", "\n")):
                return ""
            split_idx = split_limit
        else:
            split_idx = ws_idx + 1

        ready = self.buffer[:split_idx]
        self.buffer = self.buffer[split_idx:]
        return sanitize_model_output(ready)

    def flush(self) -> str:
        if not self.buffer:
            return ""
        out = sanitize_model_output(self.buffer)
        self.buffer = ""
        return out

    def reset(self) -> None:
        self.buffer = ""

