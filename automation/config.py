import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


VALID_ENGINES = {"selenium", "playwright"}
VALID_SHEET_MODES = {"auto", "first", "all"}
VALID_NUMBERING_MODES = {"auto", "column-q"}


def _env_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "t", "yes", "y", "on"}


def _env_str_optional(key: str) -> str | None:
    raw = os.getenv(key)
    if raw is None:
        return None
    raw = raw.strip()
    return raw or None


@dataclass
class Settings:
    engine: str
    portal_url: str
    portal_username: str
    portal_password: str
    form_url: str
    delay_per_row: float
    wait_after_submit: float
    wait_after_login: bool
    pause_on_empty: bool
    headless: bool
    detach_browser: bool
    stop_on_error: bool
    screenshot_on_error: bool
    start_row: int
    month_override: str | None
    sheet_mode: str
    numbering_mode: str
    numbering_start: str


UnitMapping = Iterable[tuple[str, str]] | Mapping[str, str]

# Default mapping for Unit/Ruangan dropdown labels.
DEFAULT_UNIT_MAPPING: UnitMapping = (
    ("Ruang Pendaftaran dan Rekam Medis", "Ruang pendaftaran dan rekammedis"),
    ("Rekam Medik", "Ruang pendaftaran dan rekammedis"),
    ("RM", "Ruang pendaftaran dan rekammedis"),
    ("Pelayanan Ibu dan KB", "Pelayanan Klaster 2 Bayi dan Balita"),
    ("Anak dan Imunisasi", "Pelayanan Klaster 2 Bayi dan Balita"),
    (
        "Pelayanan Klaster 2 Ibu Hamil, Bersalin, dan Nifas, Bayi dan Balita",
        "Pelayanan Klaster 2 Ibu Hamil, bersalin dan Nifas",
    ),
    ("Poli Umum", "Pelayanan Klaster 3 Dewasa"),
    ("Poli Umum", "Pelayanan Klaster 3 Lansia"),
    ("Pelayanan Klaster 3 Dewasa dan Lansia", "Pelayanan Klaster 3 Dewasa"),
    ("UGD", "Pelayanan Lintas klaster kegawatdaruratan/tindakan"),
    (
        "Pelayanan Lintas Klaster Kegawatdaruratan",
        "Pelayanan Lintas klaster kegawatdaruratan/tindakan",
    ),
    ("Poli Gigi", "Pelayanan lintas klaster gigi dan mulut"),
    ("gimul", "Pelayanan lintas klaster gigi dan mulut"),
    ("Pelayanan Lintas Klaster Gigi dan Mulut", "Pelayanan lintas klaster gigi dan mulut"),
    ("Lab", "Pelayanan lintas klaster laboratorium"),
    ("Pelayanan Lintas Klaster Laboratorium", "Pelayanan lintas klaster laboratorium"),
    ("Farmasi", "Pelayanan lintas klaster kefarmasian"),
    ("Pelayanan Lintas Klaster Kefarmasian", "Pelayanan lintas klaster kefarmasian"),
    ("RI", "Pelayanan lintas klaster rawat inap"),
    ("Pelayanan Lintas Klaster Rawat Inap", "Pelayanan lintas klaster rawat inap"),
    ("Anak dan Imunisasi", "Pelayanan anak dan Remaja"),
)


def load_settings(args) -> Settings:
    """
    Combine CLI args with environment variables.
    CLI flags take precedence over environment values.
    """
    def _normalize_engine(raw: str | None) -> str:
        value = (raw or "").strip().lower() or "selenium"
        if value not in VALID_ENGINES:
            raise ValueError(
                f"BROWSER_ENGINE/--engine harus salah satu dari: {', '.join(VALID_ENGINES)}"
            )
        return value

    def _normalize_sheet_mode(raw: str | None) -> str:
        value = (raw or "").strip().lower() or "auto"
        if value not in VALID_SHEET_MODES:
            raise ValueError(
                "SHEET_MODE/--sheet-mode harus salah satu dari: "
                f"{', '.join(sorted(VALID_SHEET_MODES))}"
            )
        return value

    def _normalize_numbering_mode(raw: str | None) -> str:
        value = (raw or "").strip().lower() or "auto"
        if value not in VALID_NUMBERING_MODES:
            raise ValueError(
                "NUMBERING_MODE/--numbering-mode harus salah satu dari: "
                f"{', '.join(sorted(VALID_NUMBERING_MODES))}"
            )
        return value

    def _normalize_numbering_start(raw: str | None) -> str:
        value = (raw or "").strip() or "001"
        if not (len(value) == 3 and value.isdigit()):
            raise ValueError(
                "NUMBERING_START/--numbering-start wajib format 3 digit, contoh: 001."
            )
        return value

    numbering_mode = _normalize_numbering_mode(
        getattr(args, "numbering_mode", None)
        if getattr(args, "numbering_mode", None) is not None
        else os.getenv("NUMBERING_MODE", "auto")
    )
    numbering_start_raw = (
        getattr(args, "numbering_start", None)
        if getattr(args, "numbering_start", None) is not None
        else os.getenv("NUMBERING_START", "001")
    )

    return Settings(
        engine=_normalize_engine(
            getattr(args, "engine", None)
            if getattr(args, "engine", None) is not None
            else os.getenv("BROWSER_ENGINE", "selenium")
        ),
        portal_url=(
            args.portal_url
            if getattr(args, "portal_url", None)
            else os.getenv("PORTAL_URL", "")
        ),
        portal_username=(
            args.portal_username
            if getattr(args, "portal_username", None)
            else os.getenv("PORTAL_USERNAME", "")
        ),
        portal_password=(
            args.portal_password
            if getattr(args, "portal_password", None)
            else os.getenv("PORTAL_PASSWORD", "")
        ),
        form_url=(
            args.form_url
            if getattr(args, "form_url", None)
            else os.getenv("FORM_URL", "")
        ),
        delay_per_row=float(
            args.delay_per_row
            if getattr(args, "delay_per_row", None) is not None
            else os.getenv("DELAY_PER_ROW", "3")
        ),
        wait_after_submit=float(
            args.wait_after_submit
            if getattr(args, "wait_after_submit", None) is not None
            else os.getenv("WAIT_AFTER_SUBMIT", "1")
        ),
        wait_after_login=_env_bool("WAIT_AFTER_LOGIN", True)
        if getattr(args, "wait_after_login", None) is None
        else args.wait_after_login,
        pause_on_empty=_env_bool("PAUSE_ON_EMPTY", False)
        if getattr(args, "pause_on_empty", None) is None
        else args.pause_on_empty,
        headless=_env_bool("HEADLESS", False)
        if getattr(args, "headless", None) is None
        else args.headless,
        detach_browser=_env_bool("DETACH_BROWSER", True),
        stop_on_error=_env_bool("STOP_ON_ERROR", True)
        if getattr(args, "stop_on_error", None) is None
        else args.stop_on_error,
        screenshot_on_error=_env_bool("SCREENSHOT_ON_ERROR", True),
        start_row=int(
            args.start_row
            if getattr(args, "start_row", None) is not None
            else os.getenv("START_ROW", "1")
        ),
        month_override=(
            args.month_override
            if getattr(args, "month_override", None) is not None
            else _env_str_optional("MONTH_OVERRIDE")
        ),
        sheet_mode=_normalize_sheet_mode(
            getattr(args, "sheet_mode", None)
            if getattr(args, "sheet_mode", None) is not None
            else os.getenv("SHEET_MODE", "auto")
        ),
        numbering_mode=numbering_mode,
        numbering_start=(
            _normalize_numbering_start(numbering_start_raw)
            if numbering_mode == "auto"
            else (numbering_start_raw or "").strip()
        ),
    )


def _normalize_unit_key(value: str | None) -> str:
    text = re.sub(r"\s+", " ", (value or "").lower()).strip()
    # Remove spaces and punctuation so "Poli-Umum " or "poli  umum" still match.
    return re.sub(r"[^a-z0-9]", "", text)


def _iter_unit_mapping(mapping: UnitMapping) -> Iterable[tuple[str, str]]:
    return mapping.items() if isinstance(mapping, Mapping) else mapping


def _unit_tokens(value: str | None) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (value or "").lower()))


def resolve_dropdown_option(raw_value: str, dropdown_options: Iterable[str]) -> str | None:
    """
    Match an Excel value to one of the live dropdown labels.
    This keeps the automation aligned with portal changes without hardcoding
    every label variation in DEFAULT_UNIT_MAPPING.
    """
    source_norm = _normalize_unit_key(raw_value)
    if not source_norm:
        return None

    best_label = None
    best_score = 0.0
    source_tokens = _unit_tokens(raw_value)

    for option in dropdown_options:
        label = (option or "").strip()
        label_norm = _normalize_unit_key(label)
        if not label_norm or "pilihruangan" in label_norm:
            continue

        if label_norm == source_norm:
            return label

        score = 0.0
        if label_norm in source_norm:
            score = 90.0 + (len(label_norm) / max(len(source_norm), 1))
        elif source_norm in label_norm:
            score = 80.0 + (len(source_norm) / max(len(label_norm), 1))
        else:
            option_tokens = _unit_tokens(label)
            if source_tokens and option_tokens:
                overlap = len(source_tokens & option_tokens)
                score = 60.0 * (overlap / len(option_tokens))

        if score > best_score:
            best_score = score
            best_label = label

    if best_score >= 45.0:
        return best_label
    return None


def resolve_unit_label(
    raw_value: str,
    mapping: UnitMapping,
    sheet_name: str | None = None,
    dropdown_options: Iterable[str] | None = None,
) -> str:
    """
    Translate an Excel unit value (or sheet name hint) to the dropdown label.
    Prioritaskan nilai kolom Unit/Ruangan; nama sheet hanya sebagai fallback
    jika kolom kosong/tidak terpetakan. Jika tetap tidak match, kembalikan
    nilai asli supaya selector tetap mencoba.
    """

    def _lookup(source: str | None) -> str | None:
        normalized = _normalize_unit_key(source)
        if not normalized:
            return None

        for candidate, label in _iter_unit_mapping(mapping):
            if _normalize_unit_key(candidate) == normalized:
                return label
        return None

    def _resolve_source(source: str | None) -> str | None:
        if not source:
            return None

        if dropdown_options:
            direct_match = resolve_dropdown_option(source, dropdown_options)
            if direct_match:
                return direct_match

        mapped = _lookup(source)
        if mapped:
            if dropdown_options:
                mapped_match = resolve_dropdown_option(mapped, dropdown_options)
                if mapped_match:
                    return mapped_match
            return mapped

        return None

    value_match = _resolve_source(raw_value)
    if value_match:
        return value_match

    if not raw_value:
        sheet_match = _resolve_source(sheet_name)
        if sheet_match:
            return sheet_match

    if raw_value:
        return raw_value.strip()
    if sheet_name:
        return sheet_name.strip()
    return ""
