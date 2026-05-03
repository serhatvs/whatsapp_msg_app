from io import BytesIO

import pandas as pd


PHONE_KEYWORDS = (
    "phone",
    "mobile",
    "whatsapp",
    "number",
    "contact",
    "gsm",
    "telefon",
    "tel",
)

NAME_KEYWORDS = (
    "name",
    "full name",
    "fullname",
    "first name",
    "ad",
    "isim",
)


def get_sheet_names(file_bytes: bytes) -> list[str]:
    excel_file = pd.ExcelFile(BytesIO(file_bytes), engine="openpyxl")
    return excel_file.sheet_names


def read_excel_file(file_bytes: bytes, sheet_name: str) -> pd.DataFrame:
    df = pd.read_excel(
        BytesIO(file_bytes),
        sheet_name=sheet_name,
        dtype=object,
        engine="openpyxl",
    )
    df = df.dropna(how="all").reset_index(drop=True)
    df.columns = _clean_columns(df.columns)
    return df


def infer_phone_column(columns: list[str]) -> str | None:
    return _infer_column(columns, PHONE_KEYWORDS)


def infer_name_column(columns: list[str]) -> str | None:
    return _infer_column(columns, NAME_KEYWORDS)


def _clean_columns(columns: pd.Index) -> list[str]:
    cleaned: list[str] = []
    seen: dict[str, int] = {}

    for index, column in enumerate(columns, start=1):
        name = str(column).strip()
        if not name or name.lower().startswith("unnamed"):
            name = f"Column {index}"

        if name in seen:
            seen[name] += 1
            name = f"{name} ({seen[name]})"
        else:
            seen[name] = 1

        cleaned.append(name)

    return cleaned


def _infer_column(columns: list[str], keywords: tuple[str, ...]) -> str | None:
    lowered = {column: column.strip().lower() for column in columns}

    for column, value in lowered.items():
        if value in keywords:
            return column

    for column, value in lowered.items():
        if any(keyword in value for keyword in keywords):
            return column

    return None
