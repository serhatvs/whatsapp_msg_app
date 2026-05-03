# WhatsApp Excel Desktop Sender

This is a local Linux desktop application, not a web app. It opens a normal desktop window built with PySide6, reads phone numbers from an Excel file, previews recipients, and can send a user-written WhatsApp message one recipient at a time.

The app is designed only for opt-in or otherwise authorized internal/educational announcements.

## Safety Notes

- Only message people who gave permission to receive the message.
- Do not use this app for spam, harassment, scraping, or account abuse.
- The app does not bypass WhatsApp login, QR login, rate limits, anti-spam systems, or security protections.
- Dry-run mode is enabled by default.
- Live sending requires the permission confirmation checkbox and one extra confirmation dialog.
- Messages are sent one by one with a configurable delay.
- For production or higher-volume use, prefer the official WhatsApp Business Cloud API when approved for your use case.

## Features

- Linux desktop GUI with a light, simple interface.
- Excel `.xlsx` file picker.
- Sheet selector.
- Automatic phone/name column detection.
- Manual phone number column selector.
- Optional name column selector.
- Message box with `{name}` and `{phone}` placeholders.
- Recipient preview table before sending.
- Phone normalization and validation.
- Dry-run checkbox enabled by default.
- Required permission confirmation checkbox.
- Configurable delay/rate limiting.
- Worker thread for sending so the UI does not freeze.
- SQLite message history.
- Export logs as CSV.
- Sender module isolated for future replacement with the WhatsApp Business Cloud API.
- Live mode uses Selenium with Chrome/Chromium and WhatsApp Web.

## Project Structure

```text
whatsapp-excel-desktop/
  main.py
  requirements.txt
  README.md
  sender/
    __init__.py
    whatsapp_sender.py
  utils/
    __init__.py
    excel_reader.py
    phone_validator.py
    message_builder.py
    logger.py
  ui/
    __init__.py
    main_window.py
  data/
    logs/
  examples/
    example_recipients.xlsx
```

## Setup

From inside `whatsapp-excel-desktop/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Live mode needs Google Chrome or Chromium installed. Selenium Manager handles the matching browser driver on recent Selenium versions.

```bash
sudo apt-get install chromium-browser
```

Package names differ by distribution. On some systems the package is called `chromium`, `google-chrome-stable`, or is installed through the browser vendor package.

## Run

```bash
python main.py
```

This starts a normal desktop window. It does not start Streamlit, Flask, FastAPI, React, Vite, or any browser-based frontend.

## Example Excel Format

An example file is included at `examples/example_recipients.xlsx`.

| phone | name | group |
| --- | --- | --- |
| +905551112233 | Ayse Yilmaz | Staff |
| +905551112244 | Mehmet Demir | Students |
| 05551112255 | Zeynep Kaya | Staff |

Notes:

- Use a `phone` column or a similar name such as `mobile`, `whatsapp`, `number`, or `telefon`.
- Use a `name` column if you want `{name}` personalization.
- Numbers starting with `+` are treated as country-code numbers.
- For local numbers such as `05551112255`, set a default country code such as `+90`.
- After normalization, numbers should look like `+905551112233`.

## Message Placeholders

Supported placeholders:

```text
{name}
{phone}
```

Example:

```text
Hello {name}, this is a reminder for tomorrow's internal training.
```

## Dry-Run Mode

Dry-run mode is enabled by default. It simulates sending, updates the progress bar, and writes log rows without contacting WhatsApp.

Use dry-run first to confirm:

- the correct Excel file is loaded
- the phone column is correct
- the final message preview is correct
- invalid rows are skipped as expected

## Live Sending Limitations

Live mode uses Selenium, which opens WhatsApp Web in a local Chrome/Chromium browser window.

Important limitations:

- You must manually log in to WhatsApp Web if prompted.
- The app does not automate QR login or bypass any protection.
- Browser focus, network speed, and WhatsApp Web loading time may affect delivery.
- The app stores a normal Selenium browser profile at `~/.local/share/whatsapp-excel-desktop/chrome-profile` so WhatsApp Web can remember your manual login.
- This is suitable for small internal workflows, not high-volume automation.
- Respect WhatsApp terms, local law, and recipient consent.

## Logs

Logs are stored locally in:

```text
data/logs/message_history.sqlite3
```

Each row includes:

- timestamp
- phone
- name
- final message
- status
- error
- dry-run flag

Use the `Export log CSV` button in the app to save a CSV file.

## What Changed From The Web App Version

The previous Streamlit web UI was removed. The replacement is a PySide6 Linux desktop app started with:

```bash
python main.py
```

The reusable pieces were rebuilt as desktop-friendly modules: Excel reading, phone validation, message building, logging, and a replaceable WhatsApp sender.
