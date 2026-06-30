# Otomasi Entry Formulir Survey

Skrip Python untuk mengisi formulir web menggunakan Selenium dengan data dari Excel. XPaths yang digunakan:

1. Login: email `//*[@id="floatingInput"]`, password `//*[@id="floatingPassword"]`, tombol masuk `//*[@id="root"]/div/div/div/div/div[2]/div/form/button`.
2. Navigasi menu: `"/html/body/div[1]/aside/section/ul/li[24]/a/span[1]"` lalu `"/html/body/div/aside[1]/section/ul/li[24]/ul/li[1]/a"` untuk membuka form.
3. Form: Bulan `//*[@id="bulan"]`, Unit/Ruangan `//*[@id="unit"]`, Nomor `//*[@id="nomor"]`, U1-U9 `//*[@id="u1"] ... //*[@id="u9"]`, tombol submit `/html/body/div/div[1]/section[2]/div/div[2]/div/form/div/div/button`.

## Struktur
- `main.py` – entry point CLI.
- `automation/config.py` – konfigurasi + mapping unit.
- `automation/data_loader.py` – baca & normalisasi Excel.
- `automation/form_filler.py` – Selenium driver + aksi isi form.
- `.env.example` – contoh konfigurasi environment.
- `requirements.txt` – dependensi.

## Persiapan
- Python 3.12 atau 3.13 (64-bit).
- Install dependensi:
  ```
  pip install -r requirements.txt
  ```
- Salin `.env.example` menjadi `.env`, isi kredensial portal:
  - `PORTAL_URL` (halaman login portal induk, contoh sudah disediakan).
  - `PORTAL_USERNAME` dan `PORTAL_PASSWORD`.
  - `FORM_URL` tetap tersedia sebagai fallback langsung ke halaman formulir.
  - Atur delay sesuai kebutuhan.
- Opsional: set `BROWSER_ENGINE=playwright` di `.env` untuk menjadikan Playwright sebagai default.
- Excel bisa memakai salah satu dari dua format:
  - Format dengan header: kolom `Datetime`/`Tanggal`, `Unit/Ruangan`, `U1` ... `U9`. Kolom `No.Responden`/`Nomor` opsional; jika tidak ada, nomor diisi otomatis berdasarkan urutan baris. Penamaan kolom toleran spasi/titik (mis. `No Responden`, `No.Responden`).
  - Format tanpa header seperti export IKM 2026: kolom A = tanggal untuk ekstrak bulan, kolom G = `Unit/Ruangan`, kolom H:P = `U1` ... `U9`. Kolom D adalah umur responden dan tidak dipakai untuk form survey.

## Menjalankan
### Mode CLI (tetap tersedia)
```
python main.py --file path/ke/data.xlsx --engine selenium
```
Gunakan `--engine playwright` jika ingin memakai Playwright Chromium (tidak perlu Chrome/ChromeDriver).
Argumen opsional:
- `--portal-url`, `--portal-username`, `--portal-password` - override nilai di `.env` untuk login otomatis.
- `--form-url https://...` - override `FORM_URL` di `.env`.
- `--start-row 3` - mulai dari baris data ke-3.
- `--sheet-mode auto|first|all` - mode baca sheet. `auto` memproses semua sheet data dan melewati sheet agregat pertama jika terdeteksi; `first` mempertahankan perilaku lama; `all` memproses semua sheet termasuk agregat.
- `--numbering-mode auto|column-q` - sumber `No.Responden`. `auto` membuat nomor otomatis per bulan; `column-q` mengambil nomor dari kolom Q atau kolom header `No.Responden`.
- `--numbering-start 001` - nomor awal untuk mode `auto`, wajib 3 digit.
- `--delay-per-row 5` - jeda antar baris (detik).
- `--wait-after-submit 2` - jeda setelah klik submit.
- `--pause-on-empty` / `--no-pause-on-empty` - pause kalau ada field kosong supaya bisa isi manual sebelum lanjut.
- `--headless` / `--no-headless` - kontrol mode headless.
- `--keep-going-on-error` - lanjut meskipun ada baris gagal.
- `--month-override 2025-12` - paksa bulan tertentu; kosongkan/env tidak diisi untuk pakai nilai per-baris.

Alur:
1) Skrip login otomatis ke `PORTAL_URL`, klik menu sidebar yang sudah ditentukan, dan membuka halaman formulir (tanpa reload tiap baris).
2) Jika `PORTAL_URL` tidak diisi, skrip akan langsung membuka `FORM_URL` dan Anda login manual.
3) Tekan Enter di terminal untuk memulai input otomatis (bisa dimatikan dengan `--no-wait-after-login`).
4) Data diinput berurutan dalam satu sesi browser, dengan delay antar baris (`DELAY_PER_ROW`) dan delay setelah submit (`WAIT_AFTER_SUBMIT`).

### Mode GUI (PySide6)
- Jalankan:
  ```
  python -m ui.app
  ```
- Isi field Portal/Username/Password atau Form URL langsung, pilih file Excel, atur delay/start row, lalu klik **Mulai**.
- Pilih engine `selenium` atau `playwright` dari dropdown. Playwright menggunakan Chromium bawaan Playwright (butuh instalasi aset, lihat di bawah).
- Pilih mode sheet `auto`, `first`, atau `all`. Untuk file multi-sheet seperti `ikm2026`, gunakan `auto` agar `Sheet1` agregat tidak ikut diproses dobel.
- Pilih mode `No.Responden`: `auto` untuk membuat nomor otomatis mulai dari nilai 3 digit yang diisi, atau `column-q` untuk membaca nomor dari kolom Q.
- Log tampil di panel bawah; tombol **Batalkan** menghentikan proses dengan aman.
- GUI menggunakan loader yang sama dengan CLI, sehingga logika otomasi identik (satu sumber).

### Catatan kolom Datetime
- Kolom `Datetime` diparsing dengan `pandas.to_datetime`; bulan/tahun diubah ke format `YYYY-MM` (mis. `27/12/2025 08:00:00` menjadi `2025-12`) untuk diketik ke field bulan (input type `month`).
- Override manual via `--month-override` atau env `MONTH_OVERRIDE` (biarkan kosong jika ingin mengikuti tanggal per baris).

### Catatan multi-sheet
- Default `SHEET_MODE=auto`. Jika workbook punya `Sheet1` agregat dan sheet per unit dengan total baris yang sama, aplikasi melewati `Sheet1` agar data tidak diinput dua kali.
- Gunakan `SHEET_MODE=first` atau `--sheet-mode first` jika hanya ingin membaca sheet pertama.
- Gunakan `SHEET_MODE=all` atau `--sheet-mode all` hanya jika semua sheet memang harus diproses, termasuk sheet agregat.

### Catatan No.Responden
- Default `NUMBERING_MODE=auto` dan `NUMBERING_START=001`.
- Mode `auto` mengisi `No.Responden` berurutan mulai dari nomor awal 3 digit untuk setiap bulan. Jika data memiliki beberapa bulan, penomoran reset per nilai bulan (`YYYY-MM`).
- Mode `column-q` mengambil `No.Responden` dari kolom Q pada format tanpa header, atau dari kolom bernama `No.Responden`/`Nomor` pada format dengan header. Jika kosong, proses berhenti dengan pesan error agar tidak salah input.
- Kolom D pada file IKM 2026 adalah umur responden dan tidak dipakai.

## Mapping Unit/Ruangan
Mapping default ada di `automation/config.py` dan sudah toleran perbedaan kapitalisasi serta spasi/tanda baca:
```
DEFAULT_UNIT_MAPPING = (
    ("Ruang Pendaftaran dan Rekam Medis", "Ruang pendaftaran dan rekammedis"),
    ("RM", "Ruang pendaftaran dan rekammedis"),
    ("Pelayanan Ibu dan KB", "Pelayanan Klaster 2 Bayi dan Balita"),
    ("Anak dan Imunisasi", "Pelayanan Klaster 2 Bayi dan Balita"),
    ("Pelayanan Klaster 2 Ibu Hamil, Bersalin, dan Nifas, Bayi dan Balita", "Pelayanan Klaster 2 Ibu Hamil, bersalin dan Nifas"),
    ("Poli Umum", "Pelayanan Klaster 3 Dewasa"),
    ("Poli Umum", "Pelayanan Klaster 3 Lansia"),
    ("Pelayanan Klaster 3 Dewasa dan Lansia", "Pelayanan Klaster 3 Dewasa"),
    ("UGD", "Pelayanan Lintas klaster kegawatdaruratan/tindakan"),
    ("Pelayanan Lintas Klaster Kegawatdaruratan", "Pelayanan Lintas klaster kegawatdaruratan/tindakan"),
    ("Poli Gigi", "Pelayanan lintas klaster gigi dan mulut"),
    ("Lab", "Pelayanan lintas klaster laboratorium"),
    ("Farmasi", "Pelayanan lintas klaster kefarmasian"),
    ("Anak dan Imunisasi", "Pelayanan anak dan Remaja"),
)
```
Saat form sudah terbuka, aplikasi membaca opsi aktual dari dropdown Unit/Ruangan lalu mencoba mencocokkan nilai Excel secara exact/fuzzy. Mapping statis tetap dipakai sebagai fallback untuk sinonim seperti `RM`, `ugd`, atau label gabungan yang tidak tersedia persis di dropdown.
Tambah entri lain jika label di Excel berbeda dengan label di dropdown. Nama sheet juga ikut dicek; misalnya sheet bernama `ugd` otomatis memakai label dropdown `Pelayanan Lintas Klaster kegawatdaruratan/tindakan`. Nilai sel unit di Excel tetap bisa override jika berbeda.
Kolom Unit/Ruangan selalu diprioritaskan; nama sheet hanya dipakai jika kolom kosong/tidak terpetakan.

## Log & Error Handling
- Screenshot error disimpan di `logs/screenshots/` jika `SCREENSHOT_ON_ERROR=true`.
- Jika `STOP_ON_ERROR=true`, proses berhenti pada error pertama; ubah dengan `--keep-going-on-error`.
- Akan muncul peringatan jika kolom No.Responden tidak ada/kosong; nomor kosong otomatis diisi urut sesuai baris.

## Playwright assets
- Setelah `pip install -r requirements.txt`, jalankan sekali:
  ```
  python -m playwright install chromium
  ```
- Ini mengunduh browser Chromium khusus Playwright. Jika offline, unduh paketnya sesuai dokumentasi Playwright dan ekstrak manual.

## Packaging (PyInstaller)
- Pastikan dependency sudah ter-install, lalu build dengan spec (GUI):
  ```
  python -m PyInstaller build_app.spec
  ```
  Jika mau memakai perintah `pyinstaller` langsung, pastikan folder Scripts Python Anda (contoh: `C:\Users\<user>\AppData\Roaming\Python\Python313\Scripts`) sudah ada di PATH. Tambahkan `--clean` bila ingin build dari nol.
- Hasilnya ada di `dist/SurveyFasyankes/` (onedir, tanpa console). Taruh `.env` di folder itu.
- `.env.example` otomatis dibawa untuk referensi.
- Chromedriver: default memakai `webdriver_manager` (download saat runtime). Untuk offline portable, letakkan `drivers/chromedriver.exe` sebelum build; spec akan membundelnya dan runtime otomatis memakainya (atau set env `CHROMEDRIVER_PATH`).
- Playwright: pastikan `python -m playwright install chromium` sudah dijalankan sebelum build; untuk distribusi offline, sertakan cache Playwright browser sesuai panduan resmi.

## Troubleshooting
- Error `Could not reach host. Are you offline?` biasanya terjadi saat `webdriver_manager` gagal mengunduh ChromeDriver (mis. diblokir jaringan). Solusi:
  1. Unduh ChromeDriver yang cocok dengan versi Google Chrome Anda.
  2. Set env `CHROMEDRIVER_PATH` ke file driver tersebut, atau letakkan di `drivers/chromedriver.exe` lalu jalankan lagi.
  3. Pastikan Chrome terinstal dan versinya match dengan driver.
- Jika sering terblokir atau versi driver/chrome tidak cocok, gunakan engine `playwright` (`--engine playwright` atau `BROWSER_ENGINE=playwright`) setelah menjalankan `python -m playwright install chromium`.
