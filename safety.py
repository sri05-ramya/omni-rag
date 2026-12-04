import re

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
US_PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?"
    r"\d{3}[ .-]?\d{4}(?!\w)"
)


def redact_pii(text):
    text = EMAIL_PATTERN.sub("[EMAIL REDACTED]", text)
    return US_PHONE_PATTERN.sub("[PHONE REDACTED]", text)