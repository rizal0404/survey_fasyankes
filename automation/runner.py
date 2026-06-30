import time
from dataclasses import dataclass
from typing import Callable

from .config import DEFAULT_UNIT_MAPPING, Settings, resolve_unit_label
from .data_loader import DataRow, load_rows


@dataclass
class AutomationCallbacks:
    """
    Optional hooks for logging and UI integration.
    If a hook is None, it will be ignored.
    """

    log: Callable[[str], None] | None = None
    on_row_start: Callable[[DataRow], None] | None = None
    on_row_success: Callable[[DataRow], None] | None = None
    on_row_error: Callable[[DataRow, Exception], None] | None = None
    prompt_start: Callable[[], None] | None = None


@dataclass
class RunSummary:
    total_rows: int
    success_rows: int
    failed_rows: int
    stopped_early: bool


def run_automation(
    file_path: str,
    settings: Settings,
    callbacks: AutomationCallbacks | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> RunSummary:
    """
    Core automation runner shared by CLI/GUI.
    - callbacks: optional hooks for logging/progress and custom prompt.
    - should_cancel: callable returning True to stop processing early (for GUI stop button).
    """
    cb = callbacks or AutomationCallbacks()
    log = cb.log or print
    cancel = should_cancel or (lambda: False)

    if not settings.portal_url and not settings.form_url:
        raise ValueError("PORTAL_URL atau FORM_URL belum diisi.")

    if settings.portal_url and (
        not settings.portal_username or not settings.portal_password
    ):
        raise ValueError("PORTAL_USERNAME atau PORTAL_PASSWORD belum diisi.")

    rows, warnings = load_rows(
        file_path,
        start_row=settings.start_row,
        sheet_mode=settings.sheet_mode,
        numbering_mode=settings.numbering_mode,
        numbering_start=settings.numbering_start,
    )
    if not rows:
        log("Tidak ada baris untuk diproses.")
        return RunSummary(0, 0, 0, False)

    for warning in warnings:
        log(warning)

    log(f"Total baris yang akan diproses: {len(rows)}")

    engine = (settings.engine or "selenium").lower()
    if engine == "playwright":
        return _run_playwright(rows, settings, cb, cancel, log)
    return _run_selenium(rows, settings, cb, cancel, log)


def _run_selenium(
    rows,
    settings: Settings,
    cb: AutomationCallbacks,
    cancel: Callable[[], bool],
    log: Callable[[str], None],
) -> RunSummary:
    try:
        from .form_filler import (  # noqa: WPS433 - intentional local import
            build_driver,
            fill_row,
            get_unit_dropdown_options,
            login_and_open_form,
        )
    except ModuleNotFoundError as exc:  # noqa: BLE001
        raise RuntimeError(
            "Selenium belum terinstall. Jalankan: pip install -r requirements.txt"
        ) from exc

    driver = build_driver(settings)
    try:
        if settings.portal_url:
            log("Login otomatis ke portal dan membuka halaman formulir...")
            login_and_open_form(driver, settings)
        else:
            driver.get(settings.form_url)
            log("Pastikan sudah login dan berada di halaman formulir.")

        unit_dropdown_options = get_unit_dropdown_options(driver)
        _log_unit_resolution_preview(rows, unit_dropdown_options, log)

        if settings.wait_after_login:
            if cb.prompt_start:
                cb.prompt_start()
            else:
                input("Tekan Enter untuk mulai input otomatis...")

        success = 0
        failed = 0
        stopped_early = False

        for row in rows:
            if cancel():
                stopped_early = True
                log("Proses dibatalkan oleh pengguna.")
                break

            if cb.on_row_start:
                cb.on_row_start(row)

            log(
                f"Memproses sheet '{row.sheet_name}' baris Excel {row.excel_row} "
                f"(data ke-{row.index})..."
            )
            try:
                fill_row(
                    driver,
                    row,
                    settings=settings,
                    unit_mapping=DEFAULT_UNIT_MAPPING,
                    unit_dropdown_options=unit_dropdown_options,
                )
                success += 1
                if cb.on_row_success:
                    cb.on_row_success(row)
                log(
                    f"Berhasil sheet '{row.sheet_name}' baris Excel {row.excel_row}"
                )
                time.sleep(settings.delay_per_row)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                if cb.on_row_error:
                    cb.on_row_error(row, exc)
                log(
                    f"Gagal sheet '{row.sheet_name}' baris Excel {row.excel_row}: {exc}"
                )
                if settings.stop_on_error:
                    stopped_early = True
                    log("Menghentikan proses karena STOP_ON_ERROR aktif.")
                    break
                else:
                    continue

        return RunSummary(
            total_rows=len(rows),
            success_rows=success,
            failed_rows=failed,
            stopped_early=stopped_early,
        )
    finally:
        if not settings.detach_browser:
            driver.quit()


def _run_playwright(
    rows,
    settings: Settings,
    cb: AutomationCallbacks,
    cancel: Callable[[], bool],
    log: Callable[[str], None],
) -> RunSummary:
    try:
        from .playwright_filler import (  # noqa: WPS433 - intentional local import
            build_playwright_page,
            fill_row_playwright,
            get_unit_dropdown_options_playwright,
            login_and_open_form_playwright,
        )
    except ModuleNotFoundError as exc:  # noqa: BLE001
        raise RuntimeError(
            "Playwright belum terinstall. Jalankan: pip install playwright==1.50.0 "
            "dan python -m playwright install chromium"
        ) from exc

    playwright, browser, context, page = build_playwright_page(settings)
    try:
        if settings.portal_url:
            log("Login (Playwright) ke portal dan membuka halaman formulir...")
            login_and_open_form_playwright(page, settings)
        else:
            page.goto(settings.form_url)
            log("Pastikan sudah login dan berada di halaman formulir.")

        unit_dropdown_options = get_unit_dropdown_options_playwright(page)
        _log_unit_resolution_preview(rows, unit_dropdown_options, log)

        if settings.wait_after_login:
            if cb.prompt_start:
                cb.prompt_start()
            else:
                input("Tekan Enter untuk mulai input otomatis...")

        success = 0
        failed = 0
        stopped_early = False

        for row in rows:
            if cancel():
                stopped_early = True
                log("Proses dibatalkan oleh pengguna.")
                break

            if cb.on_row_start:
                cb.on_row_start(row)

            log(
                f"Memproses sheet '{row.sheet_name}' baris Excel {row.excel_row} "
                f"(data ke-{row.index}, Playwright)..."
            )
            try:
                fill_row_playwright(
                    page,
                    row,
                    settings=settings,
                    unit_mapping=DEFAULT_UNIT_MAPPING,
                    unit_dropdown_options=unit_dropdown_options,
                )
                success += 1
                if cb.on_row_success:
                    cb.on_row_success(row)
                log(
                    f"Berhasil sheet '{row.sheet_name}' baris Excel {row.excel_row}"
                )
                time.sleep(settings.delay_per_row)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                if cb.on_row_error:
                    cb.on_row_error(row, exc)
                log(
                    f"Gagal sheet '{row.sheet_name}' baris Excel {row.excel_row}: {exc}"
                )
                if settings.stop_on_error:
                    stopped_early = True
                    log("Menghentikan proses karena STOP_ON_ERROR aktif.")
                    break
                else:
                    continue

        return RunSummary(
            total_rows=len(rows),
            success_rows=success,
            failed_rows=failed,
            stopped_early=stopped_early,
        )
    finally:
        if not settings.detach_browser:
            try:
                browser.close()
            except Exception:
                pass
            try:
                playwright.stop()
            except Exception:
                pass


def _log_unit_resolution_preview(
    rows: list[DataRow],
    unit_dropdown_options: list[str],
    log: Callable[[str], None],
) -> None:
    if not unit_dropdown_options:
        log("Info: opsi dropdown Unit/Ruangan tidak dapat dibaca otomatis.")
        return

    unique_units = sorted({row.unit_value for row in rows if row.unit_value.strip()})
    log(
        "Info: opsi Unit/Ruangan portal terdeteksi: "
        f"{len(unit_dropdown_options)} opsi."
    )
    log(f"Info: Unit/Ruangan unik dari Excel: {len(unique_units)} nilai.")

    for raw_unit in unique_units:
        resolved = resolve_unit_label(
            raw_unit,
            DEFAULT_UNIT_MAPPING,
            dropdown_options=unit_dropdown_options,
        )
        if resolved != raw_unit:
            log(f"Info: mapping unit '{raw_unit}' -> '{resolved}'")
