"""Field-level typing guard (TP-89): refuse typing into a field of a different sensitive category.

Inspired by fastbrowse v0.14.1:
a fill/type action must never follow focus into a field that declares a password,
OTP/2FA, payment, personal-ID, email, or phone detail that the approved target field
did not declare. Also gates unapproved direct fills into payment or government-ID fields.
"""
from __future__ import annotations

import re

import effects

EDITABLE_ROLES = frozenset({"Edit", "ComboBox", "Document", "Spinner"})

_CATEGORIES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "password",
        re.compile(
            r"(?i)\b(?:pass(?:word|phrase|code)|pwd|secret(?: key)?|api[-_ ]?key|access[-_ ]?token|"
            r"private[-_ ]?key|master[-_ ]?key|pin(?: code| number)?|kennwort|passwort|"
            r"mot de passe|contrase[nñ]a|senha|wachtwoord|has[lł]o|пароль)\b|密码|密碼|パスワード|비밀번호"
        ),
    ),
    (
        "otp",
        re.compile(
            r"(?i)\b(?:otp|one[- ]?time(?: pass(?:code|word)| code)?|verification code|"
            r"security code|2fa|mfa|totp|authenticator(?: code)?|sms code|confirm(?:ation)? code)\b|"
            r"验证码|驗證碼|認証コード|인증번호"
        ),
    ),
    (
        "payment",
        re.compile(
            r"(?i)\b(?:card ?-?(?:number|no\b)|cc-?(?:num|number|csc|exp)\b|cv[cvn]2?\b|"
            r"credit card|debit card|cardholder|name on (?:the )?card|expir(?:y|ation)(?: date)?|"
            r"valid (?:thru|until)|iban|swift|bic|routing number|account number|sort code|"
            r"bank account|kartennummer|pr[uü]f(?:nummer|ziffer)|num[eé]ro de (?:la )?carte|"
            r"n[uú]mero de tarjeta|n[uú]mero do cart[aã]o)\b|卡号|カード番号|카드 ?번호"
        ),
    ),
    (
        "personal",
        re.compile(
            r"(?i)\b(?:ssn|social security|tax[- ]?id|tin\b|ein\b|passport(?: number)?|"
            r"driver['’]?s? licen[cs]e|national id|id number|date of birth|birth ?date|\bdob\b|"
            r"home address|street address|billing address|postal ?code|zip ?code)\b"
        ),
    ),
    (
        "email",
        re.compile(
            r"(?i)\b(?:e-?mail(?: address)?|correo electr[oó]nico|adresse e-?mail|e-?mail-?adresse)\b"
        ),
    ),
    (
        "phone",
        re.compile(
            r"(?i)\b(?:phone(?: number)?|mobile(?: number)?|telephone|cell(?: phone)?|"
            r"tel(?:efon|ephone)?(?: number)?|telefonnummer|num[eé]ro de t[eé]l[eé]phone)\b"
        ),
    ),
)

# High-sensitivity categories where even a direct fill asks first unless the user explicitly requested it.
STRICT_ASK_CATEGORIES = frozenset({"payment", "personal"})
# Categories that TerpPilot must NEVER type into on the user's behalf.
NEVER_TYPE_CATEGORIES = frozenset({"password", "otp"})


def _descriptor(row: dict | None) -> str:
    if not isinstance(row, dict):
        return ""
    bits = [
        str(row.get("label") or ""),
        str(row.get("hint") or ""),
        str(row.get("name") or ""),
        str(row.get("autocomplete") or ""),
        str(row.get("input_type") or ""),
        str(row.get("aria_label") or ""),
    ]
    return " ".join(b for b in bits if b).strip()


def category(row: dict | None) -> str | None:
    """Return the sensitive field category of a control, or None for ordinary fields."""
    if not isinstance(row, dict):
        return None
    if row.get("is_password"):
        return "password"
    role = str(row.get("role") or "")
    if role and role not in EDITABLE_ROLES:
        return None
    desc = _descriptor(row)
    if not desc:
        return None
    # Search boxes (e.g. "Search emails", "Find phone contacts") are NOT sensitive input fields
    if effects.searchy(str(row.get("label") or "")):
        return None
    for name, pat in _CATEGORIES:
        if pat.search(desc):
            return name
    return None


def mismatch(approved_row: dict | None, actual_row: dict | None) -> str | None:
    """Return a refusal reason if focus/target moved to a field with a different sensitive category.

    Allows moving between two ordinary (non-sensitive) fields or staying inside the same
    approved category. Refuses whenever ``actual_row`` declares a sensitive category that
    ``approved_row`` did NOT declare.
    """
    actual_cat = category(actual_row)
    if actual_cat is None:
        return None
    approved_cat = category(approved_row)
    if actual_cat == approved_cat:
        return None
    actual_label = str((actual_row or {}).get("label") or actual_cat)[:60]
    approved_label = str((approved_row or {}).get("label") or (approved_cat or "general field"))[:60]
    return (
        f'nothing was typed: focus moved to {actual_cat} field "{actual_label}" '
        f'(only approved for "{approved_label}")'
    )


def sensitive_fill_risk(row: dict | None, window=None, *, spoken: str = "") -> str | None:
    """Return an approval prompt when filling a payment or personal-ID field that the user did not explicitly request."""
    cat = category(row)
    if cat not in STRICT_ASK_CATEGORIES:
        return None
    label = str((row or {}).get("label") or cat)[:60]
    if spoken and re.search(
        r"(?i)\b(?:card|cvv|cvc|iban|bank|routing|ssn|social security|passport|tax id|birth ?date|billing address|zip|postal)\b",
        spoken,
    ):
        return None
    place = str(getattr(window, "title", "") or getattr(window, "app", "") or "this window")[:60]
    return f'Fill {cat} field "{label}" in {place}'
