from dataclasses import dataclass
import time
from pathlib import Path


@dataclass(frozen=True)
class SendResult:
    status: str
    error: str | None = None


class WhatsAppSender:
    """Small sender interface used by the desktop app.

    The GUI depends only on send_message(phone, message). A future sender that
    uses the official WhatsApp Business Cloud API can replace this class while
    keeping the same method contract.
    """

    def __init__(self, dry_run: bool = True, wait_time_seconds: int = 30) -> None:
        self.dry_run = dry_run
        self.wait_time_seconds = wait_time_seconds
        self._driver = None

    def send_message(self, phone: str, message: str) -> SendResult:
        if self.dry_run:
            time.sleep(0.2)
            return SendResult(status="dry_run_success")

        try:
            self._send_with_selenium(phone=phone, message=message)
            return SendResult(status="sent")
        except (Exception, SystemExit) as exc:
            return SendResult(status="failed", error=str(exc))

    def close(self) -> None:
        if self._driver is not None:
            self._driver.quit()
            self._driver = None

    def _send_with_selenium(self, phone: str, message: str) -> None:
        """Send through WhatsApp Web without bypassing login or QR checks."""
        from selenium.webdriver.common.by import By
        from selenium.webdriver.common.keys import Keys
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait

        driver = self._get_driver()
        wait = WebDriverWait(driver, self.wait_time_seconds)
        digits_only = "".join(character for character in phone if character.isdigit())
        driver.get(f"https://web.whatsapp.com/send?phone={digits_only}")

        try:
            message_box = wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "footer div[contenteditable='true'][role='textbox']")
                )
            )
        except Exception as exc:
            raise RuntimeError(
                "Could not find the WhatsApp Web message box. Log in manually if QR is shown, "
                "check that the number is valid, then try again."
            ) from exc

        message_box.click()
        self._type_message(message_box, message, Keys)
        message_box.send_keys(Keys.ENTER)
        time.sleep(1.0)

    def _get_driver(self):
        if self._driver is not None:
            return self._driver

        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.common.exceptions import WebDriverException
        except ImportError as exc:
            raise RuntimeError(
                "selenium is not installed. Run `pip install -r requirements.txt`."
            ) from exc

        profile_dir = Path.home() / ".local" / "share" / "whatsapp-excel-desktop" / "chrome-profile"
        profile_dir.mkdir(parents=True, exist_ok=True)

        options = Options()
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")

        try:
            self._driver = webdriver.Chrome(options=options)
        except WebDriverException as exc:
            raise RuntimeError(
                "Could not start Chrome/Chromium for WhatsApp Web. Install Google Chrome "
                "or Chromium, then try again. Selenium Manager will handle the driver."
            ) from exc

        return self._driver

    def _type_message(self, message_box, message: str, keys) -> None:
        lines = message.splitlines() or [message]
        for index, line in enumerate(lines):
            if index:
                message_box.send_keys(keys.SHIFT, keys.ENTER)
            if line:
                message_box.send_keys(line)
