from dataclasses import dataclass
import re

import pandas as pd

from utils.phone_validator import normalize_phone


SUPPORTED_PLACEHOLDERS = {"name", "phone"}


@dataclass(frozen=True)
class RecipientPreview:
    raw_phone: str
    phone: str
    name: str
    message: str
    valid: bool
    warning: str

    def as_dict(self) -> dict[str, object]:
        return {
            "raw_phone": self.raw_phone,
            "phone": self.phone,
            "name": self.name,
            "message": self.message,
            "valid": self.valid,
            "warning": self.warning,
        }


def safe_text(value: object) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def unknown_placeholders(message_template: str) -> list[str]:
    placeholders = set(re.findall(r"{([a-zA-Z_][a-zA-Z0-9_]*)}", message_template))
    return sorted(placeholders - SUPPORTED_PLACEHOLDERS)


def render_message(message_template: str, name: str, phone: str) -> str:
    return (
        message_template.replace("{name}", name or "")
        .replace("{phone}", phone or "")
        .strip()
    )


def build_preview_rows(
    df: pd.DataFrame,
    phone_column: str,
    name_column: str | None,
    message_template: str,
    default_country_code: str,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []

    for _, row in df.iterrows():
        raw_phone = row.get(phone_column)
        phone_result = normalize_phone(raw_phone, default_country_code=default_country_code)
        name = safe_text(row.get(name_column)) if name_column else ""
        message = render_message(message_template, name=name, phone=phone_result.normalized)

        rows.append(
            RecipientPreview(
                raw_phone=safe_text(raw_phone),
                phone=phone_result.normalized,
                name=name,
                message=message,
                valid=phone_result.is_valid,
                warning=phone_result.warning,
            ).as_dict()
        )

    return rows
