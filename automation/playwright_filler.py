import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

from .config import Settings, UnitMapping, resolve_unit_label
from .data_loader import DataRow
from .paths import ensure_logs_dir

LOGIN_EMAIL_XPATH = '//*[@id="floatingInput"]'
LOGIN_PASSWORD_XPATH = '//*[@id="floatingPassword"]'
LOGIN_BUTTON_XPATH = '//*[@id="root"]/div/div/div/div/div[2]/div/form/button'
MENU_PARENT_XPATH = "/html/body/div[1]/aside/section/ul/li[24]/a/span[1]"
MENU_FORM_XPATH = "/html/body/div/aside[1]/section/ul/li[24]/ul/li[1]/a"


def build_playwright_page(settings: Settings):
    """
    Start Playwright Chromium page with headless flag and default viewport.
    Returns tuple (playwright, browser, context, page).
    """
    playwright = sync_playwright().start()
    browser = playwright.chromium.launch(headless=settings.headless)
    context = browser.new_context()
    page = context.new_page()
    page.set_default_timeout(15000)
    return playwright, browser, context, page


def _wait_for(page, xpath: str, timeout: int = 15000):
    """
    Return a Locator that is ensured to be visible before use.
    """
    locator = page.locator(f"xpath={xpath}")
    locator.wait_for(state="visible", timeout=timeout)
    return locator


def _clear_and_type(locator, value: str):
    locator.fill(value or "")


def _set_month_input(locator, value: str):
    """
    Isi field bulan (bootstrap-datepicker) dan paksa event input/change agar value tersimpan.
    """
    _clear_and_type(locator, value)
    locator.evaluate(
        """
        (el, val) => {
            if (!el) return;
            el.value = val;
            el.setAttribute('value', val);
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
            if (window.jQuery && window.jQuery(el).data('datepicker')) {
                window.jQuery(el).datepicker('update', val);
            }
        }
        """,
        value,
    )
    locator.page.wait_for_timeout(300)
    locator.press("Tab")  # paksa blur


def _select_option_flexible(locator, target: str, by_value_first: bool = False):
    """
    Try to select by label/value with fallbacks to partial text.
    """
    target_norm = (target or "").strip().lower()
    if not target_norm:
        locator.select_option("")  # clear if empty string allowed
        return

    # Playwright select_option supports value/label; try both orders.
    try:
        if by_value_first:
            locator.select_option(value=target)
        else:
            locator.select_option(label=target)
        return
    except Exception:
        pass
    try:
        if by_value_first:
            locator.select_option(label=target)
        else:
            locator.select_option(value=target)
        return
    except Exception:
        pass

    options = locator.locator("option")
    count = options.count()
    for idx in range(count):
        text = (options.nth(idx).text_content() or "").strip()
        value_attr = (options.nth(idx).get_attribute("value") or "").strip()
        if target_norm == text.lower() or target_norm == value_attr.lower():
            options.nth(idx).click()
            return
        if target_norm and target_norm in text.lower():
            options.nth(idx).click()
            return
        if target_norm and target_norm in value_attr.lower():
            options.nth(idx).click()
            return

    raise ValueError(f"Opsi dropdown tidak ditemukan untuk: '{target}'")


def get_unit_dropdown_options_playwright(page) -> list[str]:
    """Read visible Unit/Ruangan dropdown labels from the live form."""
    unit_el = _wait_for(page, '//*[@id="unit"]')
    options = unit_el.locator("option")
    return [
        (options.nth(idx).text_content() or "").strip()
        for idx in range(options.count())
        if (options.nth(idx).text_content() or "").strip()
    ]


def login_and_open_form_playwright(page, settings: Settings):
    """Login ke portal induk dan buka halaman formulir."""
    page.goto(settings.portal_url)

    _clear_and_type(_wait_for(page, LOGIN_EMAIL_XPATH), settings.portal_username)
    _clear_and_type(_wait_for(page, LOGIN_PASSWORD_XPATH), settings.portal_password)
    _wait_for(page, LOGIN_BUTTON_XPATH).click()

    # Pastikan dashboard/aside sudah siap sebelum klik menu.
    page.wait_for_load_state("networkidle", timeout=30000)
    time.sleep(1.0)  # beri jeda singkat supaya menu benar-benar render

    # Expand menu induk
    menu_parent = page.wait_for_selector(f"xpath={MENU_PARENT_XPATH}", timeout=30000)
    menu_parent.click()
    time.sleep(0.5)

    # Submenu kadang tersembunyi (display:none); pakai force click setelah wait.
    submenu = page.wait_for_selector(
        f"xpath={MENU_FORM_XPATH}", state="attached", timeout=30000
    )
    submenu.click(force=True)

    # Tunggu load halaman form. Jika gagal, fallback ke FORM_URL jika disediakan.
    try:
        page.wait_for_load_state("networkidle", timeout=30000)
        _wait_for(page, '//*[@id="bulan"]', timeout=30000)
        return
    except Exception:
        pass

    if settings.form_url:
        page.goto(settings.form_url)
        page.wait_for_load_state("networkidle", timeout=30000)
        _wait_for(page, '//*[@id="bulan"]', timeout=30000)
        return

    raise RuntimeError(
        "Tidak dapat menemukan form setelah klik menu. "
        "Coba isi FORM_URL di .env atau argumen --form-url untuk navigasi langsung."
    )


def fill_row_playwright(
    page,
    row: DataRow,
    settings: Settings,
    unit_mapping: UnitMapping,
    unit_dropdown_options: list[str] | None = None,
    log_folder: str | None = None,
) -> None:
    try:
        bulan_el = _wait_for(page, '//*[@id="bulan"]')
        month_value = (
            settings.month_override if settings.month_override else str(row.month)
        )
        # Field bulan adalah input, jadi isi langsung nilai YYYY-MM.
        _set_month_input(bulan_el, month_value)

        unit_label = resolve_unit_label(
            row.unit_value,
            unit_mapping,
            sheet_name=row.sheet_name,
            dropdown_options=unit_dropdown_options,
        )
        unit_el = _wait_for(page, '//*[@id="unit"]')
        _select_option_flexible(unit_el, unit_label, by_value_first=False)

        nomor_field = _wait_for(page, '//*[@id="nomor"]')
        _clear_and_type(nomor_field, row.number)

        empty_fields = []
        if not unit_label.strip():
            empty_fields.append("Unit/Ruangan")
        if not row.number.strip():
            empty_fields.append("No.Responden")

        for i in range(1, 10):
            field = _wait_for(page, f'//*[@id="u{i}"]')
            _clear_and_type(field, row.u_values[f"u{i}"])
            if not row.u_values[f"u{i}"].strip():
                empty_fields.append(f"U{i}")

        paused_for_manual = False
        if settings.pause_on_empty and empty_fields:
            print(
                f"Baris {row.index}: ada field kosong: {', '.join(empty_fields)}"
            )
            input(
                "Lengkapi di browser dan KLIK tombol SIMPAN secara manual. "
                "Setelah tersimpan, tekan Enter di sini untuk lanjut ke baris berikutnya..."
            )
            paused_for_manual = True

        if not paused_for_manual:
            submit_btn = _wait_for(
                page,
                "/html/body/div/div[1]/section[2]/div/div[2]/div/form/div/div/button",
                timeout=10000,
            )
            submit_btn.click()
            time.sleep(settings.wait_after_submit)

    except Exception as exc:  # noqa: BLE001
        if settings.screenshot_on_error:
            logs_root = Path(log_folder) if log_folder else ensure_logs_dir()
            screenshots_dir = logs_root / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
            screenshot_path = screenshots_dir / f"row_{row.index}_{timestamp}.png"
            try:
                page.screenshot(path=str(screenshot_path), full_page=True)
            except Exception:
                pass
        raise exc
