from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
from PySide6.QtCore import QObject, QThread, Qt, Signal
from PySide6.QtGui import QColor, QBrush, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from sender.whatsapp_sender import WhatsAppSender
from utils.excel_reader import (
    get_sheet_names,
    infer_name_column,
    infer_phone_column,
    read_excel_file,
)
from utils.logger import export_logs_to_csv, fetch_logs, init_db, log_message_result
from utils.message_builder import build_preview_rows, unknown_placeholders


class SendWorker(QObject):
    progress_changed = Signal(int, int)
    log_line = Signal(str)
    row_finished = Signal(dict)
    finished = Signal(int, int, int)

    def __init__(
        self,
        rows: list[dict[str, object]],
        dry_run: bool,
        delay_seconds: float,
        wait_time_seconds: int,
    ) -> None:
        super().__init__()
        self.rows = rows
        self.dry_run = dry_run
        self.delay_seconds = delay_seconds
        self.wait_time_seconds = wait_time_seconds

    def run(self) -> None:
        sender = WhatsAppSender(
            dry_run=self.dry_run,
            wait_time_seconds=self.wait_time_seconds,
        )
        sent_count = 0
        failed_count = 0
        skipped_count = 0
        total = len(self.rows)
        valid_indexes = [index for index, row in enumerate(self.rows) if row["valid"]]

        try:
            for index, row in enumerate(self.rows):
                phone = str(row["phone"] or row["raw_phone"])
                name = str(row["name"] or "")
                message = str(row["message"] or "")

                if not row["valid"]:
                    status = "skipped_invalid"
                    error = str(row["warning"] or "Invalid recipient.")
                    skipped_count += 1
                    self.log_line.emit(f"Skipped invalid row: {phone} - {error}")
                else:
                    self.log_line.emit(f"Sending to {phone}...")
                    result = sender.send_message(phone=phone, message=message)
                    status = result.status
                    error = result.error or ""
                    if status in {"sent", "dry_run_success"}:
                        sent_count += 1
                        self.log_line.emit(f"{status}: {phone}")
                    else:
                        failed_count += 1
                        self.log_line.emit(f"failed: {phone} - {error}")

                log_message_result(
                    phone=phone,
                    message=message,
                    status=status,
                    error=error,
                    recipient_name=name,
                    dry_run=self.dry_run,
                )

                self.row_finished.emit(
                    {
                        "phone": phone,
                        "name": name,
                        "status": status,
                        "error": error,
                    }
                )
                self.progress_changed.emit(index + 1, total)

                if row["valid"] and valid_indexes and index != valid_indexes[-1]:
                    time.sleep(self.delay_seconds)
        finally:
            sender.close()

        self.finished.emit(sent_count, failed_count, skipped_count)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        init_db()
        self.setWindowTitle("WhatsApp Excel Desktop Sender")

        self.excel_path: Path | None = None
        self.df: pd.DataFrame | None = None
        self.preview_rows: list[dict[str, object]] = []
        self.worker_thread: QThread | None = None
        self.worker: SendWorker | None = None

        self._build_ui()
        self._connect_signals()
        self._apply_light_style()
        self._append_log("Ready. Dry-run mode is enabled by default.")
        self._refresh_log_summary()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        title = QLabel("WhatsApp Excel Desktop Sender")
        title.setObjectName("Title")
        subtitle = QLabel("Linux desktop tool for opt-in internal or educational announcements.")
        subtitle.setObjectName("Subtitle")

        warning = QLabel(
            "Use only for recipients who gave permission. This app does not bypass "
            "WhatsApp login, QR login, rate limits, anti-spam systems, or security protections."
        )
        warning.setObjectName("WarningBanner")
        warning.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(warning)

        top_grid = QGridLayout()
        top_grid.setColumnStretch(0, 1)
        top_grid.setColumnStretch(1, 1)
        layout.addLayout(top_grid)

        top_grid.addWidget(self._build_file_group(), 0, 0)
        top_grid.addWidget(self._build_settings_group(), 0, 1)

        layout.addWidget(self._build_message_group())
        layout.addWidget(self._build_preview_group(), stretch=1)
        layout.addWidget(self._build_send_group())
        layout.addWidget(self._build_log_group())

    def _build_file_group(self) -> QGroupBox:
        group = QGroupBox("Excel File")
        layout = QVBoxLayout(group)

        file_row = QHBoxLayout()
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)
        self.file_path_edit.setPlaceholderText("Choose an .xlsx file")
        self.browse_button = QPushButton("Browse...")
        file_row.addWidget(self.file_path_edit, stretch=1)
        file_row.addWidget(self.browse_button)

        form = QFormLayout()
        self.sheet_combo = QComboBox()
        self.sheet_combo.setEnabled(False)
        self.phone_combo = QComboBox()
        self.phone_combo.setEnabled(False)
        self.name_combo = QComboBox()
        self.name_combo.setEnabled(False)
        form.addRow("Sheet", self.sheet_combo)
        form.addRow("Phone column", self.phone_combo)
        form.addRow("Name column", self.name_combo)

        layout.addLayout(file_row)
        layout.addLayout(form)
        return group

    def _build_settings_group(self) -> QGroupBox:
        group = QGroupBox("Settings")
        form = QFormLayout(group)

        self.default_country_edit = QLineEdit()
        self.default_country_edit.setPlaceholderText("+90")
        self.default_country_edit.setToolTip(
            "Optional. Local numbers are combined with this country code."
        )

        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(1.0, 3600.0)
        self.delay_spin.setDecimals(1)
        self.delay_spin.setSingleStep(1.0)
        self.delay_spin.setValue(8.0)
        self.delay_spin.setSuffix(" sec")

        self.wait_time_spin = QSpinBox()
        self.wait_time_spin.setRange(10, 180)
        self.wait_time_spin.setValue(45)
        self.wait_time_spin.setSuffix(" sec")
        self.wait_time_spin.setToolTip("Used only when live Selenium sending is selected.")

        form.addRow("Default country code", self.default_country_edit)
        form.addRow("Delay between messages", self.delay_spin)
        form.addRow("WhatsApp Web wait time", self.wait_time_spin)
        return group

    def _build_message_group(self) -> QGroupBox:
        group = QGroupBox("Message")
        layout = QVBoxLayout(group)

        helper = QLabel("Supported placeholders: {name} and {phone}")
        helper.setObjectName("HelperText")
        self.message_edit = QTextEdit()
        self.message_edit.setPlaceholderText(
            "Hello {name}, this is a reminder for tomorrow's internal training."
        )
        self.message_edit.setMinimumHeight(110)

        self.placeholder_warning = QLabel("")
        self.placeholder_warning.setObjectName("InlineWarning")
        self.placeholder_warning.setWordWrap(True)

        layout.addWidget(helper)
        layout.addWidget(self.message_edit)
        layout.addWidget(self.placeholder_warning)
        return group

    def _build_preview_group(self) -> QGroupBox:
        group = QGroupBox("Recipient Preview")
        layout = QVBoxLayout(group)

        self.preview_summary = QLabel("No file loaded.")
        self.preview_table = QTableWidget(0, 6)
        self.preview_table.setHorizontalHeaderLabels(
            ["Raw phone", "Normalized phone", "Name", "Message", "Valid", "Warning"]
        )
        self.preview_table.setAlternatingRowColors(True)
        self.preview_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.preview_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.preview_table.verticalHeader().setVisible(False)
        header = self.preview_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)

        layout.addWidget(self.preview_summary)
        layout.addWidget(self.preview_table)
        return group

    def _build_send_group(self) -> QGroupBox:
        group = QGroupBox("Send")
        layout = QVBoxLayout(group)

        option_row = QHBoxLayout()
        self.dry_run_checkbox = QCheckBox("Dry-run mode")
        self.dry_run_checkbox.setChecked(True)
        self.permission_checkbox = QCheckBox(
            "I confirm these recipients gave permission to receive this message."
        )
        option_row.addWidget(self.dry_run_checkbox)
        option_row.addWidget(self.permission_checkbox, stretch=1)

        action_row = QHBoxLayout()
        self.start_button = QPushButton("Start")
        self.start_button.setEnabled(False)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        action_row.addWidget(self.start_button)
        action_row.addWidget(self.progress_bar, stretch=1)

        layout.addLayout(option_row)
        layout.addLayout(action_row)
        return group

    def _build_log_group(self) -> QGroupBox:
        group = QGroupBox("Logs")
        layout = QVBoxLayout(group)

        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setMinimumHeight(120)

        button_row = QHBoxLayout()
        self.export_button = QPushButton("Export log CSV")
        self.refresh_logs_button = QPushButton("Refresh saved log summary")
        button_row.addWidget(self.export_button)
        button_row.addWidget(self.refresh_logs_button)
        button_row.addStretch(1)

        layout.addWidget(self.log_output)
        layout.addLayout(button_row)
        return group

    def _connect_signals(self) -> None:
        self.browse_button.clicked.connect(self._choose_excel_file)
        self.sheet_combo.currentTextChanged.connect(self._load_selected_sheet)
        self.phone_combo.currentTextChanged.connect(self._refresh_preview)
        self.name_combo.currentTextChanged.connect(self._refresh_preview)
        self.default_country_edit.textChanged.connect(self._refresh_preview)
        self.message_edit.textChanged.connect(self._refresh_preview)
        self.permission_checkbox.stateChanged.connect(self._update_start_button)
        self.dry_run_checkbox.stateChanged.connect(self._update_start_button)
        self.start_button.clicked.connect(self._start_sending)
        self.export_button.clicked.connect(self._export_logs)
        self.refresh_logs_button.clicked.connect(self._refresh_log_summary)

    def _choose_excel_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose Excel file",
            "",
            "Excel files (*.xlsx)",
        )
        if not file_path:
            return

        self.excel_path = Path(file_path)
        self.file_path_edit.setText(str(self.excel_path))

        try:
            sheet_names = get_sheet_names(self.excel_path)
        except Exception as exc:
            QMessageBox.critical(self, "Excel error", f"Could not read workbook: {exc}")
            self._append_log(f"Excel error: {exc}")
            return

        self.sheet_combo.blockSignals(True)
        self.sheet_combo.clear()
        self.sheet_combo.addItems(sheet_names)
        self.sheet_combo.setEnabled(True)
        self.sheet_combo.blockSignals(False)
        self._load_selected_sheet()

    def _load_selected_sheet(self) -> None:
        if not self.excel_path or not self.sheet_combo.currentText():
            return

        try:
            self.df = read_excel_file(self.excel_path, self.sheet_combo.currentText())
        except Exception as exc:
            QMessageBox.critical(self, "Excel error", f"Could not read sheet: {exc}")
            self._append_log(f"Excel error: {exc}")
            return

        if self.df.empty:
            QMessageBox.warning(self, "Empty sheet", "The selected sheet has no rows.")
            self.preview_rows = []
            self._populate_preview_table()
            return

        self._populate_column_selectors(list(self.df.columns))
        self._append_log(f"Loaded {len(self.df)} rows from {self.excel_path.name}.")
        self._refresh_preview()

    def _populate_column_selectors(self, columns: list[str]) -> None:
        guessed_phone = infer_phone_column(columns)
        guessed_name = infer_name_column(columns)

        self.phone_combo.blockSignals(True)
        self.name_combo.blockSignals(True)

        self.phone_combo.clear()
        self.phone_combo.addItems(columns)
        self.phone_combo.setEnabled(True)
        if guessed_phone in columns:
            self.phone_combo.setCurrentText(guessed_phone)

        self.name_combo.clear()
        self.name_combo.addItem("No name column")
        self.name_combo.addItems(columns)
        self.name_combo.setEnabled(True)
        if guessed_name in columns:
            self.name_combo.setCurrentText(guessed_name)

        self.phone_combo.blockSignals(False)
        self.name_combo.blockSignals(False)

    def _refresh_preview(self) -> None:
        if self.df is None or not self.phone_combo.currentText():
            self.preview_rows = []
            self._populate_preview_table()
            self._update_start_button()
            return

        message_template = self.message_edit.toPlainText()
        unknown = unknown_placeholders(message_template)
        if unknown:
            placeholders = ", ".join(f"{{{placeholder}}}" for placeholder in unknown)
            self.placeholder_warning.setText(
                f"Unsupported placeholders: {placeholders}. Only {{name}} and {{phone}} are supported."
            )
        else:
            self.placeholder_warning.setText("")

        name_column = self.name_combo.currentText()
        if name_column == "No name column":
            name_column = None

        try:
            self.preview_rows = build_preview_rows(
                df=self.df,
                phone_column=self.phone_combo.currentText(),
                name_column=name_column,
                message_template=message_template,
                default_country_code=self.default_country_edit.text(),
            )
        except Exception as exc:
            self.preview_rows = []
            self._append_log(f"Preview error: {exc}")

        self._populate_preview_table()
        self._update_start_button()

    def _populate_preview_table(self) -> None:
        self.preview_table.setRowCount(len(self.preview_rows))
        invalid_brush = QBrush(QColor("#fff1f2"))
        valid_brush = QBrush(QColor("#f8fafc"))

        for row_index, row in enumerate(self.preview_rows):
            values = [
                row["raw_phone"],
                row["phone"],
                row["name"],
                row["message"],
                "Yes" if row["valid"] else "No",
                row["warning"],
            ]

            for column_index, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setBackground(valid_brush if row["valid"] else invalid_brush)
                self.preview_table.setItem(row_index, column_index, item)

        total = len(self.preview_rows)
        valid_count = sum(1 for row in self.preview_rows if row["valid"])
        invalid_count = total - valid_count
        if total:
            self.preview_summary.setText(
                f"{valid_count} valid recipients, {invalid_count} invalid rows, {total} total rows."
            )
        else:
            self.preview_summary.setText("No recipients to preview.")

    def _update_start_button(self) -> None:
        valid_count = sum(1 for row in self.preview_rows if row["valid"])
        has_message = bool(self.message_edit.toPlainText().strip())
        has_unknown_placeholders = bool(unknown_placeholders(self.message_edit.toPlainText()))
        confirmed = self.permission_checkbox.isChecked()
        is_ready = (
            self.worker_thread is None
            and valid_count > 0
            and has_message
            and confirmed
            and not has_unknown_placeholders
        )
        self.start_button.setEnabled(is_ready)

        if self.dry_run_checkbox.isChecked():
            self.start_button.setText("Start dry-run")
        else:
            self.start_button.setText("Send real WhatsApp messages")

    def _start_sending(self) -> None:
        if not self.preview_rows:
            QMessageBox.warning(self, "No recipients", "Load an Excel file and preview recipients first.")
            return

        if not self.permission_checkbox.isChecked():
            QMessageBox.warning(
                self,
                "Permission required",
                "Confirm that recipients gave permission before sending.",
            )
            return

        dry_run = self.dry_run_checkbox.isChecked()
        if not dry_run:
            answer = QMessageBox.warning(
                self,
                "Confirm live sending",
                "Live mode will send real WhatsApp messages through your WhatsApp Web session. "
                "A Chrome/Chromium window will open, and you must manually log in if prompted. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self.progress_bar.setValue(0)
        self.start_button.setEnabled(False)
        self._append_log("Starting dry-run..." if dry_run else "Starting live send...")

        thread = QThread(self)
        worker = SendWorker(
            rows=self.preview_rows.copy(),
            dry_run=dry_run,
            delay_seconds=float(self.delay_spin.value()),
            wait_time_seconds=int(self.wait_time_spin.value()),
        )
        self.worker_thread = thread
        self.worker = worker
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.progress_changed.connect(self._on_worker_progress)
        worker.log_line.connect(self._append_log)
        worker.row_finished.connect(self._on_row_finished)
        worker.finished.connect(self._on_worker_finished)
        worker.finished.connect(lambda *_args, thread=thread: thread.quit())
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._clear_worker_state)
        thread.finished.connect(thread.deleteLater)
        thread.start()

    def _on_worker_progress(self, current: int, total: int) -> None:
        percent = int((current / total) * 100) if total else 0
        self.progress_bar.setValue(percent)

    def _on_row_finished(self, result: dict[str, object]) -> None:
        if result.get("error"):
            self._append_log(
                f"Result: {result['status']} - {result['phone']} - {result['error']}"
            )
        else:
            self._append_log(f"Result: {result['status']} - {result['phone']}")

    def _on_worker_finished(self, sent_count: int, failed_count: int, skipped_count: int) -> None:
        self._append_log(
            f"Finished. Success/dry-run: {sent_count}, failed: {failed_count}, skipped: {skipped_count}."
        )
        self._refresh_log_summary()

    def _clear_worker_state(self) -> None:
        self.worker = None
        self.worker_thread = None
        self._update_start_button()

    def _export_logs(self) -> None:
        destination, _ = QFileDialog.getSaveFileName(
            self,
            "Export message log",
            "whatsapp_message_logs.csv",
            "CSV files (*.csv)",
        )
        if not destination:
            return

        try:
            row_count = export_logs_to_csv(destination)
        except Exception as exc:
            QMessageBox.critical(self, "Export error", f"Could not export logs: {exc}")
            self._append_log(f"Export error: {exc}")
            return

        QMessageBox.information(self, "Export complete", f"Exported {row_count} log rows.")
        self._append_log(f"Exported {row_count} log rows to {destination}.")

    def _refresh_log_summary(self) -> None:
        try:
            logs = fetch_logs(limit=5)
        except Exception as exc:
            self._append_log(f"Could not read saved logs: {exc}")
            return

        if not logs:
            self._append_log("Saved log history is empty.")
            return

        self._append_log("Recent saved logs:")
        for row in logs:
            dry_run = "dry-run" if row["dry_run"] else "live"
            self._append_log(
                f"  {row['timestamp']} | {dry_run} | {row['status']} | {row['phone']}"
            )

    def _append_log(self, text: str) -> None:
        self.log_output.append(text)
        self.log_output.moveCursor(QTextCursor.MoveOperation.End)

    def _apply_light_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget {
                background: #f6f8fb;
                color: #1f2937;
                font-size: 13px;
            }
            QLabel#Title {
                font-size: 24px;
                font-weight: 700;
                color: #111827;
            }
            QLabel#Subtitle {
                color: #4b5563;
            }
            QLabel#WarningBanner {
                background: #fff7ed;
                border: 1px solid #fed7aa;
                border-radius: 8px;
                color: #7c2d12;
                padding: 10px 12px;
            }
            QLabel#HelperText {
                color: #475569;
            }
            QLabel#InlineWarning {
                color: #b45309;
            }
            QGroupBox {
                background: #ffffff;
                border: 1px solid #d8dee9;
                border-radius: 8px;
                margin-top: 12px;
                padding: 12px;
                font-weight: 600;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 4px;
                color: #334155;
            }
            QLineEdit,
            QTextEdit,
            QComboBox,
            QSpinBox,
            QDoubleSpinBox,
            QTableWidget {
                background: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 6px;
                font-weight: 400;
            }
            QTableWidget {
                gridline-color: #e2e8f0;
                alternate-background-color: #f8fafc;
            }
            QHeaderView::section {
                background: #eef2f7;
                border: 0;
                border-right: 1px solid #d8dee9;
                padding: 7px;
                font-weight: 600;
            }
            QPushButton {
                background: #2563eb;
                border: 1px solid #1d4ed8;
                border-radius: 6px;
                color: #ffffff;
                padding: 8px 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: #1d4ed8;
            }
            QPushButton:disabled {
                background: #cbd5e1;
                border-color: #cbd5e1;
                color: #64748b;
            }
            QCheckBox {
                background: transparent;
                font-weight: 400;
            }
            QProgressBar {
                background: #e2e8f0;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                text-align: center;
                height: 20px;
                font-weight: 600;
            }
            QProgressBar::chunk {
                background: #22c55e;
                border-radius: 5px;
            }
            """
        )
