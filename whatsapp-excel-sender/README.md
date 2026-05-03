# WhatsApp Excel Sender

A beginner-friendly Streamlit app for sending internal or educational announcements to opt-in WhatsApp recipients from an Excel file.

This project is designed for authorized messaging only. It includes a preview step, permission confirmation checkbox, configurable delay, dry-run mode by default, and local message logs.

## Safety Notes

- Only message people who explicitly gave permission to receive the message.
- Do not use this app for spam, harassment, scraping, bulk abuse, or bypassing WhatsApp limits.
- This app does not bypass WhatsApp Web login, QR login, CAPTCHA, rate limits, or account restrictions.
- Live sending depends on your normal WhatsApp Web session and your responsibility to follow WhatsApp terms and local law.
- Dry-run mode is enabled by default and should be used for testing.
- For production use, prefer the official WhatsApp Business Cloud API when it is appropriate and approved for your use case.

## Features

- Upload `.xlsx` Excel files.
- Automatically guesses phone and name columns.
- Lets you choose the phone column and optional name column.
- Supports `{name}` and `{phone}` placeholders.
- Normalizes phone numbers by removing spaces, dashes, parentheses, and dots.
- Accepts country-code numbers such as `+905551112233`.
- Optional default country code for local numbers.
- Shows a preview table before sending.
- Requires permission confirmation before sending.
- Sends one by one with a configurable delay.
- Logs success, failure, skipped invalid rows, message text, and timestamps to SQLite.
- Exports logs as CSV.
- Keeps the sender implementation isolated in `sender/whatsapp_sender.py`.

## Project Structure

```text
whatsapp-excel-sender/
  app.py
  requirements.txt
  README.md
  sender/
    __init__.py
    whatsapp_sender.py
  utils/
    __init__.py
    excel_reader.py
    phone_validator.py
    logger.py
  data/
    logs/
  examples/
    example_recipients.xlsx
```

## Setup

1. Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the app:

```bash
streamlit run app.py
```

## Example Excel Format

An example file is included at `examples/example_recipients.xlsx`.

| phone | name | group |
| --- | --- | --- |
| +905551112233 | Ayse Yilmaz | Staff |
| +905551112244 | Mehmet Demir | Students |
| 05551112255 | Zeynep Kaya | Staff |

Notes:

- Use a `phone` column or a similar name such as `mobile`, `whatsapp`, or `telefon`.
- Use a `name` column if you want `{name}` personalization.
- If numbers do not start with `+`, set a default country code in the app.
- The app expects valid E.164-style numbers after normalization, for example `+905551112233`.

## Usage

1. Open the Streamlit app.
2. Upload an `.xlsx` file.
3. Select the sheet, phone column, and optional name column.
4. Write a message such as:

```text
Hello {name}, this is a reminder for tomorrow's internal training.
```

5. Review the preview table.
6. Keep `Dry run` selected for testing.
7. Check the permission confirmation box only if all recipients opted in.
8. Run the dry-run simulation or switch to live mode when you are ready.
9. Review logs in the Message History section.
10. Export logs as CSV if needed.

## Live Sending With pywhatkit

Live mode uses `pywhatkit`, which opens WhatsApp Web in your browser and sends messages through your own logged-in session.

Important limitations:

- You must manually log in to WhatsApp Web if prompted.
- The browser window/tab must stay available while messages are being sent.
- Network speed and WhatsApp Web loading time can affect delivery.
- pywhatkit is suitable for simple internal workflows, not high-volume production messaging.
- The app intentionally does not include session bypasses or automated QR login handling.
- On some Linux systems, pywhatkit/pyautogui may require tkinter support, for example the `python3-tk` system package.

## Replacing the Sender Later

The UI calls only this method:

```python
sender.send_message(phone, message)
```

To use the official WhatsApp Business Cloud API later, replace or extend `sender/whatsapp_sender.py` while preserving that method contract. Keep the preview, confirmation, rate limit, and logging behavior in place.

## Logs

Logs are stored locally in:

```text
data/logs/message_history.sqlite3
```

Each log entry includes:

- timestamp
- phone
- recipient name
- message
- status
- error
- dry-run flag

You can export recent logs from the app as CSV.
