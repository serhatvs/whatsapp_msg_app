import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("WhatsApp Excel Desktop Sender")
    app.setStyle("Fusion")

    window = MainWindow()
    window.resize(1180, 820)
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
