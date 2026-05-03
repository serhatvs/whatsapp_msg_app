from dataclasses import dataclass
import re


E164_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")


@dataclass(frozen=True)
class PhoneValidationResult:
    original: str
    normalized: str
    is_valid: bool
    warning: str


def normalize_phone(raw_phone: object, default_country_code: str = "") -> PhoneValidationResult:
    original = _to_clean_text(raw_phone)
    if not original:
        return PhoneValidationResult(
            original=original,
            normalized="",
            is_valid=False,
            warning="Missing phone number.",
        )

    normalized = _strip_common_separators(original)
    normalized = normalized.replace("\u00a0", "")

    if normalized.startswith("00"):
        normalized = "+" + normalized[2:]

    if normalized.startswith("+"):
        if not normalized[1:].isdigit():
            return _invalid_characters(original=original, normalized=normalized)
        candidate = normalized
    else:
        if not normalized.isdigit():
            return _invalid_characters(original=original, normalized=normalized)
        digits_only = normalized
        country_code = _normalize_country_code(default_country_code)
        if not country_code:
            return PhoneValidationResult(
                original=original,
                normalized=digits_only,
                is_valid=False,
                warning="Missing country code. Add +countrycode or set a default country code.",
            )
        candidate = country_code + digits_only.lstrip("0")

    if not E164_PATTERN.match(candidate):
        return PhoneValidationResult(
            original=original,
            normalized=candidate,
            is_valid=False,
            warning="Invalid phone number format. Expected + followed by 8 to 15 digits.",
        )

    return PhoneValidationResult(
        original=original,
        normalized=candidate,
        is_valid=True,
        warning="",
    )


def _to_clean_text(value: object) -> str:
    if value is None:
        return ""

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    text = str(value).strip()
    if text.lower() in {"nan", "none", "nat"}:
        return ""

    if re.fullmatch(r"\d+\.0", text):
        return text[:-2]

    return text


def _strip_common_separators(value: str) -> str:
    return re.sub(r"[\s\-().]", "", value)


def _invalid_characters(original: str, normalized: str) -> PhoneValidationResult:
    return PhoneValidationResult(
        original=original,
        normalized=normalized,
        is_valid=False,
        warning=(
            "Invalid phone number characters. Only digits, +, spaces, dashes, "
            "dots, and parentheses are supported."
        ),
    )


def _normalize_country_code(country_code: str) -> str:
    cleaned = _strip_common_separators(country_code.strip())
    if not cleaned:
        return ""

    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    elif not cleaned.startswith("+"):
        cleaned = "+" + cleaned

    if not cleaned[1:].isdigit():
        return ""

    return cleaned
