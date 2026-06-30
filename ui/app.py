import argparse
import os
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QPlainTextEdit,
    QMessageBox,
)

from automation.config import Settings, load_settings
from automation.runner import AutomationCallbacks, RunSummary, run_automation


def _load_defaults_from_env() -> Settings:
    # Use argparse.Namespace to reuse existing loader with env fallbacks.
    defaults = argparse.Namespace(
        portal_url=None,
        portal_username=None,
        portal_password=None,
        form_url=None,
        delay_per_row=None,
        wait_after_submit=None,
        wait_after_login=None,
        pause_on_empty=None,
        headless=None,
        stop_on_error=None,
        start_row=None,
        month_override=None,
        sheet_mode=None,
        numbering_mode=None,
        numbering_start=None,
    )
    return load_settings(defaults)


class AutomationWorker(QThread):
    log = Signal(str)
    row_error = Signal(int, str)
    finished_ok = Signal(RunSummary)
    failed = Signal(str)

    def __init__(self, file_path: str, settings: Settings):
        super().__init__()
        self.file_path = file_path
        self.settings = settings

    def _log(self, message: str) -> None:
        self.log.emit(message)

    def run(self):
        try:
            callbacks = AutomationCallbacks(
                log=self._log,
                on_row_error=lambda row, exc: self.row_error.emit(
                    row.index, str(exc)
                ),
                prompt_start=lambda: None,  # GUI tidak memakai prompt input.
            )
            summary = run_automation(
                file_path=self.file_path,
                settings=self.settings,
                callbacks=callbacks,
                should_cancel=self.isInterruptionRequested,
            )
            self.finished_ok.emit(summary)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Survey Fasyankes - GUI")
        self.worker: AutomationWorker | None = None
        self.defaults = _load_defaults_from_env()
        self._build_ui()
        self._apply_defaults()

    def _build_ui(self):
        central = QWidget()
        root_layout = QVBoxLayout()

        form_layout = QFormLayout()

        # File picker
        self.file_input = QLineEdit()
        file_btn = QPushButton("Pilih...")
        file_btn.clicked.connect(self._choose_file)
        file_row = QHBoxLayout()
        file_row.addWidget(self.file_input)
        file_row.addWidget(file_btn)
        form_layout.addRow("File Excel", file_row)

        self.engine_combo = QComboBox()
        self.engine_combo.addItems(["selenium", "playwright"])
        self.engine_combo.setCurrentIndex(0)  # Default to Selenium
        form_layout.addRow("Engine", self.engine_combo)

        self.portal_url_input = QLineEdit()
        form_layout.addRow("Portal URL", self.portal_url_input)

        self.portal_username_input = QLineEdit()
        form_layout.addRow("Portal Username", self.portal_username_input)

        self.portal_password_input = QLineEdit()
        self.portal_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        form_layout.addRow("Portal Password", self.portal_password_input)

        self.form_url_input = QLineEdit()
        form_layout.addRow("Form URL (opsional)", self.form_url_input)

        self.start_row_input = QSpinBox()
        self.start_row_input.setMinimum(1)
        form_layout.addRow("Mulai dari baris", self.start_row_input)

        self.sheet_mode_combo = QComboBox()
        self.sheet_mode_combo.addItems(["auto", "first", "all"])
        form_layout.addRow("Mode sheet", self.sheet_mode_combo)

        self.numbering_mode_combo = QComboBox()
        self.numbering_mode_combo.addItems(["auto", "column-q"])
        form_layout.addRow("Mode No.Responden", self.numbering_mode_combo)

        self.numbering_start_input = QLineEdit()
        self.numbering_start_input.setMaxLength(3)
        form_layout.addRow("Nomor awal auto", self.numbering_start_input)

        self.delay_input = QDoubleSpinBox()
        self.delay_input.setMinimum(0)
        self.delay_input.setSingleStep(0.5)
        self.delay_input.setDecimals(1)
        form_layout.addRow("Delay per baris (detik)", self.delay_input)

        self.wait_submit_input = QDoubleSpinBox()
        self.wait_submit_input.setMinimum(0)
        self.wait_submit_input.setSingleStep(0.5)
        self.wait_submit_input.setDecimals(1)
        form_layout.addRow("Delay setelah submit (detik)", self.wait_submit_input)

        self.month_override_input = QLineEdit()
        form_layout.addRow("Bulan override (YYYY-MM)", self.month_override_input)

        self.headless_check = QCheckBox("Jalankan headless")
        self.pause_on_empty_check = QCheckBox("Pause jika ada field kosong")
        self.stop_on_error_check = QCheckBox("Stop saat error")
        self.detach_check = QCheckBox("Biarkan browser tetap terbuka")
        self.screenshot_check = QCheckBox("Screenshot saat error")

        form_layout.addRow(self.headless_check)
        form_layout.addRow(self.pause_on_empty_check)
        form_layout.addRow(self.stop_on_error_check)
        form_layout.addRow(self.detach_check)
        form_layout.addRow(self.screenshot_check)

        buttons_row = QHBoxLayout()
        self.start_btn = QPushButton("Mulai")
        self.cancel_btn = QPushButton("Batalkan")
        self.cancel_btn.setEnabled(False)
        self.start_btn.clicked.connect(self._start_automation)
        self.cancel_btn.clicked.connect(self._cancel_automation)
        buttons_row.addWidget(self.start_btn)
        buttons_row.addWidget(self.cancel_btn)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.status_label = QLabel("Siap.")

        root_layout.addLayout(form_layout)
        root_layout.addLayout(buttons_row)
        root_layout.addWidget(QLabel("Log"))
        root_layout.addWidget(self.log_view, stretch=1)
        root_layout.addWidget(self.status_label)

        central.setLayout(root_layout)
        self.setCentralWidget(central)
        self.resize(700, 650)

    def _apply_defaults(self):
        idx = self.engine_combo.findText(self.defaults.engine)
        if idx >= 0:
            self.engine_combo.setCurrentIndex(idx)
        self.portal_url_input.setText(self.defaults.portal_url)
        self.portal_username_input.setText(self.defaults.portal_username)
        self.portal_password_input.setText(self.defaults.portal_password)
        self.form_url_input.setText(self.defaults.form_url)
        self.start_row_input.setValue(self.defaults.start_row)
        sheet_mode_idx = self.sheet_mode_combo.findText(self.defaults.sheet_mode)
        if sheet_mode_idx >= 0:
            self.sheet_mode_combo.setCurrentIndex(sheet_mode_idx)
        numbering_mode_idx = self.numbering_mode_combo.findText(
            self.defaults.numbering_mode
        )
        if numbering_mode_idx >= 0:
            self.numbering_mode_combo.setCurrentIndex(numbering_mode_idx)
        self.numbering_start_input.setText(self.defaults.numbering_start)
        self.delay_input.setValue(self.defaults.delay_per_row)
        self.wait_submit_input.setValue(self.defaults.wait_after_submit)
        self.month_override_input.setText(self.defaults.month_override or "")
        self.headless_check.setChecked(self.defaults.headless)
        self.pause_on_empty_check.setChecked(self.defaults.pause_on_empty)
        self.stop_on_error_check.setChecked(self.defaults.stop_on_error)
        self.detach_check.setChecked(self.defaults.detach_browser)
        self.screenshot_check.setChecked(self.defaults.screenshot_on_error)

    def _choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih file Excel", os.getcwd(), "Excel Files (*.xlsx *.xls)"
        )
        if path:
            self.file_input.setText(path)

    def _append_log(self, message: str):
        self.log_view.appendPlainText(message)
        self.log_view.verticalScrollBar().setValue(
            self.log_view.verticalScrollBar().maximum()
        )

    def _set_running(self, running: bool):
        self.start_btn.setEnabled(not running)
        self.cancel_btn.setEnabled(running)
        if running:
            self.status_label.setText("Sedang berjalan...")
        else:
            self.status_label.setText("Siap.")

    def _build_settings_from_form(self) -> Settings:
        return Settings(
            engine=self.engine_combo.currentText(),
            portal_url=self.portal_url_input.text().strip(),
            portal_username=self.portal_username_input.text().strip(),
            portal_password=self.portal_password_input.text().strip(),
            form_url=self.form_url_input.text().strip(),
            delay_per_row=self.delay_input.value(),
            wait_after_submit=self.wait_submit_input.value(),
            wait_after_login=False,  # GUI tidak memerlukan jeda prompt manual.
            pause_on_empty=self.pause_on_empty_check.isChecked(),
            headless=self.headless_check.isChecked(),
            detach_browser=self.detach_check.isChecked(),
            stop_on_error=self.stop_on_error_check.isChecked(),
            screenshot_on_error=self.screenshot_check.isChecked(),
            start_row=self.start_row_input.value(),
            month_override=self.month_override_input.text().strip() or None,
            sheet_mode=self.sheet_mode_combo.currentText(),
            numbering_mode=self.numbering_mode_combo.currentText(),
            numbering_start=self.numbering_start_input.text().strip(),
        )

    def _validate_inputs(self) -> bool:
        file_path = self.file_input.text().strip()
        if not file_path:
            QMessageBox.warning(self, "Validasi", "Pilih file Excel terlebih dahulu.")
            return False

        if not Path(file_path).exists():
            QMessageBox.warning(
                self, "Validasi", "File Excel tidak ditemukan di path tersebut."
            )
            return False

        settings = self._build_settings_from_form()
        if settings.numbering_mode == "auto":
            numbering_start = settings.numbering_start
            if not (len(numbering_start) == 3 and numbering_start.isdigit()):
                QMessageBox.warning(
                    self,
                    "Validasi",
                    "Nomor awal auto wajib 3 digit, contoh: 001.",
                )
                return False

        if not settings.portal_url and not settings.form_url:
            QMessageBox.warning(
                self,
                "Validasi",
                "Isi Portal URL atau Form URL agar otomasi tahu target halaman.",
            )
            return False

        return True

    def _start_automation(self):
        if self.worker and self.worker.isRunning():
            return

        if not self._validate_inputs():
            return

        file_path = self.file_input.text().strip()
        settings = self._build_settings_from_form()
        self.worker = AutomationWorker(file_path=file_path, settings=settings)
        self.worker.log.connect(self._append_log)
        self.worker.row_error.connect(self._handle_row_error)
        self.worker.finished_ok.connect(self._handle_finished)
        self.worker.failed.connect(self._handle_failed)
        self.worker.start()
        self._append_log("Memulai otomasi...")
        self._set_running(True)

    def _cancel_automation(self):
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self._append_log("Meminta pembatalan...")

    @Slot(int, str)
    def _handle_row_error(self, row_index: int, message: str):
        self._append_log(f"Baris {row_index}: {message}")

    @Slot(RunSummary)
    def _handle_finished(self, summary: RunSummary):
        note = " (selesai sebagian)" if summary.stopped_early else ""
        self._append_log(
            f"Selesai. Berhasil {summary.success_rows}/{summary.total_rows}, "
            f"Gagal {summary.failed_rows}.{note}"
        )
        self._set_running(False)
        self.worker = None

    @Slot(str)
    def _handle_failed(self, message: str):
        self._append_log(f"Gagal: {message}")
        QMessageBox.critical(self, "Error", message)
        self._set_running(False)
        self.worker = None


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
