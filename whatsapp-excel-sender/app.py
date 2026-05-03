from pathlib import Path
import re
import time

import pandas as pd
import streamlit as st

from sender.whatsapp_sender import WhatsAppSender
from utils.excel_reader import (
    get_sheet_names,
    infer_name_column,
    infer_phone_column,
    read_excel_file,
)
from utils.logger import fetch_logs, init_db, log_message_result
from utils.phone_validator import normalize_phone


SUPPORTED_PLACEHOLDERS = {"name", "phone"}
PROJECT_ROOT = Path(__file__).resolve().parent
EXAMPLE_FILE = PROJECT_ROOT / "examples" / "example_recipients.xlsx"


st.set_page_config(
    page_title="WhatsApp Excel Sender",
    page_icon="WA",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def load_sheet_names(file_bytes: bytes) -> list[str]:
    return get_sheet_names(file_bytes)


@st.cache_data(show_spinner=False)
def load_excel(file_bytes: bytes, sheet_name: str) -> pd.DataFrame:
    return read_excel_file(file_bytes, sheet_name=sheet_name)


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


def build_preview(
    df: pd.DataFrame,
    phone_column: str,
    name_column: str | None,
    message_template: str,
    default_country_code: str,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for _, row in df.iterrows():
        raw_phone = row.get(phone_column)
        phone_result = normalize_phone(raw_phone, default_country_code=default_country_code)
        name = safe_text(row.get(name_column)) if name_column else ""
        message = render_message(message_template, name=name, phone=phone_result.normalized)

        rows.append(
            {
                "raw_phone": safe_text(raw_phone),
                "phone": phone_result.normalized,
                "name": name,
                "message": message,
                "valid": phone_result.is_valid,
                "warning": phone_result.warning,
            }
        )

    return pd.DataFrame(rows)


def show_sample_download() -> None:
    if EXAMPLE_FILE.exists():
        st.download_button(
            "Download example Excel",
            data=EXAMPLE_FILE.read_bytes(),
            file_name="example_recipients.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


init_db()

st.title("WhatsApp Excel Sender")
st.warning(
    "Use this only for opt-in or otherwise authorized recipients. Do not use it for spam, "
    "scraping, harassment, or attempts to bypass WhatsApp limits or login checks."
)

with st.expander("Safety and delivery notes", expanded=True):
    st.write(
        "This app sends only after you preview the recipients and confirm permission. "
        "Dry-run mode is selected by default. Live sending uses your normal WhatsApp Web "
        "session and requires you to log in manually."
    )
    show_sample_download()

uploaded_file = st.file_uploader("Upload Excel file", type=["xlsx"])

if not uploaded_file:
    st.info("Upload an `.xlsx` file with a phone column. Optional columns such as `name` can be used for personalization.")
else:
    file_bytes = uploaded_file.getvalue()

    try:
        sheet_names = load_sheet_names(file_bytes)
        selected_sheet = st.selectbox("Sheet", sheet_names)
        df = load_excel(file_bytes, selected_sheet)
    except Exception as exc:
        st.error(f"Could not read Excel file: {exc}")
        st.stop()

    if df.empty:
        st.error("The selected sheet has no rows.")
        st.stop()

    columns = list(df.columns)
    guessed_phone = infer_phone_column(columns)
    guessed_name = infer_name_column(columns)

    st.subheader("Message Setup")
    left, right = st.columns(2)

    with left:
        phone_column = st.selectbox(
            "Phone number column",
            columns,
            index=columns.index(guessed_phone) if guessed_phone in columns else 0,
        )
        name_options = ["No name column"] + columns
        guessed_name_option = guessed_name if guessed_name in columns else "No name column"
        name_column_selection = st.selectbox(
            "Name column",
            name_options,
            index=name_options.index(guessed_name_option),
        )
        name_column = None if name_column_selection == "No name column" else name_column_selection

    with right:
        default_country_code = st.text_input(
            "Default country code for local numbers",
            placeholder="+90",
            help="Optional. Numbers already starting with + are left unchanged.",
        )
        delay_seconds = st.number_input(
            "Delay between messages",
            min_value=1.0,
            max_value=3600.0,
            value=8.0,
            step=1.0,
            help="Rate limiting helps avoid accidental bursts and gives WhatsApp Web time to load.",
        )
        wait_time_seconds = st.number_input(
            "WhatsApp Web wait time",
            min_value=5,
            max_value=120,
            value=15,
            step=1,
            help="Used only for live pywhatkit sending.",
        )

    message_template = st.text_area(
        "Message",
        height=160,
        placeholder="Hello {name}, this is a reminder for tomorrow's internal training.",
    )

    unsupported = unknown_placeholders(message_template)
    if unsupported:
        st.warning(
            "Unsupported placeholders found: "
            + ", ".join(f"{{{placeholder}}}" for placeholder in unsupported)
            + ". Supported placeholders are {name} and {phone}."
        )

    preview_df = build_preview(
        df=df,
        phone_column=phone_column,
        name_column=name_column,
        message_template=message_template,
        default_country_code=default_country_code,
    )

    valid_count = int(preview_df["valid"].sum()) if not preview_df.empty else 0
    invalid_count = int((~preview_df["valid"]).sum()) if not preview_df.empty else 0

    st.subheader("Preview")
    metric_left, metric_right, metric_total = st.columns(3)
    metric_left.metric("Valid recipients", valid_count)
    metric_right.metric("Invalid recipients", invalid_count)
    metric_total.metric("Total rows", len(preview_df))

    st.dataframe(preview_df, use_container_width=True, hide_index=True)

    if invalid_count:
        st.warning("Invalid rows are skipped during sending and logged as skipped.")

    st.subheader("Send")
    sending_mode = st.radio(
        "Sending mode",
        ["Dry run", "WhatsApp Web via pywhatkit"],
        horizontal=True,
        index=0,
    )
    dry_run = sending_mode == "Dry run"

    if not dry_run:
        st.error(
            "Live mode opens WhatsApp Web and sends through your browser. You must be legally allowed "
            "to contact every recipient, respect WhatsApp terms, and log in manually if prompted."
        )

    permission_confirmed = st.checkbox(
        "I confirm these recipients gave permission to receive this message."
    )

    ready_to_send = (
        bool(message_template.strip())
        and valid_count > 0
        and permission_confirmed
        and not unsupported
    )

    send_label = "Run dry-run simulation" if dry_run else "Send messages"
    if st.button(send_label, disabled=not ready_to_send):
        sender = WhatsAppSender(dry_run=dry_run, wait_time_seconds=wait_time_seconds)
        valid_rows = preview_df[preview_df["valid"]].copy()
        invalid_rows = preview_df[~preview_df["valid"]].copy()

        for _, invalid_row in invalid_rows.iterrows():
            log_message_result(
                phone=invalid_row["phone"] or invalid_row["raw_phone"],
                message=invalid_row["message"],
                status="skipped_invalid",
                error=invalid_row["warning"],
                recipient_name=invalid_row["name"],
                dry_run=dry_run,
            )

        progress = st.progress(0)
        status_box = st.empty()
        results: list[dict[str, object]] = []
        total = len(valid_rows)

        for position, (_, recipient) in enumerate(valid_rows.iterrows(), start=1):
            status_box.write(f"Processing {position} of {total}: {recipient['phone']}")

            result = sender.send_message(
                phone=recipient["phone"],
                message=recipient["message"],
            )

            log_message_result(
                phone=recipient["phone"],
                message=recipient["message"],
                status=result.status,
                error=result.error,
                recipient_name=recipient["name"],
                dry_run=dry_run,
            )

            results.append(
                {
                    "phone": recipient["phone"],
                    "name": recipient["name"],
                    "status": result.status,
                    "error": result.error or "",
                }
            )

            progress.progress(position / total)
            if position < total:
                time.sleep(float(delay_seconds))

        status_box.write("Done.")
        st.success("Run completed. Review the result table and logs below.")
        st.dataframe(pd.DataFrame(results), use_container_width=True, hide_index=True)

st.subheader("Message History")
logs_df = fetch_logs(limit=500)

if logs_df.empty:
    st.caption("No logs yet.")
else:
    st.dataframe(logs_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Export log as CSV",
        data=logs_df.to_csv(index=False).encode("utf-8"),
        file_name="whatsapp_message_logs.csv",
        mime="text/csv",
    )
