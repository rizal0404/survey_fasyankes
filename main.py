import argparse
import sys

from automation.config import Settings, load_settings
from automation.runner import AutomationCallbacks, run_automation


def parse_args():
    parser = argparse.ArgumentParser(
        description="Otomasi input formulir menggunakan Selenium."
    )
    parser.add_argument(
        "--file",
        required=True,
        help="Path ke file Excel sumber data (.xlsx).",
    )
    parser.add_argument(
        "--engine",
        choices=["selenium", "playwright"],
        help="Pilih engine browser: selenium (default) atau playwright.",
    )
    parser.add_argument(
        "--portal-url",
        dest="portal_url",
        help="URL portal induk (halaman login). Override PORTAL_URL di .env.",
    )
    parser.add_argument(
        "--portal-username",
        dest="portal_username",
        help="Username login portal. Override PORTAL_USERNAME di .env.",
    )
    parser.add_argument(
        "--portal-password",
        dest="portal_password",
        help="Password login portal. Override PORTAL_PASSWORD di .env.",
    )
    parser.add_argument(
        "--form-url",
        dest="form_url",
        help="URL formulir (override FORM_URL di .env).",
    )
    parser.add_argument(
        "--start-row",
        type=int,
        help="Mulai dari baris data ke-N (1-based). Default 1 atau START_ROW.",
    )
    parser.add_argument(
        "--sheet-mode",
        choices=["auto", "first", "all"],
        help=(
            "Mode baca sheet Excel: auto (skip sheet agregat bila terdeteksi), "
            "first (hanya sheet pertama), all (semua sheet)."
        ),
    )
    parser.add_argument(
        "--numbering-mode",
        choices=["auto", "column-q"],
        help=(
            "Sumber No.Responden: auto (buat otomatis per bulan) atau "
            "column-q (ambil dari kolom Q/kolom No.Responden)."
        ),
    )
    parser.add_argument(
        "--numbering-start",
        help="Nomor awal untuk --numbering-mode auto, wajib 3 digit. Contoh: 001.",
    )
    parser.add_argument(
        "--delay-per-row",
        type=float,
        help="Jeda (detik) antar baris. Default dari env DELAY_PER_ROW.",
    )
    parser.add_argument(
        "--wait-after-submit",
        type=float,
        help="Jeda (detik) setelah klik submit.",
    )
    parser.add_argument(
        "--headless",
        dest="headless",
        action="store_true",
        help="Jalankan browser tanpa tampilan.",
    )
    parser.add_argument(
        "--no-headless",
        dest="headless",
        action="store_false",
        help="Pastikan browser tampil (override env HEADLESS).",
    )
    parser.add_argument(
        "--wait-after-login",
        dest="wait_after_login",
        action="store_true",
        help="Tunggu input Enter sebelum mulai (default).",
    )
    parser.add_argument(
        "--no-wait-after-login",
        dest="wait_after_login",
        action="store_false",
        help="Mulai langsung tanpa prompt login.",
    )
    parser.add_argument(
        "--pause-on-empty",
        dest="pause_on_empty",
        action="store_true",
        help="Pause jika ada field kosong agar bisa diisi manual sebelum submit.",
    )
    parser.add_argument(
        "--no-pause-on-empty",
        dest="pause_on_empty",
        action="store_false",
        help="Jangan pause walau ada field kosong.",
    )
    parser.add_argument(
        "--stop-on-error",
        dest="stop_on_error",
        action="store_true",
        help="Berhenti saat satu baris gagal (default).",
    )
    parser.add_argument(
        "--keep-going-on-error",
        dest="stop_on_error",
        action="store_false",
        help="Lanjut ke baris berikutnya walau ada error.",
    )
    parser.add_argument(
        "--month-override",
        dest="month_override",
        help="Set nilai bulan secara paksa (mis. '2025-12').",
    )

    parser.set_defaults(
        headless=None,
        wait_after_login=None,
        stop_on_error=None,
        pause_on_empty=None,
    )
    return parser.parse_args()


def main():
    args = parse_args()
    settings: Settings = load_settings(args)

    try:
        summary = run_automation(
            file_path=args.file,
            settings=settings,
            callbacks=AutomationCallbacks(log=print),
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Gagal menjalankan otomasi: {exc}")
        sys.exit(1)

    print(
        f"Selesai. Berhasil {summary.success_rows}/{summary.total_rows}, "
        f"Gagal {summary.failed_rows}."
    )


if __name__ == "__main__":
    main()
