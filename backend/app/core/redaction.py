import re

_REDACTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)(bearer\s+)[a-z0-9\-_\.=]+"), r"\1[REDACTED]"),
    (
        re.compile(
            r"(?i)(api[_-]?key|token|secret|password|passwd|pwd)\s*[:=]\s*['\"]?[^\s'\",;]+['\"]?"
        ),
        r"\1=[REDACTED]",
    ),
    (re.compile(r"postgresql(?:\+\w+)?://[^:\s]+:[^@\s]+@"), "postgresql://[REDACTED]:[REDACTED]@"),
    (re.compile(r"redis://:[^@\s]+@"), "redis://:[REDACTED]@"),
    (
        re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
        "[REDACTED_JWT]",
    ),
]

_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions"),
    re.compile(r"(?i)disregard\s+(all\s+)?(system|previous)\s+prompts?"),
    re.compile(r"(?i)you\s+are\s+now\s+(?:a|an)\s+"),
    re.compile(r"(?i)execute\s+(?:shell|bash|rm\s+-rf|curl\s+http)"),
]


def redact_secrets(text: str) -> str:
    """Remove credentials, tokens, and DSN passwords from text before logging or LLM calls."""
    if not text:
        return text
    sanitized = text
    for pattern, replacement in _REDACTION_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


def detect_prompt_injection(text: str) -> bool:
    """Return True if untrusted telemetry or document text contains injection-like directives."""
    return any(p.search(text) for p in _INJECTION_PATTERNS)


def wrap_untrusted_data(source: str, content: str) -> str:
    """Redact secrets and wrap external telemetry/RAG content as untrusted data."""
    cleaned = redact_secrets(content)
    flagged = detect_prompt_injection(cleaned)
    header = f"[UNTRUSTED_DATA source={source} injection_suspected={str(flagged).lower()}]"
    return f"{header}\n{cleaned}\n[/UNTRUSTED_DATA]"
