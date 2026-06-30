import os
import time
from datetime import datetime
from pathlib import Path
from shutil import which

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from .config import Settings, UnitMapping, resolve_unit_label
from .data_loader import DataRow
from .paths import ensure_logs_dir, packaged_driver_path


LOGIN_EMAIL_XPATH = '//*[@id="floatingInput"]'
LOGIN_PASSWORD_XPATH = '//*[@id="floatingPassword"]'
LOGIN_BUTTON_XPATH = '//*[@id="root"]/div/div/div/div/div[2]/div/form/button'
MENU_PARENT_XPATH = "/html/body/div[1]/aside/section/ul/li[24]/a/span[1]"
MENU_FORM_XPATH = "/html/body/div/aside[1]/section/ul/li[24]/ul/li[1]/a"


def build_driver(settings: Settings) -> webdriver.Chrome:
    options = webdriver.ChromeOptions()
    if settings.headless:
        options.add_argument("--headless=new")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--no-sandbox")
    options.add_argument("--start-maximized")
    options.add_experimental_option(
        "excludeSwitches", ["enable-automation"]
    )
    if settings.detach_browser:
        options.add_experimental_option("detach", True)

    def _resolve_service() -> Service:
        driver_path = os.getenv("CHROMEDRIVER_PATH")
        if driver_path and Path(driver_path).exists():
            return Service(driver_path)

        packaged_path = packaged_driver_path()
        if packaged_path:
            return Service(str(packaged_path))

        which_path = which("chromedriver") or which("chromedriver.exe")
        if which_path:
            return Service(which_path)

        try:
            return Service(ChromeDriverManager().install())
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                "ChromeDriver tidak ditemukan dan unduhan otomatis gagal "
                "(mungkin diblokir jaringan). "
                "Unduh driver yang sesuai versi Chrome lalu set env "
                "CHROMEDRIVER_PATH atau letakkan di drivers/chromedriver.exe. "
                f"Error asli: {exc}"
            ) from exc

    service = _resolve_service()

    driver = webdriver.Chrome(
        service=service,
        options=options,
    )
    return driver


def _wait_for(driver, xpath: str, timeout: int = 15):
    return WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.XPATH, xpath))
    )


def _clear_and_type(element, value: str):
    element.clear()
    element.send_keys(value)


def _set_month_input(driver, element, value: str):
    """Isi field bulan yang memakai bootstrap-datepicker dan paksa event change/input."""
    element.click()
    _clear_and_type(element, value)
    driver.execute_script(
        """
        const el = arguments[0];
        const val = arguments[1];
        if (!el) return;
        el.value = val;
        el.setAttribute('value', val);
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        if (window.jQuery && window.jQuery(el).data('datepicker')) {
            window.jQuery(el).datepicker('update', val);
        }
        """,
        element,
        value,
    )
    time.sleep(0.3)
    element.send_keys(Keys.TAB)


def _set_select_or_input(element, value: str, select_by: str = "text"):
    """
    Safely set value for both <select> and input-like elements.
    select_by: "text" or "value" for <select>; ignored for inputs.
    """
    tag = element.tag_name.lower()
    if tag == "select":
        _select_option_flexible(element, value, select_by)
    else:
        element.click()
        _clear_and_type(element, value)


def get_unit_dropdown_options(driver) -> list[str]:
    """Read visible Unit/Ruangan dropdown labels from the live form."""
    unit_el = _wait_for(driver, '//*[@id="unit"]')
    if unit_el.tag_name.lower() != "select":
        return []
    return [
        (option.text or "").strip()
        for option in Select(unit_el).options
        if (option.text or "").strip()
    ]


def _select_option_flexible(element, target: str, select_by: str):
    """Try to pick the best-matching option by text/value with normalization."""
    sel = Select(element)
    target_norm = (target or "").strip().lower()

    # 1) Exact visible text match
    for opt in sel.options:
        if (opt.text or "").strip().lower() == target_norm:
            opt.click()
            return

    # 2) Exact value match
    for opt in sel.options:
        if (opt.get_attribute("value") or "").strip().lower() == target_norm:
            opt.click()
            return

    # 3) Partial text contains
    for opt in sel.options:
        if target_norm and target_norm in (opt.text or "").strip().lower():
            opt.click()
            return

    # 4) Partial value contains
    for opt in sel.options:
        if target_norm and target_norm in (opt.get_attribute("value") or "").strip().lower():
            opt.click()
            return

    raise ValueError(f"Opsi dropdown tidak ditemukan untuk: '{target}'")


def _click_safely(driver, element):
    """
    Scroll elemen ke tengah viewport dan klik.
    Jika terhalang overlay, coba fallback JavaScript click.
    """
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center'});", element
    )
    try:
        element.click()
        return
    except Exception:
        pass
    driver.execute_script("arguments[0].click();", element)


def login_and_open_form(driver, settings: Settings):
    """Login ke portal induk dan buka halaman formulir sesuai XPaths yang diberikan."""
    driver.get(settings.portal_url)

    email_field = _wait_for(driver, LOGIN_EMAIL_XPATH)
    _clear_and_type(email_field, settings.portal_username)

    password_field = _wait_for(driver, LOGIN_PASSWORD_XPATH)
    _clear_and_type(password_field, settings.portal_password)

    login_btn = _wait_for(driver, LOGIN_BUTTON_XPATH)
    login_btn.click()

    menu_parent = WebDriverWait(driver, 20).until(
        EC.element_to_be_clickable((By.XPATH, MENU_PARENT_XPATH))
    )
    _click_safely(driver, menu_parent)

    submenu_form = WebDriverWait(driver, 20).until(
        EC.element_to_be_clickable((By.XPATH, MENU_FORM_XPATH))
    )
    _click_safely(driver, submenu_form)

    # Pastikan halaman form siap sebelum lanjut.
    _wait_for(driver, '//*[@id="bulan"]', timeout=20)


def fill_row(
    driver,
    row: DataRow,
    settings: Settings,
    unit_mapping: UnitMapping,
    unit_dropdown_options: list[str] | None = None,
    log_folder: str | None = None,
) -> None:
    """
    Fill a single row into the form using provided XPaths.
    """
    try:
        bulan_el = _wait_for(driver, '//*[@id="bulan"]')
        month_value = (
            settings.month_override
            if settings.month_override
            else str(row.month)
        )
        # Field bulan berupa input (bukan dropdown); isi langsung nilai YYYY-MM.
        _set_month_input(driver, bulan_el, month_value)

        unit_label = resolve_unit_label(
            row.unit_value,
            unit_mapping,
            sheet_name=row.sheet_name,
            dropdown_options=unit_dropdown_options,
        )
        unit_el = _wait_for(driver, '//*[@id="unit"]')
        _set_select_or_input(unit_el, unit_label, select_by="text")

        nomor_field = _wait_for(driver, '//*[@id="nomor"]')
        _clear_and_type(nomor_field, row.number)

        empty_fields = []
        if not unit_label.strip():
            empty_fields.append("Unit/Ruangan")
        if not row.number.strip():
            empty_fields.append("No.Responden")

        for i in range(1, 10):
            field = _wait_for(driver, f'//*[@id="u{i}"]')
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
            submit_btn = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable(
                    (
                        By.XPATH,
                        "/html/body/div/div[1]/section[2]/div/div[2]/div/form/div/div/button",
                    )
                )
            )
            _click_safely(driver, submit_btn)
            time.sleep(settings.wait_after_submit)

    except Exception as exc:  # noqa: BLE001 - we want to log everything
        if settings.screenshot_on_error:
            logs_root = Path(log_folder) if log_folder else ensure_logs_dir()
            screenshots_dir = logs_root / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
            screenshot_path = screenshots_dir / f"row_{row.index}_{timestamp}.png"
            driver.save_screenshot(str(screenshot_path))
        raise exc
