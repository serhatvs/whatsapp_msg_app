from dataclasses import dataclass
import time


@dataclass(frozen=True)
class SendResult:
    status: str
    error: str | None = None


class WhatsAppSender:
    """Replaceable sender wrapper.

    The Streamlit app depends on this small interface instead of importing
    pywhatkit directly. A future WhatsApp Business Cloud API implementation can
    keep the same send_message(phone, message) method and swap in here.
    """

    def __init__(self, dry_run: bool = True, wait_time_seconds: int = 15) -> None:
        self.dry_run = dry_run
        self.wait_time_seconds = wait_time_seconds

    def send_message(self, phone: str, message: str) -> SendResult:
        if self.dry_run:
            # Keep dry-runs fast but realistic enough for progress/log testing.
            time.sleep(0.2)
            return SendResult(status="dry_run_success")

        try:
            self._send_with_pywhatkit(phone=phone, message=message)
            return SendResult(status="sent")
        except (Exception, SystemExit) as exc:
            return SendResult(status="failed", error=str(exc))

    def _send_with_pywhatkit(self, phone: str, message: str) -> None:
        """Send through WhatsApp Web without bypassing login or session checks."""
        try:
            import pywhatkit
        except (ImportError, SystemExit) as exc:
            raise RuntimeError(
                "pywhatkit could not be initialized. Run `pip install -r requirements.txt`; "
                "on Linux, you may also need tkinter support such as `python3-tk`."
            ) from exc

        pywhatkit.sendwhatmsg_instantly(
            phone_no=phone,
            message=message,
            wait_time=self.wait_time_seconds,
            tab_close=False,
        )
