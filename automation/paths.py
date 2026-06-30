import sys
from pathlib import Path


def base_dir() -> Path:
    """
    Resolve base directory for runtime:
    - If frozen by PyInstaller, use _MEIPASS (temp bundle dir).
    - Otherwise, use project root (two levels above this file).
    """
    if hasattr(sys, "_MEIPASS"):  # PyInstaller sets this at runtime
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def ensure_logs_dir() -> Path:
    """Return path to logs directory (near executable) and create if missing."""
    logs_path = base_dir() / "logs"
    logs_path.mkdir(parents=True, exist_ok=True)
    return logs_path


def packaged_driver_path() -> Path | None:
    """
    Return chromedriver path if bundled alongside the executable.
    Expected location: <base_dir>/drivers/chromedriver.exe
    """
    candidate = base_dir() / "drivers" / "chromedriver.exe"
    return candidate if candidate.exists() else None
